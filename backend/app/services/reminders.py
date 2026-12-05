"""
When is each student's next reminder?

Every student has two optional "next time" fields on their profile, in UTC:

    next_daily_at          the daily "what's left" reminder   (reminder_time, default 18:00)
    next_plan_morning_at   optional morning "today's plan"    (plan_morning_time, default off)

The scheduler asks Firestore for "users whose next_*_at is due" instead of reading every user
every 15 minutes, so the cost grows with reminders actually sent, not with the number of users.
The fields are recomputed whenever reminder settings change and advanced after each send.
DST is handled by zoneinfo (6 PM stays 6 PM local when the clocks change).
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

STALE_AFTER = timedelta(hours=2)   # a reminder missed by more than this (server was down) is skipped, not sent late
DEFAULT_TZ = "Africa/Cairo"


def _tz(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or DEFAULT_TZ)
    except Exception:  # noqa: BLE001
        return ZoneInfo(DEFAULT_TZ)


def parse_hhmm(value: str | None, default: str) -> time:
    try:
        h, m = (int(x) for x in (value or default).split(":"))
        return time(h, m)
    except (ValueError, AttributeError):
        h, m = (int(x) for x in default.split(":"))
        return time(h, m)


def next_occurrence(tz_name: str | None, hhmm: str | None, after_utc: datetime, default: str = "18:00") -> datetime:
    """The first UTC instant strictly after `after_utc` at which the local clock reads hh:mm."""
    tz = _tz(tz_name)
    at = parse_hhmm(hhmm, default)
    local_after = after_utc.astimezone(tz)
    day = local_after.date()
    for offset in range(0, 3):
        candidate = datetime.combine(day + timedelta(days=offset), at, tzinfo=tz).astimezone(timezone.utc)
        if candidate > after_utc:
            return candidate
    raise RuntimeError("unreachable")  # pragma: no cover


def schedule_fields(profile: dict, after_utc: datetime | None = None) -> dict:
    """The next_* fields for a profile (None = never: notifications off / feature off)."""
    after = after_utc or datetime.now(timezone.utc)
    if not profile.get("notifications_enabled", True):
        return {"next_daily_at": None, "next_plan_morning_at": None}
    tz = profile.get("timezone")
    morning = profile.get("plan_morning_time")
    return {
        "next_daily_at": next_occurrence(tz, profile.get("reminder_time"), after, "18:00"),
        "next_plan_morning_at": next_occurrence(tz, morning, after, "08:00") if morning else None,
    }


def is_stale(due_at: datetime, now_utc: datetime) -> bool:
    return now_utc - due_at > STALE_AFTER


def local_date_iso(profile: dict, now_utc: datetime) -> str:
    return now_utc.astimezone(_tz(profile.get("timezone"))).date().isoformat()
