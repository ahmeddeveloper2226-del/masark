"""How many study minutes each day can hold."""
from __future__ import annotations

from datetime import date, timedelta

from app.models.user import WeeklyAvailability
from app.services.schedule_service import lecture_type, to_date
from app.models.subject import LectureType

EGYPT_WEEKEND = {4, 5}          # Friday, Saturday (0=Mon): uses the "weekend hours" budget
MAX_RESERVE_SHARE = 0.5         # never reserve more than half of a day for lectures not added yet
DEFAULT_WATCH_MIN = 45
DEFAULT_HOMEWORK_MIN = 30


def day_budget(day: date, av: WeeklyAvailability, blocked: set[date], overrides: dict[date, int]) -> int:
    if day.weekday() in av.off_days or day in blocked:
        return 0
    if day in overrides:
        return max(0, min(overrides[day], 16 * 60))
    hours = av.weekend_hours if day.weekday() in EGYPT_WEEKEND else av.weekday_hours
    return int(round(hours * 60))


def budgets_for(days: list[date], av: WeeklyAvailability, blocked: set[date] | None = None,
                overrides: dict[date, int] | None = None) -> dict[date, int]:
    return {d: day_budget(d, av, blocked or set(), overrides or {}) for d in days}


def avg_minutes(lectures: list[dict], field_name: str, default: int) -> int:
    vals = [int(l[field_name]) for l in lectures if l.get(field_name)]
    return round(sum(vals) / len(vals) / 5) * 5 if vals else default


def reserve_for_expected(
    subjects: list[dict], lectures_by_subject: dict[str, list[dict]],
    today: date, plan_from: date, week_end: date, budgets: dict[date, int],
) -> dict[date, int]:
    """Lectures that will be uploaded later this week do not exist yet, but they WILL bring work.
    Keep room for them on their upload day (capped) so the plan is not overbooked."""
    reserved: dict[date, int] = {}
    d = max(plan_from, today)
    while d <= week_end:
        total = 0
        for s in subjects:
            if d.weekday() not in (s.get("upload_days") or []):
                continue
            start = to_date(s.get("start_date"))
            if start and d < start:
                continue
            lecs = lectures_by_subject.get(s["id"], [])
            if any(lecture_type(l) is LectureType.ONLINE and to_date(l.get("lecture_date")) == d for l in lecs):
                continue  # already added
            if f"{d.isoformat()}:online" in (s.get("dismissed_slots") or []):
                continue
            total += avg_minutes(lecs, "duration_min", DEFAULT_WATCH_MIN) + avg_minutes(lecs, "homework_min", DEFAULT_HOMEWORK_MIN)
        if total:
            reserved[d] = min(total, int(budgets.get(d, 0) * MAX_RESERVE_SHARE))
        d += timedelta(days=1)
    return {k: v for k, v in reserved.items() if v > 0}
