"""
Messages between a teacher and the students of their classes.

  classes/{cid}/messages/{id}          to the whole class or one group: only the teacher writes
  threads/{teacher}:{student}          the private conversation of the two: last line + unread counts
  threads/{...}/messages/{id}

Only a teacher and a student of one of their classes can write to each other, and leaving the class ends it.
Students never see or reach each other here. Every text goes through the community's word filter, and nothing is
deleted by the writer, so a conversation can always be checked.
"""
from __future__ import annotations

from app.core.exceptions import MasarkError, NotFoundError
from app.services import classroom, moderation, notification_service
from app.services.docstore import new_id, now_utc, store

MAX_PER_DAY = {"teacher": 200, "student": 40}
SHOWN = 60


def _clean(text: str) -> str:
    text = "\n".join(line.rstrip() for line in text.strip().splitlines())[:1500]
    if not text:
        raise MasarkError("Write a message first.", status_code=422)
    moderation.check_text(text)
    return text


def _count(uid: str, role: str) -> None:
    day = f"users/{uid}/message_days/{now_utc():%Y-%m-%d}"
    if int((store.get(day) or {}).get("n") or 0) >= MAX_PER_DAY[role]:
        raise MasarkError("You've sent a lot of messages today. Try again tomorrow.", status_code=429)
    store.increment(day, {"n": 1})


# ----------------------------------------------------------------------------- class and group
def announce(teacher: str, cid: str, text: str, group: str | None) -> dict:
    cls = classroom.get_class(teacher, cid)
    target = classroom.clean_target(cls, {"type": "group", "group": group} if group else None)
    text = _clean(text)
    _count(teacher, "teacher")
    mid = new_id()
    store.set(f"classes/{cid}/messages/{mid}", {"text": text, "group": group, "at": now_utc()})
    classroom.later(_tell_class, cid, target, classroom.teacher_name(teacher), text)
    return store.get(f"classes/{cid}/messages/{mid}")


def _tell_class(cid: str, target: dict, name: str, text: str) -> None:
    for m in classroom.members(cid):
        if classroom.targeted(target, m):
            notification_service.tell(m["student"], (name, text), (name, text), kind="message")


def of_class(cid: str, m: dict | None = None) -> list[dict]:
    """Oldest first. `m`: only what this member was sent, since they joined."""
    rows = store.list(f"classes/{cid}/messages", order_by="at", descending=True, limit=SHOWN)
    return [{k: r.get(k) for k in ("id", "text", "group", "at")} for r in reversed(rows)
            if m is None or ((not r.get("group") or r["group"] == m.get("group")) and r["at"] >= m["joined_at"])]


# ----------------------------------------------------------------------------- one student
def _t(teacher: str, student: str) -> str:
    return f"threads/{teacher}:{student}"


def _together(teacher: str, student: str) -> dict:
    m = next((m for m in classroom.memberships(student) if m["teacher"] == teacher), None)
    if not m:
        raise NotFoundError("Not found")
    return m


def write(sender: str, teacher: str, student: str, text: str) -> dict:
    """`sender` is one of the two."""
    m = _together(teacher, student)
    role = "teacher" if sender == teacher else "student"
    text = _clean(text)
    _count(sender, role)
    path, mid = _t(teacher, student), new_id()
    store.set(f"{path}/messages/{mid}", {"from": role, "text": text, "at": now_utc()})
    other = "student" if role == "teacher" else "teacher"
    store.increment(path, {f"unread_{other}": 1}, extra={"teacher": teacher, "student": student, "last": text[:200], "last_from": role, "at": now_utc()})
    name = classroom.teacher_name(teacher) if role == "teacher" else m["name"]
    classroom.later(notification_service.tell, student if role == "teacher" else teacher, (name, text), (name, text), "message")
    return {"id": mid, "from": role, "text": text, "at": now_utc()}


def read(reader: str, teacher: str, student: str) -> list[dict]:
    _together(teacher, student)
    path = _t(teacher, student)
    if store.get(path):
        store.set(path, {"unread_teacher" if reader == teacher else "unread_student": 0}, merge=True)
    rows = store.list(f"{path}/messages", order_by="at", descending=True, limit=SHOWN)
    return [{k: r.get(k) for k in ("id", "from", "text", "at")} for r in reversed(rows)]


def threads_of_teacher(teacher: str) -> dict[str, dict]:
    """student -> {last, last_from, at, unread}"""
    return {t["student"]: {"last": t.get("last"), "last_from": t.get("last_from"), "at": t.get("at"), "unread": int(t.get("unread_teacher") or 0)}
            for t in store.list("threads", where=("teacher", teacher))}


def unread_for(student: str, m: dict) -> int:
    """New lines for a student in one class: what the teacher wrote to them, and to the class since they last looked."""
    own = int((store.get(_t(m["teacher"], student)) or {}).get("unread_student") or 0)
    seen = m.get("read_at") or m["joined_at"]
    return own + sum(1 for r in of_class(m["class_id"], m) if r["at"] > seen)


def seen(m: dict) -> None:
    store.set(f"class_members/{m['id']}", {"read_at": now_utc()}, merge=True)


def erase(uid: str) -> None:
    for t in store.list("threads", where=("student", uid)) + store.list("threads", where=("teacher", uid)):
        for m in store.list(f"threads/{t['id']}/messages"):
            store.delete(f"threads/{t['id']}/messages/{m['id']}")
        store.delete(f"threads/{t['id']}")
