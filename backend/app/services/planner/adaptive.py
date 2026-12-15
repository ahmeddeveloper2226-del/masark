"""Makes the weekly plan follow the academic record: short training sessions on weak topics and
re-checks that are due, placed on real study days. Pure code.

A training session never pushes lecture work past its deadline: if it would, fewer are planned. One a
week is always kept, because a weakness that is never worked on keeps costing marks."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Callable

from app.services.planner.types import EngineResult

MAX_SESSIONS = 3
MINUTES = {"training": 20, "recheck": 10}
MIN_DAY = 60                      # a shorter study day keeps all its time for lectures
_ORDER = {"recurring": 0, "weak": 1, "improving": 2}


def wanted(agenda: dict, exams: dict[str, date | None], today: date, week_end: date) -> list[dict]:
    """The week's sessions, most important first. agenda = training.agenda(...)"""
    out = []
    for r in agenda.get("rechecks", []):
        due = date.fromisoformat(r["due"])
        if due <= week_end:
            out.append({**r, "kind": "recheck", "from": max(due, today)})

    def soon(t: dict) -> int:
        exam = exams.get(t["subject_slug"])
        return 0 if exam and 0 <= (exam - today).days <= 14 else 1

    weak = sorted(agenda.get("weak", []), key=lambda t: (soon(t), _ORDER.get(t["status"], 9), t.get("estimate") or 0))
    out += [{**t, "kind": "training", "from": today} for t in weak]
    return out[:MAX_SESSIONS]


def place(sessions: list[dict], days: list[date], budgets: dict[date, int], locked: dict[date, int]) -> list[dict]:
    """One session a day at most, spread over the study days. -> [{..., day, minutes}]"""
    free = [d for d in days if budgets.get(d, 0) - locked.get(d, 0) >= MIN_DAY]
    step = max(1, len(free) // max(1, len(sessions)))
    used: set[date] = set()
    out = []
    for i, s in enumerate(sessions):
        options = [d for d in free if d >= s["from"] and d not in used]
        if not options:
            continue
        target = free[min(i * step, len(free) - 1)]
        day = options[0] if s["kind"] == "recheck" else min(options, key=lambda d: abs((d - target).days))
        used.add(day)
        out.append({**s, "day": day, "minutes": MINUTES[s["kind"]]})
    return out


def _harm(r: EngineResult) -> tuple[int, int]:
    return sum(p.late for p in r.placements), sum(1 for i in r.unscheduled if i.due)


def fit(sessions: list[dict], days: list[date], budgets: dict[date, int], locked: dict[date, int],
        schedule: Callable[[dict[date, int]], EngineResult]) -> tuple[list[dict], EngineResult]:
    """Try all sessions, then fewer, until no deadline is hurt. `schedule(extra)` runs the engine with those
    minutes of each day taken."""
    base = schedule({})
    for n in range(len(sessions), 0, -1):
        placed = place(sessions[:n], days, budgets, locked)
        if not placed:
            continue
        result = schedule({p["day"]: p["minutes"] for p in placed})
        if n == 1 or all(a <= b for a, b in zip(_harm(result), _harm(base))):
            return placed, result
    return [], base


def new_weaknesses(agenda: dict, plan: dict, today: date) -> int:
    """How many weak topics / due re-checks appeared since this plan was made ("update your plan?")."""
    end = date.fromisoformat(str(plan["week_end"])[:10])
    have = {t.get("topic_id") for t in plan.get("tasks", []) if t.get("topic_id")}
    known = set(plan.get("known_topics") or [])
    now = {t["topic_id"] for t in agenda.get("weak", []) if t["status"] in ("recurring", "weak")} | \
          {r["topic_id"] for r in agenda.get("rechecks", []) if date.fromisoformat(r["due"]) <= min(end, today + timedelta(days=1))}
    return len(now - have - known)
