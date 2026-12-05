"""
Catch-up plan: when a student falls behind (several overdue lectures / homework), instead of a long
red list they get a calm, realistic plan to be back on track in N days.

Built entirely in code (no AI, so no invented work): the overdue items, oldest first, are spread
EVENLY over the N days the student chose (about the same amount every study day, so no day is
packed), within the hours they said they can study and keeping ~30% of each day free for the new
lectures that keep coming. If the work does not fit in N days the plan simply gets longer, and says so. Progress is read live from the lectures, so ticking anywhere (Home, the
subject page, the plan) counts here too.

  users/{uid}/catch_up/current
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from app.models.user import WeeklyAvailability
from app.services import firestore_service as db
from app.services import points
from app.services.docstore import now_utc, store
from app.services.planner.candidates import build_items
from app.services.planner.capacity import budgets_for

BEHIND_ITEMS = 3          # this many overdue things ...
BEHIND_MINUTES = 150      # ... or this much overdue work = "behind"
NEW_WORK_SHARE = 0.3      # part of each day kept free for new lectures
MIN_DAY_MINUTES = 30
STALE_AFTER = 7           # undated work counts as overdue once it is a week old
MAX_DAYS = 21


def _path(uid: str) -> str:
    return f"users/{uid}/catch_up/current"


def _world(uid: str):
    subjects = db.list_enrollments(uid)
    by_subject = {s["id"]: [] for s in subjects}
    for lec in db.list_all_lectures_for_user(uid, subjects):
        by_subject.setdefault(lec["enrollment_id"], []).append(lec)
    return subjects, by_subject


def overdue_items(uid: str, today: date) -> list:
    subjects, by_subject = _world(uid)
    items, _ = build_items(subjects, by_subject, today)
    out = [i for i in items if (i.due is not None and i.due < today)
           or (i.due is None and (today - i.available_from).days >= STALE_AFTER)]
    out.sort(key=lambda i: (i.due or i.available_from, i.subject_name, i.number, 0 if i.kind == "watch" else 1))
    return out


def status(uid: str, today: date) -> dict:
    items = overdue_items(uid, today)
    minutes = sum(i.minutes for i in items)
    oldest = min(((i.due or i.available_from) for i in items), default=None)
    return {
        "behind": len(items) >= BEHIND_ITEMS or minutes >= BEHIND_MINUTES,
        "overdue_items": len(items),
        "overdue_minutes": minutes,
        "oldest_days": (today - oldest).days if oldest else 0,
    }


def build(uid: str, today: date, days: int) -> dict:
    days = max(3, min(int(days), 14))
    profile = db.get_user(uid) or {}
    try:
        av = WeeklyAvailability(**(profile.get("availability") or {}))
    except Exception:  # noqa: BLE001 - a broken profile falls back to the defaults
        av = WeeklyAvailability()
    items = overdue_items(uid, today)
    horizon = [today + timedelta(days=k) for k in range(MAX_DAYS)]
    budgets = budgets_for(horizon, av)
    caps = {d: max(MIN_DAY_MINUTES, int(b * (1 - NEW_WORK_SHARE))) for d, b in budgets.items() if b > 0}

    # spread evenly: each study day in the chosen window aims at (work left / study days left), and
    # takes the next task only when that brings it closer to that target (never above its cap).
    # The last window day takes what is left; only if that still does not fit does the plan go longer.
    window = [d for d in horizon[:days] if d in caps]
    plan_days: list[dict] = []
    queue = list(items)
    for d in horizon:
        if not queue:
            break
        if d not in caps:
            continue
        cap = caps[d]
        if d in window:
            days_left = len(window) - window.index(d)
            target = math.ceil(sum(i.minutes for i in queue) / days_left)
        else:
            target = cap
        used, today_items = 0, []
        while queue:
            m = queue[0].minutes
            if today_items and (used + m > cap or abs(used + m - target) > abs(used - target)):
                break
            it = queue.pop(0)
            used += m
            today_items.append({
                "enrollment_id": it.enrollment_id, "lecture_id": it.lecture_id, "kind": it.kind,
                "subject_name": it.subject_name, "subject_slug": it.subject_slug,
                "lecture_title": it.lecture_title, "minutes": it.minutes,
            })
        plan_days.append({"date": d.isoformat(), "minutes": used, "items": today_items})
    doc = {
        "created_at": now_utc(), "start": today.isoformat(), "days_requested": days,
        "days": plan_days, "total_items": len(items), "completed": False,
        "fits": not plan_days or date.fromisoformat(plan_days[-1]["date"]) < today + timedelta(days=days),
        "unplaced": len(queue),
    }
    store.set(_path(uid), doc)
    return view(uid, today)


def _done(lectures: dict[str, dict], item: dict) -> bool:
    lec = lectures.get(item["lecture_id"])
    if lec is None:
        return True  # the lecture was deleted: nothing left to do
    return bool(lec.get("watch_done")) if item["kind"] == "watch" else bool(lec.get("homework_done"))


def view(uid: str, today: date) -> dict:
    st = status(uid, today)
    plan = store.get(_path(uid))
    if not plan:
        return {**st, "plan": None}
    _, by_subject = _world(uid)
    lectures = {l["id"]: l for ls in by_subject.values() for l in ls}
    total = done = 0
    for day in plan.get("days", []):
        for it in day.get("items", []):
            it["done"] = _done(lectures, it)
            total += 1
            done += 1 if it["done"] else 0
        day["done"] = all(i["done"] for i in day.get("items", []))
    finished = total > 0 and done == total
    earned = 0
    if finished and not plan.get("completed"):
        store.set(_path(uid), {"completed": True, "completed_at": now_utc()}, merge=True)
        if points.award(uid, f"catchup:{plan.get('start')}", points.POINTS["catch_up_done"], "catch_up_done", today):
            earned = points.POINTS["catch_up_done"]
        plan["completed"] = True
    today_iso = today.isoformat()
    plan.pop("id", None)
    plan["created_at"] = str(plan.get("created_at") or "")
    plan["completed_at"] = str(plan.get("completed_at") or "")
    return {**st, "plan": {**plan, "done_items": done, "total_items": total,
                           "today": today_iso, "points_earned": earned}}


def cancel(uid: str) -> None:
    store.delete(_path(uid))
