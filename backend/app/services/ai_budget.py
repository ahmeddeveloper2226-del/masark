"""Who gets the AI plan's daily tokens when there are not enough: photos of papers first, explanations after them.

Only one model can read photos, and the same model talks the best Egyptian Arabic. An explanation has a stand-in
(the solver model), a photo has none. So explanations use the shared model only while there is plenty left and no
paper is waiting; what the stand-in writes is a draft that is written again once there is room (papers._draft).

  ai_usage/{YYYYMMDDHH}   {hour, vision}: tokens used in that hour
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
        store.increment(f"ai_usage/{hour}", {"vision": tokens}, extra={"hour": hour})
    except Exception:  # noqa: BLE001
        log.warning("ai_budget.not_counted", exc_info=True)


def room_to_talk() -> bool:
    """May an explanation use the model that also reads the photos?"""
    cfg = get_settings()
    if cfg.VISION_TOKENS_PER_DAY <= 0:
        return True  # a paid plan: no daily limit to share
    try:
        if store.list("paper_queue", limit=1):
            return False
        since = (now_utc() - timedelta(hours=24)).strftime("%Y%m%d%H")
        spent = sum(int(d.get("vision") or 0) for d in store.list("ai_usage", order_by="hour", descending=True, limit=25) if d["hour"] > since)
        return spent < cfg.VISION_TOKENS_PER_DAY * cfg.EXPLANATIONS_SHARE
    except Exception:  # noqa: BLE001
        log.warning("ai_budget.unknown", exc_info=True)
        return True
