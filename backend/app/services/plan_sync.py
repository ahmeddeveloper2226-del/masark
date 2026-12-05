"""Keeps the weekly plan and the lectures consistent: ticking a plan task ticks the lecture's
watch/homework, and ticking a lecture ticks the matching plan task."""
from __future__ import annotations

from datetime import date

from app.services import firestore_service as db
from app.services.progress_service import _week_bounds
from app.services.schedule_service import today_in_tz


def mark_plan_tasks(uid: str, tz_name: str | None, enrollment_id: str, lecture_id: str,
                    kind: str, done: bool, today: date | None = None) -> int:
    """Set is_done on this week's plan tasks for (lecture, kind). Returns how many changed."""
    today = today or today_in_tz(tz_name)
    week_iso = _week_bounds(today)[0].isoformat()
    plan = db.get_study_plan(uid, week_iso)
    if not plan:
        return 0
    changed = 0
    for t in plan.get("tasks", []):
        if t.get("lecture_id") == lecture_id and t.get("kind") == kind and bool(t.get("is_done")) != done:
            t["is_done"] = done
            changed += 1
    if changed:
        db.save_study_plan(uid, week_iso, plan)
    return changed
