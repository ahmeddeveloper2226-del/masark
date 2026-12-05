"""
The coach chat used to answer with NO knowledge of the student, so when asked for a study plan it
made one up (subjects, lectures and times the student never had). Now every coach turn is given a
compact, code-computed snapshot of the student's real data, and the coach is told to use only that.

`build_context(...)` is pure (takes plain dicts), so it is easy to test; `load_context(uid)` reads
Firestore and calls it.
"""
from __future__ import annotations

import re
from datetime import date

from app.models.user import WeeklyAvailability
from app.services.grounding import AR_WEEKDAYS, fmt_minutes_ar, fmt_minutes_en
from app.services.planner.brief import WEEKDAYS
from app.services.planner.today_view import plan_today_view
from app.services.schedule_service import build_today, to_date

_MAX_TASK_LINES = 8


def _day(d: date) -> str:
    return f"{d.isoformat()} ({WEEKDAYS[d.weekday()]} / {AR_WEEKDAYS[d.weekday()]})"


def build_context(
    *, profile: dict, today: date, subjects: list[dict], lectures_by_subject: dict[str, list[dict]],
    plan: dict | None,
) -> str:
    lang = profile.get("language", "ar")
    lines: list[str] = []
    name = (profile.get("full_name") or "").split(" ")[0]
    if name:
        lines.append(f"Student first name: {name}")
    lines.append(f"Today: {_day(today)}")
    av = WeeklyAvailability(**(profile.get("availability") or {}))
    off = ", ".join(WEEKDAYS[d] for d in av.off_days) or "none"
    lines.append(f"Study time the student chose: {av.weekday_hours:g}h on weekdays, {av.weekend_hours:g}h on Fri/Sat, off days: {off}")

    if not subjects:
        lines.append("SUBJECTS: none added yet (the student must add subjects in the Subjects tab first).")
        return "\n".join(lines)

    today_out = build_today(today, subjects, lectures_by_subject, language=lang)
    lines.append("SUBJECTS:")
    for s in subjects:
        lecs = lectures_by_subject.get(s["id"], [])
        done = sum(1 for l in lecs if l.get("homework_done") and (l.get("type") == "offline" or l.get("watch_done")))
        mine = [t for t in today_out.tasks if t.enrollment_id == s["id"]]
        exam = to_date(s.get("exam_date"))
        lines.append(
            f"- {s.get('subject_name', '')}: {len(lecs)} lectures added, {done} fully done, "
            f"{sum(1 for t in mine if t.kind == 'watch')} to watch, {sum(1 for t in mine if t.kind == 'homework')} homework left, "
            f"{sum(1 for t in mine if t.overdue)} overdue"
            + (f", exam on {_day(exam)}" if exam and exam >= today else "")
        )

    if today_out.tasks:
        lines.append(f"UNFINISHED WORK (most urgent first, {len(today_out.tasks)} items in total):")
        for t in today_out.tasks[:_MAX_TASK_LINES]:
            due = f", due {_day(t.due)}" if t.due else ""
            lines.append(f"- {t.subject_name} | {t.lecture_title} | {'watch' if t.kind == 'watch' else 'homework'}"
                         f"{due}{' | OVERDUE' if t.overdue else ''}")
        if len(today_out.tasks) > _MAX_TASK_LINES:
            lines.append(f"- ... and {len(today_out.tasks) - _MAX_TASK_LINES} more")
    else:
        lines.append("UNFINISHED WORK: nothing, every added lecture is finished.")
    if today_out.pending_slots:
        lines.append(f"Lectures expected on the schedule but not added to the app yet: {today_out.pending_slots}")

    if not plan:
        lines.append("THIS WEEK'S PLAN: not built yet (the student can press 'Build my plan').")
    else:
        tasks = plan.get("tasks") or []
        left = [t for t in tasks if not t.get("is_done")]
        lines.append(f"THIS WEEK'S PLAN: {len(tasks)} tasks, {len(tasks) - len(left)} done, {len(left)} left "
                     f"({fmt_minutes_en(sum(int(t.get('estimated_minutes') or 0) for t in left))}).")
        view = plan_today_view(plan, today)
        if view and view["left"]:
            lines.append(f"TODAY'S PLAN ({view['left_count']} left, {fmt_minutes_en(view['left_minutes'])} = "
                         f"{fmt_minutes_ar(view['left_minutes'])}):")
            for t in view["left"][:_MAX_TASK_LINES]:
                lines.append(f"- {t.get('subject_name')} | {t.get('lecture_title') or ''} | "
                             f"{'watch' if t.get('kind') == 'watch' else 'homework'} | {fmt_minutes_en(int(t.get('estimated_minutes') or 0))}")
        elif view:
            lines.append("TODAY'S PLAN: all done for today.")
        else:
            lines.append("TODAY'S PLAN: no tasks planned today.")
        if view and view["missed_count"]:
            lines.append(f"Plan tasks left over from earlier days this week: {view['missed_count']}")
    return "\n".join(lines)


def load_context(uid: str) -> str:
    """Reads the student's data and builds the coach context. Never raises: worst case, a minimal context."""
    from app.services import firestore_service as db
    from app.services.progress_service import _week_bounds
    from app.services.schedule_service import today_in_tz

    try:
        profile = db.get_user(uid) or {}
        today = today_in_tz(profile.get("timezone"))
        subjects = db.list_enrollments(uid)
        by_subject: dict[str, list[dict]] = {s["id"]: [] for s in subjects}
        for lec in db.list_all_lectures_for_user(uid, subjects):
            by_subject.setdefault(lec["enrollment_id"], []).append(lec)
        week_start, _ = _week_bounds(today)
        plan = db.get_study_plan(uid, week_start.isoformat())
        return build_context(profile=profile, today=today, subjects=subjects, lectures_by_subject=by_subject, plan=plan)
    except Exception:  # noqa: BLE001 - the chat must still work if one read fails
        return "Student data could not be loaded right now. Do not guess any facts about the student."


# ---------------------------------------------------------------- quick actions for the app
_PLAN_WORDS = re.compile(
    r"(خط[ةه]|جدول|نظ[ّ]?م|رتب|plan|schedule|timetable|organi[sz]e)", re.IGNORECASE)
_NOW_WORDS = re.compile(r"(اذاكر ايه|أذاكر إيه|اذاكر إيه|ابدأ ب|ابدا ب|what should i study|where do i start|start with)", re.IGNORECASE)


def suggested_action(message: str) -> str | None:
    """Which app button to show under the coach's answer: 'plan' (open/build the real plan)."""
    text = message or ""
    if _PLAN_WORDS.search(text) or _NOW_WORDS.search(text):
        return "plan"
    return None


def suggestions(lang: str, has_plan: bool) -> list[str]:
    if lang == "en":
        return [
            "What should I study now?",
            "I'm behind on my lectures, help me",
            "Today's plan" if has_plan else "Build me a plan for this week",
            "I can't focus",
        ]
    return [
        "أذاكر إيه دلوقتي؟",
        "أنا متراكم عليا محاضرات، ساعدني",
        "إيه خطة النهاردة؟" if has_plan else "اعملي خطة للأسبوع",
        "مش عارف أركز",
    ]
