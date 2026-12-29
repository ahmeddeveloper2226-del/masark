"""
The students' community: one per grade (e.g. 3rd secondary). Students share their own summaries, explanations and
notes of a lesson, as text, photos of their paper or PDFs, ask each other questions, and help each other.

Spaces: every post belongs to a subject, and to a topic of its curriculum when there is one (chosen, or recognised from
the lesson's name), so a student finds everything about one topic in one place.
Quality before quantity: what others found helpful, the answer the asker chose and what a teacher recommended earn the
points; posting by itself earns little and only twice a day (services/points.py).

  community/{grade}/posts/{pid}                    summary | explanation | note | question
  community/{grade}/posts/{pid}/helpful/{uid}      "this helped me" (one per student)
  community/{grade}/posts/{pid}/comments/{cid}
  community/{grade}/votes/{week}:{subject}:{uid}   my vote for the best post of the week in a subject
  community/{grade}/winners/{week}:{subject}       the week's winner, frozen once the week is over

Weekly vote: each student has ONE vote per subject per week (they can move it; not for their own
post). When the week ends the post with most votes wins, its author gets points and a badge, and it
goes to the subject's hall of fame.
Reports: 3 different students reporting a post (or a comment) hides it until a teacher looks. "It is wrong" never hides
a post: it only puts it before a teacher.
Teachers (`class_posts`, `moderate`) see the posts their OWN students wrote in the subject of the class, nobody else's: they
can recommend one, add a correction, hide it or bring it back.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.core.exceptions import MasarkError, NotFoundError
from app.services import classroom, curriculum, file_store, moderation, notification_service, points, subject_catalog
from app.services.docstore import new_id, now_utc, store

KINDS = ("summary", "explanation", "note", "question")
REASONS = ("wrong", "copied", "rude", "spam", "private", "other")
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


def topic_of(post: dict) -> str | None:
    """The chosen topic; posts from before topics existed are recognised from the lesson's name."""
    if "topic_id" in post:
        return post["topic_id"]
    return curriculum.recognise(post.get("subject_slug") or "", post.get("lesson") or "")


def _hiding(post: dict) -> int:
    """How many reports count towards hiding (not the ones that only say it is wrong)."""
    why = post.get("reasons") or {}
    return sum(1 for u in post.get("reporters") or [] if why.get(u) != "wrong")


def _week_of(d: date) -> str:
    return points.current_week(d)


# ----------------------------------------------------------------------------- output
def _teacher_part(post: dict) -> dict:
    """What a teacher said about it. The name is looked up, never stored: it goes with the teacher's account."""
    pick, note = post.get("pick"), post.get("correction")
    return {"pick": {"teacher": classroom.teacher_name(pick["by"])} if pick else None,
            "correction": {"teacher": classroom.teacher_name(note["by"]), "text": note["text"]} if note else None}


def _out(post: dict, uid: str, lang: str, week: str, my_votes: set[str], my_helpful: set[str]) -> dict:
    pid, topic = post["id"], topic_of(post)
    return {
        "topic_id": topic, "topic_name": curriculum.label(topic, lang) if topic else None, **_teacher_part(post),
        "answered": bool(post.get("answer")), "edited": bool(post.get("edited_at")),
        "hidden_why": ((post.get("hidden_by") or {}).get("why") or "reports") if post.get("hidden") and post.get("author_uid") == uid else None,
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


# ----------------------------------------------------------------------------- feed, spaces, search
def _visible(uid: str, grade: str) -> list[dict]:
    """The newest posts this student may see."""
    blocked = moderation.blocked_by(uid)
    return [r for r in store.list(_posts(grade), order_by="created_at", descending=True, limit=FEED_WINDOW)
            if (not r.get("hidden") or r.get("author_uid") == uid) and r.get("author_uid") not in blocked]


def _worth(r: dict, week: str) -> int:
    """How good others say it is: a teacher's word first, then students' votes and "helpful"."""
    return (10 * bool(r.get("pick")) + 4 * bool(r.get("answer")) + int(r.get("helpful_count") or 0)
            + 2 * int((r.get("votes") or {}).get(week) or 0) + 3 * len(r.get("badges") or []))


def _stem(w: str) -> str:
    """والمقاومة / المقاومات -> مقاوم: the same word for a search."""
    w = next((w[len(p):] for p in ("وال", "بال", "فال", "كال", "ال", "لل") if w.startswith(p) and len(w) - len(p) >= 3), w)
    return next((w[:-len(e)] for e in ("ات", "ه") if w.endswith(e) and len(w) - len(e) >= 3), w)


def _fold(text: str) -> str:
    return " ".join(map(_stem, moderation._normalise(text).split()))


def _match(r: dict, words: list[str]) -> int:
    """0 = some word is nowhere in the post. The lesson and its topic count most, then the author, then the text."""
    t = curriculum.get(topic_of(r) or "") or {}
    head = " " + _fold(" ".join([r.get("lesson") or "", t.get("ar") or "", t.get("en") or "", t.get("unit_ar") or "", t.get("unit_en") or ""]))
    who = " " + _fold(r.get("author_name") or "")
    rest = " " + _fold(" ".join([r.get("text") or "", *(a.get("name") or "" for a in r.get("attachments") or [])]))
    total = 0
    for w in words:  # from the start of a word: "اوم" is not in "مقاومة"
        n = 5 * (f" {w}" in head) + 2 * (f" {w}" in who) + (f" {w}" in rest)
        if not n:
            return 0
        total += n
    return total


def feed(uid: str, grade: str, lang: str, today: date, subject: str | None = None, kind: str | None = None,
         q: str | None = None, sort: str = "new", mine: bool = False, offset: int = 0, *, topic: str | None = None,
         files: str | None = None, days: int | None = None, only: str | None = None) -> dict:
    """`files`: image | pdf. `days`: no older than. `only`: open (questions without an answer) | picked (by a teacher)."""
    _totals_cache.clear()
    week = _week_of(today)
    rows = _visible(uid, grade)
    if subject:
        rows = [r for r in rows if r.get("subject_slug") == subject]
    if topic:
        rows = [r for r in rows if topic_of(r) == topic]
    if kind in KINDS:
        rows = [r for r in rows if r.get("kind") == kind]
    if mine:
        rows = [r for r in rows if r.get("author_uid") == uid]
    if files:
        rows = [r for r in rows if any(a.get("type") == files for a in r.get("attachments") or [])]
    if days:
        rows = [r for r in rows if r["created_at"] >= now_utc() - timedelta(days=days)]
    if only == "open":
        rows = [r for r in rows if r.get("kind") == "question" and not r.get("answer")]
    elif only == "picked":
        rows = [r for r in rows if r.get("pick")]
    words = _fold(q or "").split()
    found = {r["id"]: _match(r, words) for r in rows} if words else {}
    if words:
        rows = [r for r in rows if found[r["id"]]]
    if sort == "top":
        rows.sort(key=lambda r: -_worth(r, week))          # (stable: the newest first among equals)
    elif words:
        rows.sort(key=lambda r: -found[r["id"]])
    page = rows[offset: offset + PAGE]
    voted = set(_my_votes(grade, uid, week).values())
    helpful = {r["id"] for r in page if store.get(f"{_posts(grade)}/{r['id']}/helpful/{uid}")}
    return {"posts": [_out(r, uid, lang, week, voted, helpful) for r in page], "count": len(rows),
            "next_offset": offset + PAGE if offset + PAGE < len(rows) else None, "week": week}


def spaces(uid: str, grade: str, lang: str, subject: str) -> list[dict]:
    """The topics of a subject that have posts, by unit, with how much there is in each."""
    n: dict[str, dict] = {}
    for r in _visible(uid, grade):
        t = topic_of(r) if r.get("subject_slug") == subject else None
        if t and not r.get("hidden"):
            c = n.setdefault(t, {"posts": 0, "open": 0, "picked": 0})
            c["posts"] += 1
            c["open"] += r.get("kind") == "question" and not r.get("answer")
            c["picked"] += bool(r.get("pick"))
    k = "ar" if lang == "ar" else "en"
    return [{"topic_id": t["id"], "name": t[k], "unit": t[f"unit_{k}"], **n[t["id"]]} for t in curriculum.all_for(subject, "all") if t["id"] in n]


def contributions(uid: str, grade: str) -> dict:
    """What this student gave the others, not how much they clicked."""
    posts = [p for p in store.list(_posts(grade), where=("author_uid", uid)) if not p.get("hidden")]
    counts = (store.get(f"leaderboard/{uid}") or {}).get("counts") or {}
    return {"posts": len(posts), "helpful": sum(max(0, int(p.get("helpful_count") or 0)) for p in posts),
            "answers": int(counts.get("best_answer") or 0), "picked": sum(bool(p.get("pick")) for p in posts),
            "wins": int(counts.get("weekly_winner") or 0)}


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
                kind: str, text: str, attachment_ids: list[str], topic_id: str | None = None) -> dict:
    if kind not in KINDS:
        raise MasarkError("Choose what kind of post it is.", status_code=422)
    lesson = (lesson or "").strip()
    text = (text or "").strip()
    if not subject_catalog.get(subject_slug):
        raise MasarkError("Choose a subject.", status_code=422)
    if len(lesson) < 2:
        raise MasarkError("Write the lesson's name.", status_code=422)
    moderation.check_text(lesson, text)
    ids = list(dict.fromkeys(attachment_ids or []))[:MAX_ATTACHMENTS]
    if len(text) < (10 if kind == "question" else 30) and not ids:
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
        "topic_id": _topic(subject_slug, topic_id, lesson, grade),
        "kind": kind, "text": text[:8000], "attachments": attachments,
        "author_uid": uid, "author_name": points.public_name(profile), "grade": grade,
        "created_at": now_utc(), "helpful_count": 0, "comment_count": 0, "votes": {},
        "reporters": [], "hidden": False, "badges": [],
    }
    store.set(f"{_posts(grade)}/{pid}", post)
    for a in attachments:
        file_store.attach(a["id"], pid)
    store.increment(f"users/{uid}/post_days/{today.isoformat()}", {"n": 1})
    if kind != "question":  # asking is free; the points are for who answers
        points.award(uid, f"post:{pid}", points.POINTS["post_created"], "post_created", today, subject_slug)
    return get_post(uid, grade, lang, today, pid)


def _topic(subject: str, topic_id: str | None, lesson: str, grade: str | None = None) -> str | None:
    """Only topics of the shared curriculum: a student's own topic means nothing to the others."""
    if topic_id:
        t = curriculum.get(topic_id)
        if not t or t["subject"] != subject:
            raise MasarkError("Choose a topic of this subject.", status_code=422)
        return topic_id
    return curriculum.recognise(subject, lesson, grade)


def edit_post(uid: str, grade: str, lang: str, today: date, pid: str, *, lesson: str | None, text: str | None, topic_id: str | None) -> dict:
    post = _own(uid, grade, pid)
    lesson = (lesson if lesson is not None else post["lesson"]).strip()[:120]
    text = (text if text is not None else post["text"]).strip()[:8000]
    if len(lesson) < 2:
        raise MasarkError("Write the lesson's name.", status_code=422)
    if len(text) < (10 if post["kind"] == "question" else 30) and not post.get("attachments"):
        raise MasarkError("Write at least a few lines, or add a photo / PDF.", status_code=422)
    moderation.check_text(lesson, text)
    changes = {"lesson": lesson, "text": text, "topic_id": _topic(post["subject_slug"], topic_id or None, lesson, grade), "edited_at": now_utc()}
    if text != post["text"] and post.get("pick"):  # the teacher recommended the other text
        changes["pick"] = None
        points.revoke(uid, f"pick:{pid}")
    store.set(f"{_posts(grade)}/{pid}", changes, merge=True)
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
    for key in ("post", "proven", "pick"):
        points.revoke(uid, f"{key}:{pid}")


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
            points.award(author, f"helpful:{pid}:{uid}", points.POINTS["post_helpful"], "post_helpful", today, post.get("subject_slug"))
        on = True
    count = int((store.get(f"{_posts(grade)}/{pid}") or {}).get("helpful_count") or 0)
    others = count - bool(store.get(f"{_posts(grade)}/{pid}/helpful/{author}"))
    if others < points.PROVEN_BY:
        points.revoke(author, f"proven:{pid}")
    elif points.award(author, f"proven:{pid}", points.POINTS["post_proven"], "post_proven", today, post.get("subject_slug")):
        notification_service.tell(author, ("زمايلك استفادوا من منشورك", post["lesson"]), ("Your post is helping others", post["lesson"]),
                                  "community", route=f"/community/{pid}", level="low", key=f"proven-{pid}")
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
    points.award(post["author_uid"], f"vote:{pid}:{uid}:{week}", points.POINTS["post_vote"], "post_vote", today, subject)
    return {"i_voted": True, "votes_this_week": _votes(grade, pid, week)}


def _votes(grade: str, pid: str, week: str) -> int:
    return max(0, int(((store.get(f"{_posts(grade)}/{pid}") or {}).get("votes") or {}).get(week) or 0))


def report(uid: str, grade: str, pid: str, reason: str, cid: str | None = None) -> dict:
    """A post, or (`cid`) one of its comments."""
    path = f"{_posts(grade)}/{pid}" + (f"/comments/{cid}" if cid else "")
    post = store.get(path) if "/" not in f"{pid}{cid or ''}" else None
    if not post:
        raise NotFoundError("Post not found")
    if post.get("author_uid") == uid:
        raise MasarkError("You can't report your own post.", status_code=422)
    reporters, why = list(post.get("reporters") or []), dict(post.get("reasons") or {})
    if uid not in reporters and uid not in (post.get("cleared") or []):  # a teacher already looked at what they said
        reporters.append(uid)
        why[uid] = reason if reason in REASONS else "other"
    now = {**post, "reporters": reporters, "reasons": why}
    hidden = bool(post.get("hidden")) or _hiding(now) >= HIDE_AFTER_REPORTS
    store.set(path, {"reporters": reporters, "reasons": why, "hidden": hidden}, merge=True)
    if hidden and not post.get("hidden") and not cid:
        notification_service.tell(post["author_uid"], ("منشورك اتخفى لحد ما يتراجع", post["lesson"]), ("Your post is hidden until it is checked", post["lesson"]),
                                  "moderation", route=f"/community/{pid}")
    return {"reported": True, "hidden": hidden}


# ----------------------------------------------------------------------------- comments + answers
def comments(uid: str, grade: str, pid: str) -> list[dict]:
    rows = store.list(f"{_posts(grade)}/{pid}/comments", order_by="created_at")
    blocked = moderation.blocked_by(uid)
    best = ((store.get(f"{_posts(grade)}/{pid}") or {}).get("answer") or {}).get("comment")
    out = [{"id": c["id"], "text": c.get("text", ""), "author_name": c.get("author_name"),
            "author_uid": c.get("author_uid"), "is_mine": c.get("author_uid") == uid, "is_answer": c["id"] == best,
            "created_at": c.get("created_at")} for c in rows
           if c.get("author_uid") not in blocked and (not c.get("hidden") or c.get("author_uid") == uid)]
    return sorted(out, key=lambda c: not c["is_answer"])


def add_comment(uid: str, profile: dict, grade: str, pid: str, text: str) -> list[dict]:
    text = (text or "").strip()
    if not text:
        raise MasarkError("Write something first.", status_code=422)
    moderation.check_text(text)
    post = store.get(f"{_posts(grade)}/{pid}")
    if not post or post.get("hidden") or post.get("author_uid") in moderation.blocked_by(uid):
        raise NotFoundError("Post not found")
    store.set(f"{_posts(grade)}/{pid}/comments/{new_id()}", {
        "text": text[:1000], "author_uid": uid, "author_name": points.public_name(profile), "created_at": now_utc()})
    store.increment(f"{_posts(grade)}/{pid}", {"comment_count": 1})
    if post["author_uid"] != uid:
        asked, name = post.get("kind") == "question", points.public_name(profile)
        notification_service.tell(
            post["author_uid"], (f"{name} رد على سؤالك" if asked else f"{name} علّق على منشورك", text), (f"{name} answered your question" if asked else f"{name} commented on your post", text),
            "answer" if asked else "community", route=f"/community/{pid}", level="normal" if asked else "low")
    return comments(uid, grade, pid)


def choose_answer(uid: str, grade: str, pid: str, cid: str, today: date) -> list[dict]:
    """The one who asked says which answer solved it (the same one again takes it back)."""
    post = _own(uid, grade, pid)
    if post.get("kind") != "question":
        raise MasarkError("Only a question has a best answer.", status_code=422)
    c = store.get(f"{_posts(grade)}/{pid}/comments/{cid}") if "/" not in cid else None
    if not c or c.get("hidden"):
        raise NotFoundError("Not found")
    old = post.get("answer")
    if old:
        points.revoke(old["by"], f"answer:{pid}")
    new = None if old and old["comment"] == cid else {"comment": cid, "by": c["author_uid"]}
    store.set(f"{_posts(grade)}/{pid}", {"answer": new}, merge=True)
    if new and new["by"] != uid:
        points.award(new["by"], f"answer:{pid}", points.POINTS["best_answer"], "best_answer", today, post["subject_slug"])
        notification_service.tell(new["by"], ("إجابتك حلت السؤال", post["lesson"]), ("Your answer solved it", post["lesson"]),
                                  "community", route=f"/community/{pid}", key=f"answer-{pid}-{cid}")
    return comments(uid, grade, pid)


def _drop_comment(grade: str, pid: str, post: dict, cid: str) -> None:
    store.delete(f"{_posts(grade)}/{pid}/comments/{cid}")
    store.increment(f"{_posts(grade)}/{pid}", {"comment_count": -1})
    best = post.get("answer")
    if best and best["comment"] == cid:
        store.set(f"{_posts(grade)}/{pid}", {"answer": None}, merge=True)
        points.revoke(best["by"], f"answer:{pid}")


def delete_comment(uid: str, grade: str, pid: str, cid: str) -> list[dict]:
    c = store.get(f"{_posts(grade)}/{pid}/comments/{cid}")
    post = store.get(f"{_posts(grade)}/{pid}") or {}
    if c and (c.get("author_uid") == uid or post.get("author_uid") == uid):
        _drop_comment(grade, pid, post, cid)
    return comments(uid, grade, pid)


# ----------------------------------------------------------------------------- the class teacher
def _of_class(cls: dict, pid: str | None = None) -> list[dict]:
    """The posts of this class's own students in its subject."""
    here = {m["student"] for m in classroom.members(cls["id"])}
    if pid:
        rows = [p] if "/" not in pid and (p := store.get(f"{_posts(cls['grade'])}/{pid}")) else []
    else:
        rows = store.list(_posts(cls["grade"]), where=("subject_slug", cls["subject_slug"]))
    return [r for r in rows if r.get("author_uid") in here and r.get("subject_slug") == cls["subject_slug"]]


def _reported(doc: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for u in doc.get("reporters") or []:
        r = (doc.get("reasons") or {}).get(u) or "other"
        out[r] = out.get(r, 0) + 1
    return out


def class_posts(cls: dict, lang: str) -> dict:
    """For the teacher: what needs a look first, then the newest."""
    _totals_cache.clear()
    rows = sorted(_of_class(cls), key=lambda r: r["created_at"], reverse=True)[:100]
    out = []
    for r in rows:
        said = store.list(f"{_posts(cls['grade'])}/{r['id']}/comments", order_by="created_at") if r.get("comment_count") else []
        out.append({**_out(r, "", lang, "", set(), set()), "is_mine": False, "hidden_by_me": bool(r.get("hidden_by")), "reports": _reported(r),
                    "comments": [{"id": c["id"], "text": c["text"], "author_name": c.get("author_name"), "created_at": c["created_at"], "hidden": bool(c.get("hidden")),
                                  "reports": _reported(c), "is_answer": (r.get("answer") or {}).get("comment") == c["id"]} for c in said]})
    looked = lambda p: bool(p["reports"]) or (p["hidden"] and not p["hidden_by_me"]) or any(c["reports"] for c in p["comments"])  # noqa: E731
    out.sort(key=lambda p: not looked(p))
    names = {m["student"]: m["name"] for m in classroom.members(cls["id"])}
    by: dict[str, dict] = {}
    for r in rows:
        b = by.setdefault(r["author_uid"], {"name": names[r["author_uid"]], "posts": 0, "helpful": 0, "picked": 0})
        b["posts"] += 1
        b["helpful"] += max(0, int(r.get("helpful_count") or 0))
        b["picked"] += bool(r.get("pick"))
    return {"posts": out, "to_look": sum(looked(p) for p in out),
            "contributors": sorted(by.values(), key=lambda b: (-b["picked"], -b["helpful"], -b["posts"]))[:8]}


def moderate(teacher: str, cls: dict, pid: str, action: str, text: str, cid: str | None = None) -> None:
    """pick | unpick | correct (empty text takes it back) | hide (why) | restore. With `cid`: hide / restore one comment."""
    post = next(iter(_of_class(cls, pid)), None)
    if not post:
        raise NotFoundError("Post not found")
    path, author, text = f"{_posts(cls['grade'])}/{pid}", post["author_uid"], text.strip()[:500]
    moderation.check_text(text)
    name, route = classroom.teacher_name(teacher), f"/community/{pid}"
    if cid:
        c = store.get(f"{path}/comments/{cid}") if "/" not in cid else None
        if not c or action not in ("hide", "restore"):
            raise NotFoundError("Not found")
        store.set(f"{path}/comments/{cid}", {"hidden": action == "hide", **({} if action == "hide" else _cleared(c))}, merge=True)
        return
    if action == "pick":
        store.set(path, {"pick": {"by": teacher, "at": now_utc()}}, merge=True)
        if points.award(author, f"pick:{pid}", points.POINTS["teacher_pick"], "teacher_pick", subject=post["subject_slug"]):
            notification_service.tell(author, (f"{name} رشّح منشورك", post["lesson"]), (f"{name} recommended your post", post["lesson"]),
                                      "community", route=route, key=f"pick-{pid}")
    elif action == "unpick":
        store.set(path, {"pick": None}, merge=True)
        points.revoke(author, f"pick:{pid}")
    elif action == "correct":
        store.set(path, {"correction": {"by": teacher, "text": text, "at": now_utc()} if text else None, **(_cleared(post) if text else {})}, merge=True)
        if text:
            notification_service.tell(author, (f"{name} كتب تصحيح على منشورك", text), (f"{name} added a correction to your post", text), "community", route=route)
    elif action == "hide":
        store.set(path, {"hidden": True, "hidden_by": {"by": teacher, "why": text}, "pick": None}, merge=True)
        points.revoke(author, f"pick:{pid}")
        notification_service.tell(author, (f"{name} خفى منشورك", text or post["lesson"]), (f"{name} hid your post", text or post["lesson"]), "moderation", route=route)
    elif action == "restore":
        store.set(path, {"hidden": False, "hidden_by": None, **_cleared(post)}, merge=True)
    else:
        raise MasarkError("Unknown action.", status_code=422)


def _cleared(doc: dict) -> dict:
    """A teacher looked: the reports so far are settled, and the same students cannot hide it again."""
    return {"reporters": [], "reasons": {}, "cleared": sorted({*(doc.get("cleared") or []), *(doc.get("reporters") or [])})}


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
            points.award(p["author_uid"], f"winner:{grade}:{s}:{week}", points.POINTS["weekly_winner"], "weekly_winner", subject=s)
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
                _drop_comment(grade, pid, p, c["id"])
        if store.get(f"{_posts(grade)}/{pid}/helpful/{uid}"):
            store.delete(f"{_posts(grade)}/{pid}/helpful/{uid}")
            store.increment(f"{_posts(grade)}/{pid}", {"helpful_count": -1})
    for v in store.list(f"community/{grade}/votes", where=("voter", uid)):
        store.increment(f"{_posts(grade)}/{v.get('post_id')}", {f"votes.{v.get('week')}": -1})
        store.delete(f"community/{grade}/votes/{v['id']}")
    for u in store.list("uploads", where=("owner", uid)):
        file_store.remove(u["id"])
