"""Stage 2: the AI explains the FINISHED plan in friendly Egyptian Arabic + English.

It is given facts only, and its output is VERIFIED before it is shown:
  * every number it writes must come from the facts (see app/services/grounding.py);
  * it may only name subjects that are really in the plan (a day tip: only that day's subjects,
    plus subjects with an exam coming);
  * day tips are only kept for days that really have tasks.
Anything that fails a check is replaced by plain, correct template text, so the student never
sees an invented lecture, number or subject. If the AI is down, templates are used for everything."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date

import structlog

from app.core.exceptions import AIServiceError
from app.models.study_plan import DayNote, PlanWarning
from app.services import grounding as G
from app.services.planner import prompts
from app.services.planner.brief import LLM, WEEKDAYS, parse_json

log = structlog.get_logger()

_fmt_minutes_en = G.fmt_minutes_en  # kept for older imports


def build_warnings(unscheduled: list[dict], late_tasks: list[dict], overload_minutes: int,
                   exam_risk: list[str]) -> list[PlanWarning]:
    out: list[PlanWarning] = []
    if overload_minutes > 0:
        out.append(PlanWarning(
            code="overload",
            ar=f"فاضل شغل حوالي {G.fmt_minutes_ar(overload_minutes)} مش هيتسع الأسبوع ده، هيتنقل للأسبوع الجاي.",
            en=f"About {G.fmt_minutes_en(overload_minutes)} of work does not fit this week and moves to next week.",
        ))
    if late_tasks or any(u.get("due") for u in unscheduled):
        n = len(late_tasks) + sum(1 for u in unscheduled if u.get("due"))
        out.append(PlanWarning(
            code="late_homework",
            ar=f"{n} مهمة هتتأخر عن معادها (قبل المحاضرة الجاية). زوّد وقت المذاكرة لو تقدر.",
            en=f"{n} task(s) will miss their deadline (before the next lecture). Add study time if you can.",
        ))
    for name in exam_risk:
        out.append(PlanWarning(
            code="exam_risk",
            ar=f"امتحان {name} قرّب وفيه شغل متبقي، ركّز عليه.",
            en=f"The {name} exam is close and work remains: focus on it.",
        ))
    return out


def _day_label(day: str) -> tuple[str, str]:
    d = date.fromisoformat(day)
    return f"{G.AR_WEEKDAYS[d.weekday()]} {d.day}/{d.month}", f"{WEEKDAYS[d.weekday()]} {d.day}/{d.month}"


def template_text(tasks: list[dict], unscheduled_count: int) -> tuple[str, str, dict[str, DayNote]]:
    """Used when the AI is unavailable or its text failed a check. Plain, accurate, bilingual."""
    by_day: dict[str, list[dict]] = defaultdict(list)
    for t in tasks:
        by_day[t["day"]].append(t)
    pending = [t for t in tasks if not t.get("is_done")]
    total = sum(int(t["estimated_minutes"]) for t in pending)
    if pending:
        ar = f"خطتك للأسبوع: {len(pending)} مهمة (حوالي {G.fmt_minutes_ar(total)}). خطوة بخطوة وهتخلص."
        en = f"Your week: {len(pending)} tasks (about {G.fmt_minutes_en(total)}). One step at a time."
    else:
        ar, en = "خلصت كل مهام الأسبوع، برافو عليك!", "Every task of this week is done. Great job!"
    notes: dict[str, DayNote] = {}
    for day, ts in by_day.items():
        left = [t for t in ts if not t.get("is_done")]
        if not left:
            notes[day] = DayNote(ar="خلصت مهام اليوم ده 👏", en="All of this day's tasks are done.")
            continue
        subjects = list(dict.fromkeys(t["subject_name"] for t in left))
        mins = sum(int(t["estimated_minutes"]) for t in left)
        first = left[0]
        first_ar, first_en = {
            "watch": ("شوف", "watch"), "training": ("تدريب", "a training session in"), "recheck": ("اختبار قصير", "a short re-check in"),
        }.get(first.get("kind") or "", ("حل واجب", "do the homework of"))
        notes[day] = DayNote(
            ar=f"ابدأ بـ{first_ar} {first['subject_name']}، والمجموع {G.fmt_minutes_ar(mins)} ({'، '.join(subjects[:3])}).",
            en=f"Start: {first_en} {first['subject_name']}. Total {G.fmt_minutes_en(mins)} ({', '.join(subjects[:3])}).",
        )
    return ar, en, notes


def _task_line(t: dict) -> str:
    kind = {"watch": "watch the lecture", "training": "short training on a weak topic",
            "recheck": "short re-check of a topic they trained on"}.get(t.get("kind") or "", "do the homework")
    flags = []
    if t.get("reason") == "overdue":
        flags.append("OVERDUE")
    elif t.get("late"):
        flags.append("after its deadline")
    elif t.get("reason") == "due_soon":
        flags.append("due very soon")
    elif t.get("reason") == "exam":
        flags.append("exam within a week")
    elif t.get("reason") == "weak":
        flags.append("they lost marks on it")
    title = (t.get("lecture_title") or "").strip()
    return (f"{t['subject_name']} | {title or 'lecture'} | {kind} | "
            f"{G.fmt_minutes_en(int(t['estimated_minutes']))} = {G.fmt_minutes_ar(int(t['estimated_minutes']))}"
            + (f" | {', '.join(flags)}" if flags else ""))


def build_narrative(
    llm: LLM, *, student_name: str, level: str, plan_from: date, week_end: date,
    tasks: list[dict], facts: list[str], exam_subject_names: list[str] | None = None,
) -> tuple[str, str, dict[str, DayNote], str | None]:
    """-> (summary_ar, summary_en, day_notes, model_used or None if templates were used)."""
    pending_tasks = [t for t in tasks if not t.get("is_done")]
    fb_ar, fb_en, fb_notes = template_text(tasks, 0)
    if not pending_tasks:
        return fb_ar, fb_en, fb_notes, None

    by_day: dict[str, list[dict]] = defaultdict(list)
    for t in pending_tasks:                     # done tasks are not the AI's business
        by_day[t["day"]].append(t)

    day_lines, day_sources = [], {}
    for day in sorted(by_day):
        label_ar, label_en = _day_label(day)
        mins = sum(int(t["estimated_minutes"]) for t in by_day[day])
        lines = [f"  - {_task_line(t)}" for t in by_day[day]]
        block = (f"- {day} ({label_en} / {label_ar}): {len(by_day[day])} tasks, "
                 f"{G.fmt_minutes_en(mins)} = {G.fmt_minutes_ar(mins)}\n" + "\n".join(lines))
        day_lines.append(block)
        day_sources[day] = block

    prompt = prompts.NARRATIVE_USER.format(
        name=student_name, level=level, start=plan_from.isoformat(), end=week_end.isoformat(),
        facts="\n".join(f"- {f}" for f in facts), days="\n".join(day_lines),
    )

    # what the AI is allowed to say
    week_numbers = G.allowed_numbers([*facts, *day_lines, plan_from.isoformat(), week_end.isoformat()])
    plan_subjects = G.slugs_for_names(t["subject_name"] for t in tasks)
    exam_slugs = G.slugs_for_names(exam_subject_names or [])

    try:
        raw, model = llm(prompt, system=prompts.NARRATIVE_SYSTEM, json_mode=True, max_tokens=3072, reasoning_effort="low")
        data = parse_json(raw)
        sar, sen = str(data.get("summary_ar") or "").strip()[:300], str(data.get("summary_en") or "").strip()[:300]
        if not sar or not sen:
            raise ValueError("missing summary")

        used_ai = False
        if G.is_grounded(sar, numbers=week_numbers, subject_slugs=plan_subjects) and \
                G.is_grounded(sen, numbers=week_numbers, subject_slugs=plan_subjects):
            used_ai = True
        else:
            log.warning("planner.narrative_summary_rejected", ar=sar[:120], en=sen[:120])
            sar, sen = fb_ar, fb_en

        notes: dict[str, DayNote] = {}
        raw_notes = data.get("day_notes")
        if isinstance(raw_notes, dict):
            for day, n in raw_notes.items():
                if day not in by_day or not isinstance(n, dict):
                    continue
                ar, en = str(n.get("ar") or "").strip()[:200], str(n.get("en") or "").strip()[:200]
                if not ar or not en:
                    continue
                nums = G.allowed_numbers([day_sources[day], *facts])
                subj = G.slugs_for_names(t["subject_name"] for t in by_day[day]) | exam_slugs
                if G.is_grounded(ar, numbers=nums, subject_slugs=subj) and G.is_grounded(en, numbers=nums, subject_slugs=subj):
                    notes[day] = DayNote(ar=ar, en=en)
                    used_ai = True
                else:
                    log.warning("planner.narrative_day_rejected", day=day, ar=ar[:120], en=en[:120])
        for day, n in fb_notes.items():          # any day the AI skipped or got wrong gets the template
            notes.setdefault(day, n)
        return sar, sen, notes, (model if used_ai else None)
    except (AIServiceError, ValueError, json.JSONDecodeError):
        log.warning("planner.narrative_failed", exc_info=True)
        return fb_ar, fb_en, fb_notes, None
