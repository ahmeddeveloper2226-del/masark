"""
Weak spots: every question a student got wrong or only half right is kept, per subject, wherever it happened: "Test your
understanding", a spaced review, a photographed paper, work a teacher marked. The student can practise them again;
answering the same point right twice in a row closes it ("fixed"). One wrong answer resets the count.

  users/{uid}/weak_spots/{id}: subject, lecture, question, the student's answer, the feedback,
                               hits (right answers in a row), resolved
"""
from __future__ import annotations

import hashlib

from app.services import points, subject_catalog
from app.services.docstore import now_utc, store
from app.services.schedule_service import display_title

FIX_AFTER = 2


def _coll(uid: str) -> str:
    return f"users/{uid}/weak_spots"


def spot_id(lecture_id: str, question: str) -> str:
    return hashlib.sha1(f"{lecture_id}|{question.strip().lower()}".encode()).hexdigest()[:20]


def record(uid: str, *, enrollment: dict, lecture: dict, question: str, answer: str, verdict: str,
           feedback: str) -> None:
    """Called for every answer graded partial / wrong. The same question again just updates it."""
    if verdict == "correct":
        return
    sid = spot_id(lecture.get("id", ""), question)
    path = f"{_coll(uid)}/{sid}"
    old = store.get(path)
    store.set(path, {
        "enrollment_id": enrollment.get("id"),
        "subject_slug": enrollment.get("subject_slug"),
        "subject_name": enrollment.get("subject_name") or enrollment.get("subject_slug"),
        "color_accent": enrollment.get("color_accent") or "#14B8A2",
        "lecture_id": lecture.get("id"),
        "lecture_title": display_title(lecture),
        "question": question[:300],
        "answer": answer[:800],
        "feedback": feedback[:600],
        "verdict": verdict,
        "hits": 0,
        "resolved": False,
        "created_at": (old or {}).get("created_at") or now_utc(),
        "updated_at": now_utc(),
        "misses": int((old or {}).get("misses") or 0) + 1,
    })


def work_id(source: str, key: str) -> str:
    return hashlib.sha1(f"{source}|{key}".encode()).hexdigest()[:20]


def sync(uid: str, source: str, meta: dict, items: list[dict]) -> None:
    """The wrong answers of one marked paper or work (`source` = its id in the academic record) on the list: new ones are
    added, corrected ones leave, and what was already practised keeps its place. No items = the paper is gone."""
    lost = {work_id(source, i["key"]): i for i in items
            if i.get("marks") is not None and i.get("max_marks") and i["marks"] < i["max_marks"] and i.get("question")}
    for old in store.list(_coll(uid), where=("source", source)):
        if old["id"] not in lost:
            store.delete(f"{_coll(uid)}/{old['id']}")
    title = display_title(meta["lecture"]) if meta.get("lecture") else meta.get("title") or ""
    for sid, i in lost.items():
        path = f"{_coll(uid)}/{sid}"
        old = store.get(path)
        same = bool(old) and old.get("question") == i["question"][:900]
        fresh = {"answer": (i.get("answer") or "")[:800], "feedback": (i.get("feedback") or "")[:600], "hits": 0, "resolved": False,
                 "misses": 1, "created_at": now_utc(), "updated_at": now_utc()}
        store.set(path, {
            "source": source, "work_kind": meta.get("kind"), "enrollment_id": meta.get("enrollment_id"), "subject_slug": meta.get("subject_slug"),
            "subject_name": meta.get("subject_name") or meta.get("subject_slug"),
            "color_accent": subject_catalog.color_for(meta.get("subject_slug") or ""), "lecture_id": meta.get("lecture_id"),
            "lecture_title": title, "topic_ids": i.get("topic_ids") or [], "question": i["question"][:900],
            "verdict": "partial" if i["marks"] else "wrong", **({} if same else fresh)}, merge=same)


def everything(uid: str) -> list[dict]:
    return store.list(_coll(uid))


def hit(uid: str, sid: str) -> None:
    """A question just like this one was solved: it counts as once right."""
    spot = get(uid, sid)
    if spot and not spot.get("resolved"):
        apply_answer(uid, sid, spot.get("answer") or "", "correct", spot.get("feedback") or "")


def list_open(uid: str, enrollment_id: str | None = None) -> list[dict]:
    rows = [r for r in store.list(_coll(uid)) if not r.get("resolved")]
    if enrollment_id:
        rows = [r for r in rows if r.get("enrollment_id") == enrollment_id]
    rows.sort(key=lambda r: (-int(r.get("misses") or 1), str(r.get("updated_at") or "")))
    return rows


def counts_by_subject(uid: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in list_open(uid):
        out[r.get("enrollment_id") or ""] = out.get(r.get("enrollment_id") or "", 0) + 1
    return out


def get(uid: str, sid: str) -> dict | None:
    return store.get(f"{_coll(uid)}/{sid}")


def apply_answer(uid: str, sid: str, answer: str, verdict: str, feedback: str) -> dict:
    spot = get(uid, sid) or {}
    hits = int(spot.get("hits") or 0) + 1 if verdict == "correct" else 0
    resolved = hits >= FIX_AFTER
    store.set(f"{_coll(uid)}/{sid}", {
        "hits": hits, "resolved": resolved, "answer": answer[:800], "feedback": feedback[:600],
        "verdict": verdict, "updated_at": now_utc(),
        "misses": int(spot.get("misses") or 1) + (0 if verdict == "correct" else 1),
    }, merge=True)
    earned = 0
    if resolved:
        if points.award(uid, f"weak:{sid}", points.POINTS["weak_spot_fixed"], "weak_spot_fixed", subject=spot.get("subject_slug")):
            earned = points.POINTS["weak_spot_fixed"]
    return {"verdict": verdict, "feedback": feedback, "hits": hits, "resolved": resolved,
            "needed": FIX_AFTER, "points": earned}


def dismiss(uid: str, sid: str) -> None:
    store.set(f"{_coll(uid)}/{sid}", {"resolved": True, "dismissed": True, "updated_at": now_utc()}, merge=True)
