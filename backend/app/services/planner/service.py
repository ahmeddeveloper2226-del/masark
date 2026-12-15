"""
Weekly plan orchestration.

    note --AI(1)--> hints --+
    lectures -------------- +--> engine (code) --> tasks --AI(2)--> explanations
    availability, exams ----+

* The engine guarantees correctness (budgets, dates, order, deadlines); see engine.py.
* The AI is used to understand the student's note and to explain the result. If it is down, out
  of credits on BOTH models, or returns garbage, the plan is still built and still correct.
* Regenerating keeps everything the student already ticked, drops past unfinished tasks (they
  return to the pool and are re-planned), and re-plans the rest of the week.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.core.exceptions import MasarkError
from app.models.user import WeeklyAvailability
from app.services import groq_service
from app.services.planner import adaptive, capacity, candidates, engine, narrative
from app.services.grounding import AR_WEEKDAYS, fmt_minutes_ar, fmt_minutes_en
from app.services.planner.brief import LLM, WEEKDAYS, build_brief
from app.services.planner.types import PlanInputs

DEFAULT_LEVEL = {"prep": "preparatory", "secondary": "secondary"}


def default_llm(prompt: str, **kw) -> tuple[str, str]:
    return groq_service.complete(prompt, models=groq_service.planner_models(), **kw)


def _reason(item, day: date, ctx, late: bool, today: date) -> str | None:
    """Badge for the app: overdue = already past its deadline before this plan was made;
    late = fits only after its deadline; due_soon / exam = needs attention soon."""
    if item.due is not None and item.due < today:
        return "overdue"
    if late:
        return "late"
    if item.due is not None and (item.due - day).days <= 1:
        return "due_soon"
    if ctx.exam is not None and 0 <= (ctx.exam - day).days <= 7:
        return "exam"
    return None


def build_plan(
    *, uid: str, profile: dict, today: date, week_start: date, week_end: date,
    subjects: list[dict], lectures_by_subject: dict[str, list[dict]],
    existing: dict | None, extra_notes: str | None, llm: LLM | None = None, agenda: dict | None = None,
) -> dict:
    """`agenda` = training.agenda(): weak topics and due re-checks, so the plan follows the results."""
    llm = llm or default_llm
    week_iso = week_start.isoformat()
    plan_from = max(week_start, today)
    availability = WeeklyAvailability(**(profile.get("availability") or {}))

    # 1. keep what the student already did this week
    kept = [dict(t) for t in (existing or {}).get("tasks", []) if t.get("is_done")]
    locked: dict[date, int] = {}
    for t in kept:
        d = date.fromisoformat(str(t["day"])[:10])
        if d >= plan_from:
            locked[d] = locked.get(d, 0) + int(t.get("estimated_minutes") or 0)
    skip = {(t["lecture_id"], t["kind"]) for t in kept if t.get("lecture_id") and t.get("kind")}

    # 2. what is left to do
    items, watched = candidates.build_items(subjects, lectures_by_subject, week_end, skip)
    if not items and not kept and not (agenda or {}).get("weak") and not (agenda or {}).get("rechecks"):
        raise MasarkError("Nothing to plan: every added lecture is finished. Add a lecture first.", status_code=422)
    ctx = candidates.build_subject_contexts(subjects, items)

    # 3. AI stage 1: understand the student's note (validated; neutral on any failure)
    brief = build_brief(llm, note=extra_notes, subjects=ctx, today=today, plan_from=plan_from, week_end=week_end)
    for slug, w in brief.weights.items():
        ctx[slug].weight = w
    for slug, d in brief.exam_dates.items():
        ctx[slug].exam = d

    # 4. capacity per day, then the code schedules
    days = [plan_from + timedelta(days=i) for i in range((week_end - plan_from).days + 1)]
    budgets = capacity.budgets_for(days, availability, brief.blocked_days, brief.day_minutes)
    reserved = capacity.reserve_for_expected(subjects, lectures_by_subject, today, plan_from, week_end, budgets)

    def run(extra: dict[date, int]):
        return engine.schedule(PlanInputs(
            plan_from=plan_from, week_end=week_end, budgets=budgets, items=items, subjects=ctx,
            locked_minutes={d: locked.get(d, 0) + extra.get(d, 0) for d in {*locked, *extra}},
            reserved=reserved, watched_ready=watched))

    trained = {t["topic_id"] for t in kept if t.get("topic_id")}
    sessions = [s for s in adaptive.wanted(agenda or {}, {k: c.exam for k, c in ctx.items()}, plan_from, week_end)
                if s["topic_id"] not in trained and s["subject_slug"] in ctx]  # only subjects they still study
    practice, result = adaptive.fit(sessions, days, budgets, locked, run)

    # 5. tasks: done ones keep their ids; new ones continue numbering
    nums = [int(str(t["id"]).rsplit("_", 1)[-1]) for t in kept if str(t.get("id", "")).rsplit("_", 1)[-1].isdigit()]
    n = max(nums, default=-1) + 1
    rows: list[tuple[date, int, int, dict]] = [
        (date.fromisoformat(str(t["day"])[:10]), 0, i, t) for i, t in enumerate(kept)
    ]
    for i, p in enumerate(result.placements):
        it = p.item
        rows.append((p.day, 1, i, {
            "id": f"{week_iso}_{n}", "day": p.day.isoformat(),
            "subject_slug": it.subject_slug, "subject_name": it.subject_name,
            "enrollment_id": it.enrollment_id, "lecture_id": it.lecture_id, "lecture_title": it.lecture_title,
            "kind": it.kind, "estimated_minutes": it.minutes, "is_done": False, "late": p.late,
            "reason": _reason(it, p.day, ctx[it.subject_slug], p.late, today), "note": None,
        }))
        n += 1
    for i, p in enumerate(practice):  # after the day's lecture work
        rows.append((p["day"], 2, i, {
            "id": f"{week_iso}_{n}", "day": p["day"].isoformat(),
            "subject_slug": p["subject_slug"], "subject_name": p["subject_name"],
            "enrollment_id": p.get("enrollment_id"), "lecture_id": None, "lecture_title": p["name"],
            "topic_id": p["topic_id"], "kind": p["kind"], "estimated_minutes": p["minutes"], "is_done": False,
            "late": False, "reason": "recheck" if p["kind"] == "recheck" else "weak", "note": None,
        }))
        n += 1
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    tasks = [r[3] for r in rows]

    # 6. honest warnings (computed, not generated)
    unscheduled = [{
        "enrollment_id": i.enrollment_id, "lecture_id": i.lecture_id, "subject_slug": i.subject_slug,
        "subject_name": i.subject_name, "lecture_title": i.lecture_title, "kind": i.kind,
        "estimated_minutes": i.minutes, "due": i.due.isoformat() if i.due else None,
    } for i in result.unscheduled]
    overload = sum(i.minutes for i in result.unscheduled)
    late_tasks = [t for t in tasks if t.get("late")]
    exam_risk = [
        ctx[u["subject_slug"]].name for u in unscheduled
        if ctx[u["subject_slug"]].exam and 0 <= (ctx[u["subject_slug"]].exam - plan_from).days <= 7
    ]
    warnings = narrative.build_warnings(unscheduled, late_tasks, overload, sorted(set(exam_risk)))

    # 7. AI stage 2: explain the finished plan
    overdue_n = sum(1 for i in items if i.due and i.due < plan_from)
    left_minutes = sum(t['estimated_minutes'] for t in tasks if not t['is_done'])
    facts = [
        f"{len([t for t in tasks if not t['is_done']])} tasks left this week, "
        f"{fmt_minutes_en(left_minutes)} in total (= {fmt_minutes_ar(left_minutes)})",
        f"{len([t for t in tasks if t['is_done']])} tasks of this week are already done",
        *[f"{c.name}: {fmt_minutes_en(c.backlog_minutes)} (= {fmt_minutes_ar(c.backlog_minutes)}) of unfinished work"
          + (f", exam on {c.exam.isoformat()} ({WEEKDAYS[c.exam.weekday()]} / {AR_WEEKDAYS[c.exam.weekday()]})" if c.exam else "")
          for c in ctx.values() if c.backlog_minutes],
    ]
    if overdue_n:
        facts.append(f"{overdue_n} tasks are already overdue and are placed first")
    if late_tasks or unscheduled:
        facts.append(f"{len(late_tasks)} tasks will finish after their deadline; {len(unscheduled)} tasks "
                     f"({fmt_minutes_en(overload)} = {fmt_minutes_ar(overload)}) do not fit this week")
    if practice:
        facts.append("short sessions on topics where the student lost marks: " + ", ".join(
            f"{p['name']} ({p['subject_name']})" for p in practice))
    if brief.blocked_days:
        facts.append("the student cannot study on: " + ", ".join(sorted(d.isoformat() for d in brief.blocked_days)))
    if reserved:
        facts.append("some time is kept free for lectures that are not uploaded yet")
    summary_ar, summary_en, day_notes, narr_model = narrative.build_narrative(
        llm, student_name=profile.get("full_name", "student"),
        level=DEFAULT_LEVEL.get(str(profile.get("academic_level", "secondary")), "secondary"),
        plan_from=plan_from, week_end=week_end, tasks=tasks, facts=facts,
        exam_subject_names=[c.name for c in ctx.values() if c.exam and plan_from <= c.exam <= week_end + timedelta(days=7)],
    )

    return {
        "id": week_iso, "uid": uid, "week_start": week_iso, "week_end": week_end.isoformat(),
        "generated_at": datetime.now(timezone.utc),
        "model_used": narr_model or brief.model or "none",
        "generated_by": "ai+code" if narr_model else "code",
        "tasks": tasks, "summary_ar": summary_ar, "summary_en": summary_en,
        "day_notes": {k: v.model_dump() for k, v in day_notes.items()},
        "known_topics": sorted({t["topic_id"] for t in [*(agenda or {}).get("weak", []), *(agenda or {}).get("rechecks", [])]}),
        "warnings": [w.model_dump() for w in warnings],
        "unscheduled": unscheduled, "overload_minutes": overload,
        "reserved_minutes": {d.isoformat(): m for d, m in reserved.items()},
    }
