"""
Points, ranks and the leaderboard.

Students earn points for real learning (finishing lectures, passing understanding tests, doing
spaced reviews, fixing weak spots) and for helping others in the community. Every award has a
unique key, so it is given at most once and can be taken back (un-ticking a lecture, deleting a
post): nothing can be farmed by toggling.

  users/{uid}/points_log/{key}     one award: points, kind, week
  leaderboard/{uid}                total points + public card (first name, grade, rank)
  leaderboard_weeks/{week}:{uid}   that student's points in one week (Saturday-first weeks)

Leaderboards are read per grade ("secondary:year_3") or for everyone, for this week or all time.
They are sorted in code, so Firestore needs no composite index.
"""
from __future__ import annotations

import time
from datetime import date

from app.core.config import get_settings
from app.services.docstore import now_utc, store
from app.services.progress_service import _week_bounds
from app.services.schedule_service import today_in_tz

# what each thing is worth
POINTS = {
    "lecture_done": 10,      # a lecture fully done (watched + homework)
    "quiz_correct": 4,       # per correct answer in "Test your understanding" (partial = half)
    "review_done": 6,        # a spaced review finished
    "review_strong": 4,      # ...with a strong score (>= 80%)
    "weak_spot_fixed": 5,    # a weak spot answered right twice
    "training_done": 6,      # a training session on a weak topic (once per topic per day)
    "recheck_passed": 10,    # passed the test on it days later
    "catch_up_done": 50,     # a whole catch-up plan finished
    "post_created": 15,      # a summary / explanation shared with the community
    "post_helpful": 2,       # someone found your post helpful
    "post_vote": 3,          # someone voted for your post as the best of the week
    "weekly_winner": 60,     # best post of the week in a subject
}

# ranks by all-time points (key, minimum points)
TIERS = [
    ("seed", 0), ("explorer", 100), ("achiever", 300), ("star", 700),
    ("expert", 1500), ("master", 3000), ("legend", 6000),
]


def tier_for(total: float) -> dict:
    """-> {key, index, min, next_min (None at the top), progress 0..1 towards the next rank}"""
    idx = 0
    for i, (_, minimum) in enumerate(TIERS):
        if total >= minimum:
            idx = i
    key, minimum = TIERS[idx]
    nxt = TIERS[idx + 1][1] if idx + 1 < len(TIERS) else None
    progress = 1.0 if nxt is None else max(0.0, min(1.0, (total - minimum) / (nxt - minimum)))
    return {"key": key, "index": idx, "min": minimum, "next_min": nxt, "progress": round(progress, 3)}


def current_week(today: date | None = None) -> str:
    today = today or today_in_tz(get_settings().APP_TIMEZONE)
    return _week_bounds(today)[0].isoformat()


def grade_key(profile: dict) -> str:
    return f"{profile.get('academic_level') or 'secondary'}:{profile.get('academic_year') or 'year_1'}"


def public_name(profile: dict) -> str:
    """First name + initial of the second ("Ahmed E."), never the full name or e-mail."""
    parts = [p for p in str(profile.get("full_name") or "").split() if p]
    if not parts:
        return "Student"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[1][0]}."


def _card(uid: str) -> dict:
    from app.services import firestore_service as db
    profile = db.get_user(uid) or {}
    return {
        "uid": uid,
        "name": public_name(profile),
        "photo_url": profile.get("photo_url"),
        "grade": grade_key(profile),
        "hidden": bool(profile.get("leaderboard_hidden")),
    }


def award(uid: str, key: str, points: float, kind: str, today: date | None = None) -> bool:
    """Give `points` once for `key`. Returns False if this award was already given."""
    if points <= 0:
        return False
    week = current_week(today)
    if not store.create(f"users/{uid}/points_log/{key}",
                        {"points": points, "kind": kind, "week": week, "at": now_utc()}):
        return False
    card = _card(uid)
    store.increment(f"leaderboard/{uid}", {"total": points}, extra={**card, "updated_at": now_utc()})
    store.increment(f"leaderboard_weeks/{week}:{uid}", {"points": points}, extra={**card, "week": week})
    _cache.clear()
    return True


def revoke(uid: str, key: str) -> bool:
    """Take back an award (the lecture was un-ticked, the post deleted...)."""
    log = store.get(f"users/{uid}/points_log/{key}")
    if not log:
        return False
    store.delete(f"users/{uid}/points_log/{key}")
    p = float(log.get("points") or 0)
    store.increment(f"leaderboard/{uid}", {"total": -p})
    store.increment(f"leaderboard_weeks/{log.get('week')}:{uid}", {"points": -p})
    _cache.clear()
    return True


def refresh_card(uid: str) -> None:
    """Profile changed (name, grade, hide from leaderboard): update the public cards."""
    if store.get(f"leaderboard/{uid}") is None:
        return
    card = _card(uid)
    store.set(f"leaderboard/{uid}", card, merge=True)
    week = current_week()
    if store.get(f"leaderboard_weeks/{week}:{uid}") is not None:
        store.set(f"leaderboard_weeks/{week}:{uid}", card, merge=True)
    _cache.clear()


# ----------------------------------------------------------------------------- reading
_cache: dict[tuple, tuple[float, list[dict]]] = {}
_CACHE_SECONDS = 30


def _rows(period: str, week: str) -> list[dict]:
    ck = (period, week)
    hit = _cache.get(ck)
    if hit and time.monotonic() - hit[0] < _CACHE_SECONDS:
        return hit[1]
    if period == "week":
        rows = [{**r, "score": float(r.get("points") or 0)} for r in store.list("leaderboard_weeks", where=("week", week))]
    else:
        rows = [{**r, "score": float(r.get("total") or 0)} for r in store.list("leaderboard")]
    _cache[ck] = (time.monotonic(), rows)
    return rows


def leaderboard(uid: str, scope: str = "grade", period: str = "week", limit: int = 50) -> dict:
    from app.services import firestore_service as db
    profile = db.get_user(uid) or {}
    grade = grade_key(profile)
    week = current_week()
    rows = [r for r in _rows(period, week) if r.get("score", 0) > 0]
    if scope == "grade":
        rows = [r for r in rows if r.get("grade") == grade]
    rows.sort(key=lambda r: (-r["score"], str(r.get("name") or "")))
    totals = {r["uid"]: float(r.get("total") or 0) for r in _rows("all", week)} if period == "week" else None

    def entry(rank: int, r: dict) -> dict:
        total = totals.get(r["uid"], r["score"]) if totals is not None else r["score"]
        return {
            "rank": rank, "uid": r["uid"], "name": r.get("name") or "Student", "photo_url": r.get("photo_url"),
            "score": round(r["score"], 1), "tier": tier_for(total)["key"], "is_me": r["uid"] == uid,
        }

    visible, me = [], None
    rank = 0
    for r in rows:
        rank += 1
        e = entry(rank, r)
        if r["uid"] == uid:
            me = e
        if r.get("hidden") and r["uid"] != uid:
            continue  # hidden students keep their place but are not shown
        if len(visible) < limit:
            visible.append(e)
    return {"scope": scope, "period": period, "week": week, "grade": grade, "entries": visible, "me": me,
            "count": len(rows)}


def summary(uid: str) -> dict:
    """The student's own points card: total, this week, rank in grade this week, tier progress."""
    week = current_week()
    total = float((store.get(f"leaderboard/{uid}") or {}).get("total") or 0)
    weekly = float((store.get(f"leaderboard_weeks/{week}:{uid}") or {}).get("points") or 0)
    board = leaderboard(uid, "grade", "week", limit=0)
    recent = store.list(f"users/{uid}/points_log", order_by="at", descending=True, limit=8)
    return {
        "total": round(total, 1), "week_points": round(weekly, 1), "week": week,
        "tier": tier_for(total), "rank_in_grade": (board["me"] or {}).get("rank"), "grade_count": board["count"],
        "recent": [{"kind": r.get("kind"), "points": r.get("points"), "at": r.get("at")} for r in recent],
        "hidden": bool((store.get(f"leaderboard/{uid}") or {}).get("hidden")),
    }


def erase(uid: str) -> None:
    """Account deletion: the public leaderboard cards go too (the log is under users/{uid})."""
    store.delete(f"leaderboard/{uid}")
    for r in store.list("leaderboard_weeks", where=("uid", uid)):
        store.delete(f"leaderboard_weeks/{r['id']}")
    _cache.clear()
