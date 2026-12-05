"""
The students' community: one per grade (e.g. 3rd secondary). Students share their own summaries
and explanations of a lesson, as text, photos of their paper or PDFs, and help each other.

  community/{grade}/posts/{pid}                    a summary / explanation
  community/{grade}/posts/{pid}/helpful/{uid}      "this helped me" (one per student)
  community/{grade}/posts/{pid}/comments/{cid}
  community/{grade}/votes/{week}:{subject}:{uid}   my vote for the best post of the week in a subject
  community/{grade}/winners/{week}:{subject}       the week's winner, frozen once the week is over

Weekly vote: each student has ONE vote per subject per week (they can move it; not for their own
post). When the week ends the post with most votes wins, its author gets points and a badge, and it
goes to the subject's hall of fame. Reports: 3 different students reporting a post hides it.
Points: sharing, being found helpful and being voted for all count on the leaderboard.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.core.exceptions import MasarkError, NotFoundError
from app.services import file_store, moderation, points, subject_catalog
from app.services.docstore import new_id, now_utc, store

KINDS = ("summary", "explanation")
MAX_ATTACHMENTS = 8
HIDE_AFTER_REPORTS = 3
PAGE = 20
FEED_WINDOW = 400  # newest posts scanned per page request (filters are applied in code)
DAILY_POSTS = 12


def _posts(grade: str) -> str:
    return f"community/{grade}/posts"


def subject_label(slug: str, lang: str, fallback: str | None = None) -> str:
    c = subject_catalog.get(slug)
    if c:
        return c["ar" if lang == "ar" else "en"]
    return fallback or slug


def _week_of(d: date) -> str:
    return points.current_week(d)


# ----------------------------------------------------------------------------- output
def _out(post: dict, uid: str, lang: str, week: str, my_votes: set[str], my_helpful: set[str]) -> dict:
    pid = post["id"]
    return {
        "id": pid,
        "subject_slug": post.get("subject_slug"),
        "subject_name": subject_label(post.get("subject_slug", ""), lang, post.get("subject_name")),
        "lesson": post.get("lesson", ""),
        "kind": post.get("kind", "summary"),
        "text": post.get("text", ""),
        "attachments": [file_store.public(a["id"], {"kind": a.get("type"), "name": a.get("name"), "size": a.get("size")})
                        for a in post.get("attachments", [])],
        "author": {"uid": post.get("author_uid"), "name": post.get("author_name"),
                   "tier": points.tier_for(_author_total(post.get("author_uid")))["key"],
                   "is_me": post.get("author_uid") == uid},
        "created_at": post.get("created_at"),
        "helpful_count": int(post.get("helpful_count") or 0),
        "comment_count": int(post.get("comment_count") or 0),
        "votes_this_week": int((post.get("votes") or {}).get(week) or 0),
        "i_found_helpful": pid in my_helpful,
        "i_voted": pid in my_votes,
        "is_mine": post.get("author_uid") == uid,
        "hidden": bool(post.get("hidden")),
        "badges": post.get("badges") or [],
    }


_totals_cache: dict[str, float] = {}


def _author_total(uid: str | None) -> float:
    if not uid:
        return 0
    if uid not in _totals_cache:
        _totals_cache[uid] = float((store.get(f"leaderboard/{uid}") or {}).get("total") or 0)
    return _totals_cache[uid]


def _my_votes(grade: str, uid: str, week: str) -> dict[str, str]:
    """subject -> post id I voted for this week"""
    out = {}
    for v in store.list(f"community/{grade}/votes", where=("voter", uid)):
        if v.get("week") == week:
            out[v.get("subject_slug")] = v.get("post_id")
    return out


# ----------------------------------------------------------------------------- feed
def feed(uid: str, grade: str, lang: str, today: date, subject: str | None = None, kind: str | None = None,
         q: str | None = None, sort: str = "new", mine: bool = False, offset: int = 0) -> dict:
    _totals_cache.clear()
    week = _week_of(today)
    rows = store.list(_posts(grade), order_by="created_at", descending=True, limit=FEED_WINDOW)
    if subject:
        rows = [r for r in rows if r.get("subject_slug") == subject]
    if kind in KINDS:
        rows = [r for r in rows if r.get("kind") == kind]
    if mine:
        rows = [r for r in rows if r.get("author_uid") == uid]
    rows = [r for r in rows if not r.get("hidden") or r.get("author_uid") == uid]
    blocked = moderation.blocked_by(uid)
    rows = [r for r in rows if r.get("author_uid") not in blocked]
    if q and q.strip():
        words = [w for w in q.lower().split() if w]
        rows = [r for r in rows if all(w in f"{r.get('lesson', '')} {r.get('text', '')}".lower() for w in words)]
    if sort == "top":
        rows.sort(key=lambda r: (-(int(r.get("helpful_count") or 0) + 2 * int((r.get("votes") or {}).get(week) or 0)),
                                 str(r.get("created_at"))))
    page = rows[offset: offset + PAGE]
    voted = set(_my_votes(grade, uid, week).values())
    helpful = {r["id"] for r in page if store.get(f"{_posts(grade)}/{r['id']}/helpful/{uid}")}
    return {"posts": [_out(r, uid, lang, week, voted, helpful) for r in page],
            "next_offset": offset + PAGE if offset + PAGE < len(rows) else None, "week": week}


def get_post(uid: str, grade: str, lang: str, today: date, pid: str) -> dict:
    _totals_cache.clear()
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post or (post.get("hidden") and post.get("author_uid") != uid)             or post.get("author_uid") in moderation.blocked_by(uid):
        raise NotFoundError("Post not found")
    week = _week_of(today)
    voted = set(_my_votes(grade, uid, week).values())
    helpful = {pid} if store.get(f"{_posts(grade)}/{pid}/helpful/{uid}") else set()
    return _out(post, uid, lang, week, voted, helpful)


# ----------------------------------------------------------------------------- writing
def create_post(uid: str, profile: dict, grade: str, lang: str, today: date, *, subject_slug: str, lesson: str,
                kind: str, text: str, attachment_ids: list[str]) -> dict:
    if kind not in KINDS:
        raise MasarkError("Choose: summary or explanation.", status_code=422)
    lesson = (lesson or "").strip()
    text = (text or "").strip()
    if not subject_catalog.get(subject_slug):
        raise MasarkError("Choose a subject.", status_code=422)
    if len(lesson) < 2:
        raise MasarkError("Write the lesson's name.", status_code=422)
    moderation.check_text(lesson, text)
    ids = list(dict.fromkeys(attachment_ids or []))[:MAX_ATTACHMENTS]
    if len(text) < 30 and not ids:
        raise MasarkError("Write at least a few lines, or add a photo / PDF.", status_code=422)
    count = store.get(f"users/{uid}/post_days/{today.isoformat()}") or {}
    if int(count.get("n") or 0) >= DAILY_POSTS:
        raise MasarkError("That's a lot of posts for one day. Share more tomorrow!", status_code=429)
    attachments = []
    for fid in ids:
        m = file_store.meta(fid)
        if not m or m.get("owner") != uid or m.get("post_id"):
            raise MasarkError("One of the files is missing. Upload it again.", status_code=422)
        attachments.append({"id": fid, "type": m.get("kind"), "name": m.get("name"), "size": m.get("size")})
    pid = new_id()
    post = {
        "subject_slug": subject_slug, "subject_name": subject_label(subject_slug, lang), "lesson": lesson[:120],
        "kind": kind, "text": text[:8000], "attachments": attachments,
        "author_uid": uid, "author_name": points.public_name(profile), "grade": grade,
        "created_at": now_utc(), "helpful_count": 0, "comment_count": 0, "votes": {},
        "reporters": [], "hidden": False, "badges": [],
    }
    store.set(f"{_posts(grade)}/{pid}", post)
    for a in attachments:
        file_store.attach(a["id"], pid)
    store.increment(f"users/{uid}/post_days/{today.isoformat()}", {"n": 1})
    points.award(uid, f"post:{pid}", points.POINTS["post_created"], "post_created", today)
    return get_post(uid, grade, lang, today, pid)


def _own(uid: str, grade: str, pid: str) -> dict:
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post:
        raise NotFoundError("Post not found")
    if post.get("author_uid") != uid:
        raise MasarkError("Only the author can do this.", status_code=403)
    return post


def delete_post(uid: str, grade: str, pid: str) -> None:
    post = _own(uid, grade, pid)
    for a in post.get("attachments", []):
        file_store.remove(a["id"])
    for c in store.list(f"{_posts(grade)}/{pid}/comments"):
        store.delete(f"{_posts(grade)}/{pid}/comments/{c['id']}")
    store.delete(f"{_posts(grade)}/{pid}")
    points.revoke(uid, f"post:{pid}")


def toggle_helpful(uid: str, grade: str, pid: str, today: date) -> dict:
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post or post.get("hidden"):
        raise NotFoundError("Post not found")
    path = f"{_posts(grade)}/{pid}/helpful/{uid}"
    author = post.get("author_uid")
    if store.get(path):
        store.delete(path)
        store.increment(f"{_posts(grade)}/{pid}", {"helpful_count": -1})
        if author != uid:
            points.revoke(author, f"helpful:{pid}:{uid}")
        on = False
    else:
        store.set(path, {"at": now_utc()})
        store.increment(f"{_posts(grade)}/{pid}", {"helpful_count": 1})
        if author != uid:
            points.award(author, f"helpful:{pid}:{uid}", points.POINTS["post_helpful"], "post_helpful", today)
        on = True
    count = int((store.get(f"{_posts(grade)}/{pid}") or {}).get("helpful_count") or 0)
    return {"i_found_helpful": on, "helpful_count": max(0, count)}


def vote(uid: str, grade: str, pid: str, today: date) -> dict:
    """One vote per subject per week: voting another post moves it, voting the same post again removes it."""
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post or post.get("hidden"):
        raise NotFoundError("Post not found")
    if post.get("author_uid") == uid:
        raise MasarkError("You can't vote for your own post.", status_code=422)
    week = _week_of(today)
    subject = post.get("subject_slug")
    vpath = f"community/{grade}/votes/{week}:{subject}:{uid}"
    old = store.get(vpath)
    if old:  # take the old vote back
        old_pid = old.get("post_id")
        store.increment(f"{_posts(grade)}/{old_pid}", {f"votes.{week}": -1})
        old_post = store.get(f"{_posts(grade)}/{old_pid}") or {}
        if old_post.get("author_uid"):
            points.revoke(old_post["author_uid"], f"vote:{old_pid}:{uid}:{week}")
        store.delete(vpath)
        if old_pid == pid:
            return {"i_voted": False, "votes_this_week": _votes(grade, pid, week)}
    store.set(vpath, {"post_id": pid, "voter": uid, "week": week, "subject_slug": subject, "at": now_utc()})
    store.increment(f"{_posts(grade)}/{pid}", {f"votes.{week}": 1})
    points.award(post["author_uid"], f"vote:{pid}:{uid}:{week}", points.POINTS["post_vote"], "post_vote", today)
    return {"i_voted": True, "votes_this_week": _votes(grade, pid, week)}


def _votes(grade: str, pid: str, week: str) -> int:
    return max(0, int(((store.get(f"{_posts(grade)}/{pid}") or {}).get("votes") or {}).get(week) or 0))


def report(uid: str, grade: str, pid: str, reason: str) -> dict:
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post:
        raise NotFoundError("Post not found")
    if post.get("author_uid") == uid:
        raise MasarkError("You can't report your own post.", status_code=422)
    reporters = list(post.get("reporters") or [])
    if uid not in reporters:
        reporters.append(uid)
    hidden = len(reporters) >= HIDE_AFTER_REPORTS
    store.set(f"{_posts(grade)}/{pid}", {"reporters": reporters, "hidden": hidden,
                                         "last_report": (reason or "")[:200]}, merge=True)
    return {"reported": True, "hidden": hidden}


# ----------------------------------------------------------------------------- comments
def comments(uid: str, grade: str, pid: str) -> list[dict]:
    rows = store.list(f"{_posts(grade)}/{pid}/comments", order_by="created_at")
    blocked = moderation.blocked_by(uid)
    return [{"id": c["id"], "text": c.get("text", ""), "author_name": c.get("author_name"),
             "author_uid": c.get("author_uid"), "is_mine": c.get("author_uid") == uid,
             "created_at": c.get("created_at")} for c in rows if c.get("author_uid") not in blocked]


def add_comment(uid: str, profile: dict, grade: str, pid: str, text: str) -> list[dict]:
    text = (text or "").strip()
    if not text:
        raise MasarkError("Write something first.", status_code=422)
    moderation.check_text(text)
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post or post.get("hidden"):
        raise NotFoundError("Post not found")
    store.set(f"{_posts(grade)}/{pid}/comments/{new_id()}", {
        "text": text[:1000], "author_uid": uid, "author_name": points.public_name(profile), "created_at": now_utc()})
    store.increment(f"{_posts(grade)}/{pid}", {"comment_count": 1})
    return comments(uid, grade, pid)


def delete_comment(uid: str, grade: str, pid: str, cid: str) -> list[dict]:
    c = store.get(f"{_posts(grade)}/{pid}/comments/{cid}")
    post = store.get(f"{_posts(grade)}/{pid}") or {}
    if c and (c.get("author_uid") == uid or post.get("author_uid") == uid):
        store.delete(f"{_posts(grade)}/{pid}/comments/{cid}")
        store.increment(f"{_posts(grade)}/{pid}", {"comment_count": -1})
    return comments(uid, grade, pid)


# ----------------------------------------------------------------------------- best of the week
def _finalize_week(grade: str, week: str, lang: str) -> None:
    """Freeze the winners of a finished week (once): most votes in each subject wins."""
    if store.get(f"community/{grade}/winners_done/{week}"):
        return
    best: dict[str, dict] = {}
    for p in store.list(_posts(grade)):
        v = int((p.get("votes") or {}).get(week) or 0)
        if v <= 0 or p.get("hidden"):
            continue
        s = p.get("subject_slug")
        cur = best.get(s)
        if cur is None or v > cur["v"] or (v == cur["v"] and int(p.get("helpful_count") or 0) > cur["h"]):
            best[s] = {"v": v, "h": int(p.get("helpful_count") or 0), "post": p}
    for s, b in best.items():
        p = b["post"]
        if store.create(f"community/{grade}/winners/{week}:{s}", {
            "week": week, "subject_slug": s, "post_id": p["id"], "votes": b["v"], "lesson": p.get("lesson"),
            "kind": p.get("kind"), "author_uid": p.get("author_uid"), "author_name": p.get("author_name"),
            "created_at": now_utc(),
        }):
            badges = list(p.get("badges") or []) + [{"type": "weekly_winner", "week": week}]
            store.set(f"{_posts(grade)}/{p['id']}", {"badges": badges}, merge=True)
            points.award(p["author_uid"], f"winner:{grade}:{s}:{week}", points.POINTS["weekly_winner"], "weekly_winner")
    store.set(f"community/{grade}/winners_done/{week}", {"at": now_utc()})


def best_of_week(uid: str, grade: str, lang: str, today: date, subject: str | None = None) -> dict:
    """This week's race per subject (top 3 so far) + last week's winners + the hall of fame."""
    _totals_cache.clear()
    week = _week_of(today)
    last_week = _week_of(date.fromisoformat(week) - timedelta(days=1))
    _finalize_week(grade, last_week, lang)
    voted = _my_votes(grade, uid, week)
    voted_ids = set(voted.values())
    race: dict[str, list] = {}
    blocked = moderation.blocked_by(uid)
    for p in store.list(_posts(grade)):
        if p.get("hidden") or p.get("author_uid") in blocked:
            continue
        if subject and p.get("subject_slug") != subject:
            continue
        if int((p.get("votes") or {}).get(week) or 0) > 0:
            race.setdefault(p.get("subject_slug"), []).append(p)
    out_race = []
    for s, ps in race.items():
        ps.sort(key=lambda p: (-int((p.get("votes") or {}).get(week) or 0), -int(p.get("helpful_count") or 0)))
        out_race.append({"subject_slug": s, "subject_name": subject_label(s, lang),
                         "posts": [_out(p, uid, lang, week, voted_ids, set()) for p in ps[:3]],
                         "my_vote": voted.get(s)})
    out_race.sort(key=lambda r: -sum(x["votes_this_week"] for x in r["posts"]))
    winners = store.list(f"community/{grade}/winners", order_by="week", descending=True, limit=60)
    if subject:
        winners = [w for w in winners if w.get("subject_slug") == subject]
    hall = [{"week": w.get("week"), "subject_slug": w.get("subject_slug"),
             "subject_name": subject_label(w.get("subject_slug", ""), lang), "post_id": w.get("post_id"),
             "lesson": w.get("lesson"), "kind": w.get("kind"), "author_name": w.get("author_name"),
             "votes": w.get("votes"), "is_me": w.get("author_uid") == uid} for w in winners]
    week_end = date.fromisoformat(week) + timedelta(days=6)
    return {"week": week, "ends_on": week_end.isoformat(), "days_left": (week_end - today).days,
            "race": out_race, "last_week": [h for h in hall if h["week"] == last_week], "hall_of_fame": hall}


# ----------------------------------------------------------------------------- account deletion
def erase_user(uid: str, grade: str) -> None:
    """Remove everything a deleted account left in the community: its posts (with their files and
    comments), its comments and "helpful" marks on other posts, its votes, and stray uploads."""
    for p in store.list(_posts(grade)):
        pid = p["id"]
        if p.get("author_uid") == uid:
            for a in p.get("attachments", []):
                file_store.remove(a["id"])
            for c in store.list(f"{_posts(grade)}/{pid}/comments"):
                store.delete(f"{_posts(grade)}/{pid}/comments/{c['id']}")
            for h in store.list(f"{_posts(grade)}/{pid}/helpful"):
                store.delete(f"{_posts(grade)}/{pid}/helpful/{h['id']}")
            store.delete(f"{_posts(grade)}/{pid}")
            continue
        for c in store.list(f"{_posts(grade)}/{pid}/comments"):
            if c.get("author_uid") == uid:
                store.delete(f"{_posts(grade)}/{pid}/comments/{c['id']}")
                store.increment(f"{_posts(grade)}/{pid}", {"comment_count": -1})
        if store.get(f"{_posts(grade)}/{pid}/helpful/{uid}"):
            store.delete(f"{_posts(grade)}/{pid}/helpful/{uid}")
            store.increment(f"{_posts(grade)}/{pid}", {"helpful_count": -1})
    for v in store.list(f"community/{grade}/votes", where=("voter", uid)):
        store.increment(f"{_posts(grade)}/{v.get('post_id')}", {f"votes.{v.get('week')}": -1})
        store.delete(f"community/{grade}/votes/{v['id']}")
    for u in store.list("uploads", where=("owner", uid)):
        file_store.remove(u["id"])
