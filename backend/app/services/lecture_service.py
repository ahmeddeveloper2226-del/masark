"""Lecture mutations shared by the routes: keeps `completed_at` and the per-subject
counters consistent no matter which field the client changed."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.models.subject import LectureType
from app.core.exceptions import MasarkError
from app.services import books, curriculum, subject_catalog
from app.services import firestore_service as db
from app.services.schedule_service import lecture_completed, to_date


def new_subject_doc(uid: str, slug: str, name: str, *, start: date, upload_days=(), offline_days=(), color: str | None = None,
                    exam_date: date | None = None, difficulty: int | None = None) -> dict:
    return {
        "uid": uid, "subject_name": name, "subject_slug": slug,
        "upload_days": list(upload_days), "offline_days": list(offline_days), "start_date": start.isoformat(),
        "color_accent": color or subject_catalog.color_for(slug),
        "exam_date": exam_date.isoformat() if exam_date else None, "difficulty": difficulty,
        "total_lectures": 0, "completed_lectures": 0, "dismissed_slots": [], "schema_version": 2,
    }


def recount_subject(uid: str, enrollment_id: str) -> tuple[int, int]:
    lectures = db.list_lectures(uid, enrollment_id)
    total = len(lectures)
    done = sum(1 for l in lectures if lecture_completed(l))
    db.update_enrollment(uid, enrollment_id, {"total_lectures": total, "completed_lectures": done})
    return total, done


def next_number(lectures: list[dict]) -> int:
    return max((int(l.get("number") or 0) for l in lectures), default=0) + 1


def topic_fields(uid: str, topic_ids: list[str] | None) -> dict:
    """Checked topic ids for a lecture doc, with the names of the student's own topics beside them."""
    ids = list(dict.fromkeys(topic_ids or []))
    for t in ids:
        books.want(t)  # somebody will learn it: read it in the book
    for t in ids:
        if not curriculum.is_valid(uid, t):
            raise MasarkError("Unknown topic.", status_code=422)
    own = {c["id"]: c.get("name", "") for c in curriculum.custom_for(uid)} if any(t.startswith("x.") for t in ids) else {}
    return {"topic_ids": ids, "custom_topics": {t: own[t] for t in ids if t in own}}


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


def past_lecture_dates(upload_days: list[int], offline_days: list[int], today: date, count: int) -> list[tuple[date, str]]:
    """Dates (oldest first) and types of `count` lectures that already happened, ending today:
    the subject's own scheduled weekdays walked backwards, or one a week if it has no schedule.
    A day that is only an offline day gives an offline lecture; otherwise online."""
    if count <= 0:
        return []
    upload, offline = set(upload_days or []), set(offline_days or [])
    days = upload | offline
    out: list[tuple[date, str]] = []
    d = today
    if days:
        while len(out) < count:
            if d.weekday() in days:
                out.append((d, "offline" if d.weekday() in offline and d.weekday() not in upload else "online"))
            d -= timedelta(days=1)
    else:
        for i in range(count):
            out.append((today - timedelta(days=7 * i), "online"))
    return list(reversed(out))


def seed_existing_lectures(uid: str, enrollment_id: str, subject: dict, today: date,
                           existing: int, finished: int) -> None:
    """Create the lectures a student already had when adding the subject. The oldest `finished`
    ones are fully done (watched + homework); the rest are open, so they show up as backlog."""
    for i, (d, kind) in enumerate(past_lecture_dates(subject.get("upload_days") or [], subject.get("offline_days") or [],
                                                     today, existing)):
        done = i < finished
        db.create_lecture(uid, enrollment_id, {
            "type": kind,
            "number": i + 1,
            "title": None,
            "lecture_date": d.isoformat(),
            "url": None,
            "duration_min": None,
            "homework_min": None,
            "watch_done": (done if kind == "online" else None),
            "homework_done": done,
            "completed_at": datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc) if done else None,
            "schema_version": 2,
        })
    recount_subject(uid, enrollment_id)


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
    if upd.get("homework_status"):
        upd["homework_done"] = upd["homework_status"] == "done"
        if upd["homework_done"]:
            upd["homework_status"] = None  # done is homework_done itself
    elif "homework_done" in upd:
        upd["homework_status"] = None      # an old "stuck" must not come back when it is un-ticked
    if upd.get("homework_done") is False:
        upd["homework_score"] = None
    merged = {**current, **upd}
    was, now = lecture_completed(current), lecture_completed(merged)
    if now and not was:
        upd["completed_at"] = datetime.now(timezone.utc)
    elif was and not now:
        upd["completed_at"] = None
    return upd
