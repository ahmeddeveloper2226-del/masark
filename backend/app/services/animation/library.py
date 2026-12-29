"""Animations are chosen once and kept: only the choice (scene, numbers, sentences) is stored, it is drawn new every time.

  users/{uid}/visuals/{hash}       for a text only this student has (a chat, a paper, feedback)
  lesson_visuals/{hash}            for a part of a lesson many students read
  a document: {spec: {kind, params, say} | null, at}
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

import structlog

from app.core.exceptions import AIServiceError
from app.services.docstore import now_utc, store

from . import build, choose

log = structlog.get_logger(__name__)
PER_DAY = 80     # new ones for one student; what is kept does not count
CHOICE = 4       # raise it when choices get better


def visual(uid: str, text: str, *, subject: str, style: str, today: date, shared: bool = False, patience: float = 25, extra: str = "", deep: bool = False) -> dict | None:
    """-> the finished animation of this text, or None when there is nothing to draw (or nobody to choose it right now).
    `deep`: the app or page can play three dimensions."""
    text = text.strip()
    if len(text) < 40:
        return None
    key = hashlib.sha256(f"{CHOICE}|{style}|{subject}|{text}".encode()).hexdigest()[:32]
    path = f"lesson_visuals/{key}" if shared else f"users/{uid}/visuals/{key}"
    kept = store.get(path)
    if kept:
        return _draw(kept.get("spec"), deep, style)
    day = f"users/{uid}/visual_days/{today.isoformat()}"
    today_ = store.get(day) or {}
    if int(today_.get("n") or 0) >= PER_DAY:
        return _draw(choose.at_hand(text, subject, style, extra), deep, style)
    store.increment(day, {"n": 1})
    try:
        spec = choose.choose(text, subject=subject, style=style, patience=patience, careful=shared, seen=tuple(today_.get("films") or ()), extra=extra)
    except AIServiceError:
        return _draw(choose.at_hand(text, subject, style, extra), deep, style)  # not kept: next time somebody can choose
    if spec and spec["kind"] == "ready":     # the next part of the lesson gets another one
        store.set(day, {"films": [*(today_.get("films") or []), spec["params"]["name"]][-40:]}, merge=True)
    store.set(path, {"spec": _plain(spec), "at": now_utc()})
    return _draw(spec, deep, style)


def _plain(spec: dict | None) -> dict | None:
    """Firestore keeps no list inside a list."""
    return {**spec, "params": json.dumps(spec["params"], ensure_ascii=False)} if spec else None


def _draw(spec: dict | None, deep: bool, style: str) -> dict | None:
    if not spec:
        return None
    try:
        return build({**spec, "params": json.loads(spec["params"]) if isinstance(spec["params"], str) else spec["params"]}, deep, style)
    except ValueError:  # a scene became stricter since
        log.info("animation.old_choice", kind=spec.get("kind"))
        return None
