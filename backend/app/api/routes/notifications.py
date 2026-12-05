"""Ops-only manual trigger (for Cloud Scheduler / testing). Token registration lives in users.py."""
import hmac

from fastapi import APIRouter, Header, HTTPException, Request

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.jobs.scheduler import reminder_tick

router = APIRouter(prefix="/admin/jobs", tags=["admin"])
settings = get_settings()


@router.post("/run-reminders")
@limiter.limit("100/hour")
def trigger_reminders(request: Request, x_admin_key: str = Header(default="")):
    """Header `X-Admin-Key: <SECRET_KEY>`. (A header, not a query parameter: URLs end up in logs.)"""
    if not x_admin_key or not hmac.compare_digest(x_admin_key, settings.SECRET_KEY):
        raise HTTPException(status_code=403, detail="forbidden")
    return {"detail": "done", "sent": reminder_tick()}
