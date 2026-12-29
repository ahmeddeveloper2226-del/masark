"""Who gets the AI plan's daily tokens when there are not enough: photos of papers first, explanations after them.

Only one model can read photos, and the same model talks the best Egyptian Arabic. An explanation has a stand-in
(the solver model), a photo has none. So explanations use the shared model only while there is plenty left and no
paper is waiting; what the stand-in writes is a draft that is written again once there is room (papers._draft).

  ai_usage/{YYYYMMDDHH}   {hour, vision, asks}: tokens used and questions asked in that hour
"""
from __future__ import annotations

from datetime import timedelta

import structlog

from app.core.config import get_settings
from app.services.docstore import now_utc, store

log = structlog.get_logger()


def used(model: str, response) -> None:
    """Count what one answer of the shared model cost. Never breaks the answer itself."""
    if model != get_settings().GROQ_VISION_MODEL:
        return
    tokens = getattr(getattr(response, "usage", None), "total_tokens", None)
    if not isinstance(tokens, int):
        return
    try:
        hour = now_utc().strftime("%Y%m%d%H")
        store.increment(f"ai_usage/{hour}", {"vision": tokens, "asks": 1}, extra={"hour": hour})
    except Exception:  # noqa: BLE001
        log.warning("ai_budget.not_counted", exc_info=True)


def room_to_talk() -> bool:
    """May an explanation use the model that also reads the photos?"""
    return _room(get_settings().EXPLANATIONS_SHARE)


def room_for_a_second_look() -> bool:
    """A paper is read twice (vision.look_again) while that does not take the first reading away from another one."""
    return _room(get_settings().SECOND_LOOK_SHARE)


def room_for_books(night: bool = False) -> bool:
    """Reading a school book (books.py): behind the papers of the students."""
    return _room(get_settings().BOOKS_SHARE * (0.5 if night else 1))


def _room(share: float) -> bool:
    cfg = get_settings()
    if cfg.VISION_TOKENS_PER_DAY <= 0:
        return True  # a paid plan: no daily limit to share
    try:
        if store.list("paper_queue", limit=1):
            return False
        since = (now_utc() - timedelta(hours=24)).strftime("%Y%m%d%H")
        day = [d for d in store.list("ai_usage", order_by="hour", descending=True, limit=25) if d["hour"] > since]
        spent = lambda what: sum(int(d.get(what) or 0) for d in day)  # noqa: E731
        return spent("vision") < cfg.VISION_TOKENS_PER_DAY * share and spent("asks") < cfg.VISION_ASKS_PER_DAY * share
    except Exception:  # noqa: BLE001
        log.warning("ai_budget.unknown", exc_info=True)
        return True
