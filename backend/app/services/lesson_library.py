"""Lessons that are written once and read by everybody who needs them.

A lesson from zero costs minutes and a good piece of the AI plan's day, and it holds nothing about one student. So a lesson on
a topic of the curriculum is kept for all students of that school year and explaining style, a lesson of a teacher's session for
that session, and only a lesson on a student's own lecture or own topic belongs to that student.

  lessons/{topic}.{style}.{year}         state: writing | ready | failed, parts, best, version, updated_at
  lessons/task-{session}.{style}         {..., task}
  users/{uid}/lessons/{training}         {...}

A lesson of a school book is written from what the book teaches (books.py); `book`: was all of it read by then?

It is written in the background and can be read while it grows. `best` = told by the best talker; one that was told by the
stand-in is written again later, when there is room (ai_budget).
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import structlog

from app.core.config import get_settings
from app.services import ai_budget, books, lesson
from app.services.docstore import now_utc, store

log = structlog.get_logger(__name__)
VERSION = 1                       # raise it when lessons get better: kept ones are then written again
BOOK_SECONDS = 100                # a student waits: so long pages of the book are read before the lesson is written
STALE = timedelta(minutes=6)      # no new part for so long: the server was restarted in the middle
_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="lessons")
_lock = threading.Lock()
_busy: set[str] = set()


def later(fn, *args) -> None:
    def run():
        try:
            fn(*args)
        except Exception:  # noqa: BLE001
            log.error("lessons.background_failed", fn=getattr(fn, "__name__", "?"), exc_info=True)
    _pool.submit(run)


def teaches(slug: str) -> bool:
    """Is the long way (lesson.write) switched on for this subject? The others get the short one (lesson.write_short)."""
    on = {x.strip() for x in get_settings().LESSONS_FROM_ZERO.split(",")}
    return "all" in on or slug in on


def shared_path(topic_id: str, style: str, level: str) -> str:
    return f"lessons/{topic_id}.{style}.{level.replace(' ', '_').replace('/', '_')}"


def task_path(task: str, style: str) -> str:
    return f"lessons/task-{task}.{style}"


def read(path: str) -> dict:
    """-> {state: none | writing | ready | failed, parts}. A lesson that stopped growing counts as failed."""
    d = store.get(path)
    if not d or d.get("version") != VERSION:
        return {"state": "none", "parts": []}
    state = d["state"]
    if state == "writing" and path not in _busy and d["updated_at"] < now_utc() - STALE:
        state = "failed"
    return {"state": state, "parts": d.get("parts") or []}


def ensure(path: str, spec: dict, extra: dict | None = None) -> None:
    """Writes the lesson unless it is there or somebody is writing it right now. `spec`: the arguments of lesson.write, and `topic_id`:
    the lesson of the book it is about."""
    spec = dict(spec)
    topic_id = spec.pop("topic_id", None)
    in_book = bool(topic_id and books.get(topic_id))
    with _lock:
        if path in _busy:
            return
        _busy.add(path)
    try:
        old = store.get(path)
        long = teaches(spec["slug"])
        kept = bool(old) and old.get("version") == VERSION and old["state"] == "ready" and (old.get("long", True) or not long)
        if kept and in_book and not old.get("book"):     # written before the book was read
            if not books.is_read(topic_id):
                books.want(topic_id)
                return
        elif kept and (old.get("best", True) or old["updated_at"] > now_utc() - timedelta(hours=12) or not ai_budget.room_to_talk()):
            return

        read_so_far: list[dict] = []

        def save(parts: list[dict], state: str = "writing", best: bool = True) -> None:
            read_so_far[:] = parts
            if state == "ready" or not kept:  # an older one stays readable until the new one is done
                store.set(path, {**(extra or {}), "state": state, "parts": parts, "best": best, "long": long, "book": in_book and books.is_read(topic_id), "version": VERSION, "updated_at": now_utc()})
        save([])
        try:
            if in_book:
                books.read(topic_id, BOOK_SECONDS)
                spec["book"] = books.context(topic_id)
            parts, best = (lesson.write if long else lesson.write_short)(**spec, ready=save)
        except Exception:
            save(list(read_so_far), "failed")  # somebody may be reading the first half
            raise
        save(parts, "ready", best)
    finally:
        with _lock:
            _busy.discard(path)


def forget_task(task: str) -> None:
    for d in store.list("lessons", where=("task", task)):
        store.delete(f"lessons/{d['id']}")
