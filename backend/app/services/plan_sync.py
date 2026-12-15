"""Keeps the weekly plan and the lectures consistent: ticking a plan task ticks the lecture's
watch/homework, and ticking a lecture ticks the matching plan task."""
from __future__ import annotations

from datetime import date

from app.services import firestore_service as db
from app.services import lecture_service, reviews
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


def complete_lecture(uid: str, tz_name: str | None, enrollment_id: str, lecture: dict,
                     today: date | None = None) -> bool:
    """Mark a lecture fully done (watched for online ones + homework), recount the subject and
    tick its plan tasks. Returns False when it was already done (nothing changed)."""
    changes = {"homework_done": True}
    if lecture.get("type") != "offline":
        changes["watch_done"] = True
    if all(bool(lecture.get(k)) for k in changes):
        return False
    update = lecture_service.apply_update(lecture, changes)
    db.update_lecture(uid, enrollment_id, lecture["id"], update)
    lecture_service.recount_subject(uid, enrollment_id)
    reviews.after_update(uid, enrollment_id, lecture, update, today or today_in_tz(tz_name))
    for field, kind in (("watch_done", "watch"), ("homework_done", "homework")):
        if field in update:
            mark_plan_tasks(uid, tz_name, enrollment_id, lecture["id"], kind, True, today)
    return True


def set_homework(uid: str, tz_name: str | None, enrollment_id: str, lecture: dict, changes: dict,
                 today: date | None = None) -> None:
    """Change a lecture's homework (done, score) from somewhere other than its own screen."""
    today = today or today_in_tz(tz_name)
    update = lecture_service.apply_update(lecture, changes)
    db.update_lecture(uid, enrollment_id, lecture["id"], update)
    lecture_service.recount_subject(uid, enrollment_id)
    reviews.after_update(uid, enrollment_id, lecture, update, today)
    if "homework_done" in update:
        mark_plan_tasks(uid, tz_name, enrollment_id, lecture["id"], "homework", bool(update["homework_done"]), today)


def mark_topic(uid: str, topic_id: str, kind: str, today: date) -> None:
    """A training session / re-check was finished: tick it in this week's plan."""
    week_iso = _week_bounds(today)[0].isoformat()
    plan = db.get_study_plan(uid, week_iso)
    for t in (plan or {}).get("tasks", []):
        if t.get("topic_id") == topic_id and t.get("kind") == kind and not t.get("is_done"):
            t["is_done"] = True
            db.save_study_plan(uid, week_iso, plan)
            return
