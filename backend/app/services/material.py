"""What the student produced about a lecture: their explanation chat + their notes / rules.
Questions (reviews, practice, training) are built from this, never from guesses about the lecture."""
from __future__ import annotations

from app.services import firestore_service as db


def of_lecture(uid: str, enrollment_id: str, lecture_id: str) -> list[dict]:
    state = db.get_lecture_explain(uid, enrollment_id, lecture_id)
    history = [{"role": m["role"], "content": m["content"]} for m in state.get("messages", []) if m.get("content")]
    notes = db.get_lecture_notes(uid, enrollment_id, lecture_id)
    text = "\n".join(x for x in (notes.get("notes", ""), notes.get("rules", "")) if x and x.strip())
    if text:
        history = [{"role": "user", "content": f"My notes on this lecture:\n{text}"}] + history
    return history
