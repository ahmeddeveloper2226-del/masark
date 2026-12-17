"""
Spaced review: a finished lecture comes back for a short review after 1, 3, 7, 14, 30 and 60 days,
so it stays in memory until the exam. How well the student does decides the next gap:

  score >= 0.8  -> next, longer gap          (remembered well)
  0.5 .. 0.8    -> the same gap again        (shaky)
  < 0.5         -> back to 1 day             (forgotten)

The state lives on the lecture itself (review_step, review_due, review_last_score), so deleting the
lecture deletes it too. A review is 3 questions built from the student's own explanation and notes,
or, when there is none, an honest self-rating ("I remembered it all / some / little").
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from app.services import firestore_service as db
from app.services import points
from app.services.schedule_service import display_title, lecture_completed, to_date

INTERVALS = [1, 3, 7, 14, 30, 60]
MAX_DUE_PER_DAY = 6  # never drown the student: the oldest / weakest first, the rest wait a day


def first_due(completed_on: date) -> str:
    return (completed_on + timedelta(days=INTERVALS[0])).isoformat()


def next_schedule(step: int, score: float, today: date) -> tuple[int, str]:
    """-> (new step, next due date ISO)"""
    if score >= 0.8:
        step = min(step + 1, len(INTERVALS) - 1)
    elif score < 0.5:
        step = 0
    return step, (today + timedelta(days=INTERVALS[step])).isoformat()


def _subject(uid: str, eid: str) -> str | None:
    return (db.get_enrollment(uid, eid) or {}).get("subject_slug")


def on_completion_change(uid: str, eid: str, lid: str, was_done: bool, now_done: bool, today: date) -> None:
    """A lecture just became fully done (or was un-ticked): points + review schedule follow it."""
    if now_done and not was_done:
        points.award(uid, f"lecture:{lid}", points.POINTS["lecture_done"], "lecture_done", today, _subject(uid, eid))
        db.update_lecture(uid, eid, lid, {"review_step": 0, "review_due": first_due(today), "review_last_score": None})
    elif was_done and not now_done:
        points.revoke(uid, f"lecture:{lid}")
        db.update_lecture(uid, eid, lid, {"review_step": None, "review_due": None, "review_last_score": None})


def after_update(uid: str, eid: str, current: dict, update: dict, today: date) -> None:
    """Call after writing `update` onto the stored lecture `current`."""
    was = lecture_completed(current)
    now = lecture_completed({**current, **update})
    if was != now:
        on_completion_change(uid, eid, current["id"], was, now, today)


def _completed_on(raw: dict) -> date | None:
    v = raw.get("completed_at")
    if isinstance(v, datetime):
        return v.date()
    return to_date(v) or to_date(raw.get("lecture_date"))


def due_reviews(uid: str, today: date, language: str = "ar") -> dict:
    """{"due": lectures due for review today (or overdue), most urgent first, at most MAX_DUE_PER_DAY,
        "needs_material": how many finished lectures cannot be reviewed yet}

    A review asks questions from the student's OWN notes / explanation, so only lectures that have
    some (notes, or a "Test yourself" chat) are reviewed. The others are counted, so the app can say
    "add notes or test yourself on these lectures to review them".
    Lectures finished before reviews existed get their first review lazily (spread out, not all at once)."""
    subjects = db.list_enrollments(uid)
    by_id = {s["id"]: s for s in subjects}
    notes = db.list_lecture_ids_with_notes(uid)
    explained = db.list_lecture_ids_with_explain(uid)
    due: list[dict] = []
    needs_material = 0
    for raw in db.list_all_lectures_for_user(uid, subjects):
        if not lecture_completed(raw):
            continue
        subj = by_id.get(raw.get("enrollment_id"))
        if not subj:
            continue
        due_iso = raw.get("review_due")
        if not due_iso:
            done_on = _completed_on(raw) or today
            if (today - done_on).days > 60:
                continue  # finished long ago, before reviews existed: not forced back in
            due_iso = max(today, done_on + timedelta(days=1)).isoformat()
            db.update_lecture(uid, subj["id"], raw["id"], {"review_step": 0, "review_due": due_iso})
        d = to_date(due_iso)
        if d is None or d > today:
            continue
        key = f"{subj['id']}__{raw['id']}"  # how notes / chats are keyed (firestore_service._study_key)
        if key not in notes and key not in explained:
            needs_material += 1  # nothing of the student's own to build questions from
            continue
        due.append({
            "enrollment_id": subj["id"], "lecture_id": raw["id"],
            "lecture_title": display_title(raw, language),
            "subject_slug": subj.get("subject_slug"), "subject_name": subj.get("subject_name") or subj.get("subject_slug"),
            "color_accent": subj.get("color_accent") or "#14B8A2",
            "due": d.isoformat(), "overdue_days": (today - d).days, "step": int(raw.get("review_step") or 0),
            "last_score": raw.get("review_last_score"),
            "has_material": True,
        })
    due.sort(key=lambda r: (-r["overdue_days"], r["last_score"] if r["last_score"] is not None else 1.0))
    return {"due": due[:MAX_DUE_PER_DAY], "needs_material": needs_material}


def complete_review(uid: str, eid: str, lid: str, score: float, today: date) -> dict:
    lec = db.get_lecture(uid, eid, lid) or {}
    step = int(lec.get("review_step") or 0)
    new_step, nxt = next_schedule(step, score, today)
    db.update_lecture(uid, eid, lid, {"review_step": new_step, "review_due": nxt, "review_last_score": round(score, 3)})
    # points only for a review that was due, once per scheduled review (an extra early review
    # still helps memory and moves the schedule, but earns nothing)
    was_due = to_date(lec.get("review_due"))
    earned = 0
    if was_due is not None and was_due <= today:
        pts = points.POINTS["review_done"] + (points.POINTS["review_strong"] if score >= 0.8 else 0)
        if points.award(uid, f"review:{lid}:{was_due.isoformat()}", pts, "review_done", today, _subject(uid, eid)):
            earned = pts
    return {"next_due": nxt, "step": new_step, "interval_days": INTERVALS[new_step], "points": earned}
