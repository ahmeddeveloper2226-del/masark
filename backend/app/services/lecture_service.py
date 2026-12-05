"""Lecture mutations shared by the routes: keeps `completed_at` and the per-subject
counters consistent no matter which field the client changed."""
from __future__ import annotations

from datetime import datetime, timezone

from app.models.subject import LectureType
from app.services import firestore_service as db
from app.services.schedule_service import lecture_completed, to_date


def recount_subject(uid: str, enrollment_id: str) -> tuple[int, int]:
    lectures = db.list_lectures(uid, enrollment_id)
    total = len(lectures)
    done = sum(1 for l in lectures if lecture_completed(l))
    db.update_enrollment(uid, enrollment_id, {"total_lectures": total, "completed_lectures": done})
    return total, done


def next_number(lectures: list[dict]) -> int:
    return max((int(l.get("number") or 0) for l in lectures), default=0) + 1


def new_lecture_doc(payload, today, existing: list[dict]) -> dict:
    kind = payload.type
    return {
        "type": kind.value,
        "number": payload.number or next_number(existing),
        "title": payload.title,  # None -> the API shows a default "Lecture N"
        "lecture_date": (payload.lecture_date or today).isoformat(),
        "url": payload.url if kind is LectureType.ONLINE else None,
        "duration_min": payload.duration_min if kind is LectureType.ONLINE else None,
        "homework_min": payload.homework_min,
        "watch_done": False if kind is LectureType.ONLINE else None,
        "homework_done": False,
        "completed_at": None,
        "schema_version": 2,
    }


def apply_update(current: dict, changes: dict) -> dict:
    """Merge client changes into the stored lecture and return the Firestore update
    (adds completed_at when the lecture just became fully done, clears it when undone)."""
    upd = dict(changes)
    if "lecture_date" in upd and upd["lecture_date"] is not None:
        upd["lecture_date"] = to_date(upd["lecture_date"]).isoformat()
    if current.get("type") == "offline":
        upd.pop("watch_done", None)  # nothing to watch
        upd.pop("url", None)
        upd.pop("duration_min", None)
    merged = {**current, **upd}
    was, now = lecture_completed(current), lecture_completed(merged)
    if now and not was:
        upd["completed_at"] = datetime.now(timezone.utc)
    elif was and not now:
        upd["completed_at"] = None
    return upd
