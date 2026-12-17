"""
Points, ranks and the leaderboard.

Every award belongs to one group, and each group has its own ranking:
  learning    finishing lectures, tests, reviews, training, studying on many days of the week
  progress    getting BETTER: a weakness fixed, a paper above one's own average, a re-check passed days later.
              It compares students with themselves, so a weak student who improves can lead it
  community   helping others: being found helpful, the best answer, a teacher's recommendation

Every award has a unique key, so it is given at most once and can be taken back (un-ticking a lecture, deleting a
post). What a student can produce in any amount (ticking lectures, posting) counts only a few times a day (DAILY),
so volume alone never wins.

  users/{uid}/points_log/{key}       one award: points, kind, group, subject, day, week, month
  users/{uid}/points_days/{day}      {kind: how many counted that day}
  leaderboard/{uid}                  all time: total, by.{group}, subjects.{slug}, counts.{kind} + the public card
  leaderboard_weeks/{week}:{uid}     the same for one week (Saturday first) + days.{day}, for the study streak
  leaderboard_months/{month}:{uid}   the same for one month

Rankings are read per grade, class or for everyone, and sorted in code, so Firestore needs no composite index.
Badges are levels of `counts`, so they can never disagree with the log.
"""
from __future__ import annotations

import time
from datetime import date, timedelta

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
    "study_week": 20,        # studied on 5 different days of one week
    "topic_fixed": 25,       # a weak topic became a solid one (academic.py decides, from tests)
    "paper_improved": 20,    # a paper a teacher marked, 10% or more above one's own average before it
    "paper_leap": 35,        # ...20% or more
    "post_created": 5,       # a post shared with the community: the rest comes when it helps somebody
    "post_proven": 15,       # ...and 3 students found it helpful
    "post_helpful": 2,       # someone found your post helpful
    "post_vote": 3,          # someone voted for your post as the best of the week
    "best_answer": 10,       # the one who asked chose your answer
    "teacher_pick": 30,      # a teacher recommended your post
    "weekly_winner": 60,     # best post of the week in a subject
}
PROGRESS = {"weak_spot_fixed", "recheck_passed", "topic_fixed", "paper_improved"}
COMMUNITY = {"post_created", "post_proven", "post_helpful", "post_vote", "best_answer", "teacher_pick", "weekly_winner"}
GROUPS = ("learning", "progress", "community")
DAILY = {"lecture_done": 6, "post_created": 2, "training_done": 4, "weak_spot_fixed": 8, "post_helpful": 20, "best_answer": 5}
STUDY_DAYS = 5
PROVEN_BY = 3

# badge -> the kinds it counts, and how many for bronze / silver / gold
BADGES = {
    "fixer": (("topic_fixed",), (1, 5, 15)),
    "climber": (("paper_improved",), (1, 3, 10)),
    "steady": (("study_week",), (1, 4, 12)),
    "proof": (("recheck_passed",), (3, 10, 30)),
    "helper": (("post_helpful",), (5, 25, 100)),
    "answerer": (("best_answer",), (1, 5, 20)),
    "recommended": (("teacher_pick",), (1, 5, 15)),
    "champion": (("weekly_winner",), (1, 3, 10)),
}


def group_of(kind: str) -> str:
    return "progress" if kind in PROGRESS else "community" if kind in COMMUNITY else "learning"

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


def current_month() -> str:
    return f"{today_in_tz(get_settings().APP_TIMEZONE):%Y-%m}"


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


def _add(uid: str, log_: dict, sign: int, card: dict | None = None) -> None:
    """One award on (or, with -1, off) the all-time, week and month documents."""
    from app.services import subject_catalog
    pts, kind, slug = sign * float(log_.get("points") or 0), log_.get("kind") or "", log_.get("subject") or ""
    fields = {f"by.{group_of(kind)}": pts, **({f"subjects.{slug}": pts} if subject_catalog.get(slug) else {})}
    now = {"updated_at": now_utc()}
    store.increment(f"leaderboard/{uid}", {"total": pts, f"counts.{kind}": sign, **fields}, extra={**(card or {}), **now})
    days = {f"days.{log_['day']}": sign} if log_.get("day") and group_of(kind) != "community" and kind != "study_week" else {}
    store.increment(f"leaderboard_weeks/{log_.get('week')}:{uid}", {"points": pts, **fields, **days},
                    extra={**(card or {}), "uid": uid, "week": log_.get("week")})
    if log_.get("month"):
        store.increment(f"leaderboard_months/{log_['month']}:{uid}", {"points": pts, **fields},
                        extra={**(card or {}), "uid": uid, "month": log_["month"]})


def award(uid: str, key: str, points: float, kind: str, today: date | None = None, subject: str | None = None) -> bool:
    """Give `points` once for `key`. False if this award was given already, or enough of its kind counted today."""
    if points <= 0:
        return False
    day = today or today_in_tz(get_settings().APP_TIMEZONE)
    counted = f"users/{uid}/points_days/{day.isoformat()}"
    if kind in DAILY and int((store.get(counted) or {}).get(kind) or 0) >= DAILY[kind]:
        return False
    log_ = {"points": points, "kind": kind, "group": group_of(kind), "subject": subject, "day": day.isoformat(),
            "week": current_week(day), "month": f"{day:%Y-%m}", "at": now_utc()}
    if not store.create(f"users/{uid}/points_log/{key}", log_):
        return False
    if kind in DAILY:
        store.increment(counted, {kind: 1})
    _add(uid, log_, 1, _card(uid))
    _cache.clear()
    if kind != "study_week" and group_of(kind) != "community" and _studied(uid, log_["week"]) >= STUDY_DAYS:
        award(uid, f"study:{log_['week']}", POINTS["study_week"], "study_week", day)
    _new_badge(uid, kind)
    return True


def revoke(uid: str, key: str) -> bool:
    """Take back an award (the lecture was un-ticked, the post deleted...)."""
    log_ = store.get(f"users/{uid}/points_log/{key}")
    if not log_:
        return False
    store.delete(f"users/{uid}/points_log/{key}")
    if log_.get("kind") in DAILY and log_.get("day"):
        store.increment(f"users/{uid}/points_days/{log_['day']}", {log_["kind"]: -1})
    _add(uid, log_, -1)
    _cache.clear()
    if log_.get("kind") != "study_week" and log_.get("day") and _studied(uid, log_["week"]) < STUDY_DAYS:
        revoke(uid, f"study:{log_['week']}")
    return True


def _studied(uid: str, week: str) -> int:
    """On how many different days of this week something was learned."""
    return sum(1 for n in ((store.get(f"leaderboard_weeks/{week}:{uid}") or {}).get("days") or {}).values() if n > 0)


def rebuild(uid: str) -> None:
    """Every sum again from the log (after the rules of what is summed changed). The log itself is never touched."""
    logs = [l for l in store.list(f"users/{uid}/points_log") if l.get("week")]
    for coll in ("leaderboard_weeks", "leaderboard_months"):
        for r in store.list(coll, where=("uid", uid)):
            store.delete(f"{coll}/{r['id']}")
    old = store.get(f"leaderboard/{uid}") or {}
    store.set(f"leaderboard/{uid}", {k: v for k, v in old.items() if k not in ("id", "total", "by", "subjects", "counts")})
    card = _card(uid)
    for l in logs:
        when = l.get("at")
        day = l.get("day") or (when.date().isoformat() if when else None)
        _add(uid, {**l, "day": day, "month": l.get("month") or (day or "")[:7] or None}, 1, card)
    _cache.clear()


# ----------------------------------------------------------------------------- getting better (called by academic.py)
RECENT = timedelta(days=7)   # points are for what happens now: old results that come in later earn nothing


def topic_changed(uid: str, topic_id: str, subject: str, before: list[dict], after: list[dict]) -> None:
    """The history of a topic's status changed. A weakness that became solid is an award, taken back when the
    evidence that proved it is gone (a paper was deleted or marked again)."""
    solved = lambda h: {x["at"][:10] for x in h if x["status"] == "resolved"}  # noqa: E731
    was, now = solved(before), solved(after)
    for d in was - now:
        revoke(uid, f"fixed:{topic_id}:{d}")
    for d in now - was:
        if date.fromisoformat(d) >= now_utc().date() - RECENT:
            award(uid, f"fixed:{topic_id}:{d}", POINTS["topic_fixed"], "topic_fixed", subject=subject)


def paper_marked(uid: str, aid: str, subject: str, score: float | None, earlier: list[float]) -> None:
    """A paper a TEACHER marked, against the student's own papers before it (a student's own upload never counts:
    the marks in it can be typed)."""
    key, usual = f"improved:{aid}", sum(earlier) / len(earlier) if len(earlier) >= 2 else None
    gain = round(score - usual, 3) if score is not None and usual is not None else 0
    worth = POINTS["paper_leap"] if gain >= 0.2 else POINTS["paper_improved"] if gain >= 0.1 else 0
    old = store.get(f"users/{uid}/points_log/{key}")
    if old and old.get("points") != worth:
        revoke(uid, key)
    award(uid, key, worth, "paper_improved", subject=subject)


# ----------------------------------------------------------------------------- badges
def badges(counts: dict | None) -> list[dict]:
    out = []
    for key, (kinds, steps) in BADGES.items():
        n = int(sum((counts or {}).get(k) or 0 for k in kinds))
        level = sum(n >= x for x in steps)
        out.append({"key": key, "level": level, "count": n, "next": steps[level] if level < len(steps) else None})
    return out


def _new_badge(uid: str, kind: str) -> None:
    key = next((b for b, (kinds, _) in BADGES.items() if kind in kinds), None)
    if not key:
        return
    n = int(((store.get(f"leaderboard/{uid}") or {}).get("counts") or {}).get(kind) or 0)
    if n not in BADGES[key][1] or not store.create(f"users/{uid}/badges/{key}:{n}", {"at": now_utc()}):
        return  # (a badge lost and won again is not announced twice)
    from app.services import notification_service
    ar, en = _BADGE_NAMES[key]
    notification_service.tell(uid, ("شارة جديدة", ar), ("A new badge", en), "badge", route="/badges")


_BADGE_NAMES = {
    "fixer": ("صلّحت نقط ضعفك", "You fixed your weak points"), "climber": ("درجاتك بتطلع", "Your marks are climbing"),
    "steady": ("بتذاكر بانتظام", "You study steadily"), "proof": ("ثبتّ اللي اتعلمته", "You proved what you learned"),
    "helper": ("زمايلك استفادوا منك", "You helped your classmates"), "answerer": ("إجاباتك بتحل المشكلة", "Your answers solve it"),
    "recommended": ("مدرس رشّح شغلك", "A teacher recommended your work"), "champion": ("أفضل منشور في الأسبوع", "Best post of the week"),
}


def refresh_card(uid: str) -> None:
    """Profile changed (name, grade, hide from leaderboard): update the public cards."""
    if store.get(f"leaderboard/{uid}") is None:
        return
    card = _card(uid)
    store.set(f"leaderboard/{uid}", card, merge=True)
    for path in (f"leaderboard_weeks/{current_week()}:{uid}", f"leaderboard_months/{current_month()}:{uid}"):
        if store.get(path) is not None:
            store.set(path, card, merge=True)
    _cache.clear()


# ----------------------------------------------------------------------------- reading
_cache: dict[tuple, tuple[float, list[dict]]] = {}
_CACHE_SECONDS = 30


def _rows(period: str) -> list[dict]:
    now = {"week": current_week(), "month": current_month(), "all": ""}[period]
    ck = (period, now)
    hit = _cache.get(ck)
    if hit and time.monotonic() - hit[0] < _CACHE_SECONDS:
        return hit[1]
    if period == "all":
        rows = [{**r, "points": r.get("total") or 0} for r in store.list("leaderboard") if r.get("uid")]
    else:
        rows = store.list(f"leaderboard_{period}s", where=(period, now))
    _cache[ck] = (time.monotonic(), rows)
    return rows


def leaderboard(uid: str, scope: str = "grade", period: str = "week", limit: int = 50, *, by: str = "all",
                subject: str | None = None, only: set[str] | None = None) -> dict:
    """`by`: all | learning | progress | community. `subject`: the points earned in it. `only`: the students of a class."""
    from app.services import firestore_service as db
    grade = grade_key(db.get_user(uid) or {})

    def score(r: dict) -> float:
        if subject:
            return float((r.get("subjects") or {}).get(subject) or 0)
        return float((r.get("points") if by == "all" else (r.get("by") or {}).get(by)) or 0)
    rows = [{**r, "score": score(r)} for r in _rows(period) if (only is None or r.get("uid") in only)]
    rows = [r for r in rows if r["score"] > 0 and (scope != "grade" or r.get("grade") == grade)]
    rows.sort(key=lambda r: (-r["score"], str(r.get("name") or "")))
    totals = {r["uid"]: float(r.get("total") or 0) for r in _rows("all")}

    def entry(rank: int, r: dict) -> dict:
        return {
            "rank": rank, "uid": r["uid"], "name": r.get("name") or "Student", "photo_url": r.get("photo_url"),
            "score": round(r["score"], 1), "tier": tier_for(totals.get(r["uid"], 0))["key"], "is_me": r["uid"] == uid,
        }

    visible, me = [], None
    for rank, r in enumerate(rows, 1):
        e = entry(rank, r)
        if r["uid"] == uid:
            me = e
        if r.get("hidden") and r["uid"] != uid:
            continue  # hidden students keep their place but are not shown
        if len(visible) < limit:
            visible.append(e)
    return {"scope": scope, "period": period, "by": by, "subject": subject, "week": current_week(), "grade": grade, "entries": visible, "me": me,
            "count": len(rows)}


def summary(uid: str) -> dict:
    """The student's own points card: total, this week, rank in grade this week, tier progress."""
    week = current_week()
    mine, now = store.get(f"leaderboard/{uid}") or {}, store.get(f"leaderboard_weeks/{week}:{uid}") or {}
    total, weekly = float(mine.get("total") or 0), float(now.get("points") or 0)
    board = leaderboard(uid, "grade", "week", limit=0)
    recent = store.list(f"users/{uid}/points_log", order_by="at", descending=True, limit=8)
    return {
        "total": round(total, 1), "week_points": round(weekly, 1), "week": week,
        "tier": tier_for(total), "rank_in_grade": (board["me"] or {}).get("rank"), "grade_count": board["count"],
        "recent": [{"kind": r.get("kind"), "points": r.get("points"), "at": r.get("at")} for r in recent],
        "hidden": bool(mine.get("hidden")),
        "by": {g: round(float((mine.get("by") or {}).get(g) or 0), 1) for g in GROUPS},
        "study_days": _studied(uid, week), "study_goal": STUDY_DAYS,
        "badges": badges(mine.get("counts")),
    }


def erase(uid: str) -> None:
    """Account deletion: the public leaderboard cards go too (the log is under users/{uid})."""
    store.delete(f"leaderboard/{uid}")
    for coll in ("leaderboard_weeks", "leaderboard_months"):
        for r in store.list(coll, where=("uid", uid)):
            store.delete(f"{coll}/{r['id']}")
    _cache.clear()
