"""What is left of TODAY'S slice of the weekly AI plan (for reminders and the home screen)."""
from __future__ import annotations

from datetime import date


def plan_today_view(plan: dict | None, today: date) -> dict | None:
    """None when there is no plan or it has no tasks for today.
    Otherwise: how many of today's tasks are left, their minutes, the first few (in plan order),
    how many are done, and how many unfinished tasks are left over from earlier days this week."""
    if not plan:
        return None
    iso = today.isoformat()
    tasks = plan.get("tasks") or []
    todays = [t for t in tasks if str(t.get("day"))[:10] == iso]
    if not todays:
        return None
    left = [t for t in todays if not t.get("is_done")]
    missed = [t for t in tasks if str(t.get("day"))[:10] < iso and not t.get("is_done")]
    return {
        "total": len(todays),
        "done": len(todays) - len(left),
        "left": left,
        "left_count": len(left),
        "left_minutes": sum(int(t.get("estimated_minutes") or 0) for t in left),
        "missed_count": len(missed),
    }
