"""
Teachers, their classes, and the students who joined.

  teachers/{uid}                    {code}                      the Teacher ID students type in the app
  teacher_codes/{code}              {teacher}
  classes/{cid}                     teacher, name, subject, weekly days, groups, open (to new students), rev
  classes/{cid}/lectures/{lid}      the teacher's schedule: type, date, lesson, topics, link
  class_members/{cid}:{student}     group, name, enrollment_id, rev (the schedule version they have)

Joining is the student's own act and shares ONE subject with the teacher (access.set_class_subjects); leaving
ends it at once. The class schedule is copied into each student's own subject, so everything they already use
(today, calendar, plan, reviews) works with it. Their own ticks, notes and extra lectures are never touched.
"""
from __future__ import annotations

import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import structlog

from app.core.exceptions import MasarkError, NotFoundError
from app.models.lecture import LectureCreate
from app.services import academic, access, curriculum, lecture_service, subject_catalog
from app.services import firestore_service as db
from app.services.docstore import new_id, now_utc, store
from app.services.schedule_service import to_date, today_in_tz

log = structlog.get_logger()

MAX_CLASSES, MAX_MEMBERS, MAX_JOINED, MAX_GROUPS, MAX_LECTURES = 30, 200, 15, 20, 300
_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="classes")


def later(fn, *args) -> None:
    """Work nobody has to wait for. One failure is logged and never stops the rest."""
    def run():
        try:
            fn(*args)
        except Exception:  # noqa: BLE001
            log.error("classroom.background_failed", fn=getattr(fn, "__name__", "?"), exc_info=True)
    _pool.submit(run)


# ----------------------------------------------------------------------------- the teacher
def require_teacher(uid: str) -> dict:
    profile = db.get_user(uid) or {}
    if access.role_of(profile) != "teacher":
        raise MasarkError("Only teacher accounts can do this.", status_code=403)
    return profile


def teacher_code(uid: str) -> str:
    known = store.get(f"teachers/{uid}")
    if known:
        return known["code"]
    while True:
        code = "".join(secrets.choice(access._ALPHABET) for _ in range(6))
        if store.create(f"teacher_codes/{code}", {"teacher": uid}):
            store.set(f"teachers/{uid}", {"code": code, "created_at": now_utc()})
            return code


def find_teacher(code: str) -> str:
    code = "".join(c for c in code.upper() if c in access._ALPHABET)
    doc = store.get(f"teacher_codes/{code}") if len(code) == 6 else None
    if not doc:
        raise NotFoundError("No teacher has this ID.")
    return doc["teacher"]


def teacher_name(uid: str) -> str:
    return str((db.get_user(uid) or {}).get("full_name") or "") or "—"


# ----------------------------------------------------------------------------- classes
def classes_of(teacher: str) -> list[dict]:
    return sorted(store.list("classes", where=("teacher", teacher)), key=lambda c: c["created_at"])


def get_class(teacher: str, cid: str) -> dict:
    """The class, if it is this teacher's. Anything else looks like a class that does not exist."""
    c = store.get(f"classes/{cid}") if "/" not in cid else None
    if not c or c["teacher"] != teacher:
        raise NotFoundError("Class not found")
    return c


def save_class(teacher: str, data: dict, cid: str | None = None) -> dict:
    if cid is None:
        if len(classes_of(teacher)) >= MAX_CLASSES:
            raise MasarkError("You've reached the number of classes.", status_code=422)
        known = subject_catalog.get(data["subject_slug"])
        if not known:
            raise MasarkError("Choose a subject from the list.", status_code=422)
        cid = new_id()
        store.set(f"classes/{cid}", {
            "teacher": teacher, "name": data["name"], "subject_slug": known["slug"], "lang": data.get("lang") or "en",
            "grade": data.get("grade") or "secondary:year_3",
            "upload_days": data.get("upload_days") or [], "offline_days": data.get("offline_days") or [],
            "groups": [], "open": True, "rev": 1, "created_at": now_utc()})
        return store.get(f"classes/{cid}")
    old = get_class(teacher, cid)
    changes = {k: v for k, v in data.items() if v is not None and k in ("name", "grade", "lang", "upload_days", "offline_days", "open")}
    if data.get("groups") is not None:
        changes["groups"] = _groups(old, data["groups"])
    if any(k in changes and changes[k] != old.get(k) for k in ("upload_days", "offline_days")):
        changes["rev"] = old["rev"] + 1
    store.set(f"classes/{cid}", changes, merge=True)
    if "groups" in changes:
        kept = {g["id"] for g in changes["groups"]}
        for m in members(cid):
            if m.get("group") and m["group"] not in kept:
                store.set(f"class_members/{m['id']}", {"group": None}, merge=True)
    if "rev" in changes:
        later(sync_class, cid)
    return store.get(f"classes/{cid}")


def _groups(old: dict, wanted: list[dict]) -> list[dict]:
    known = {g["id"] for g in old.get("groups") or []}
    out = []
    for g in wanted[:MAX_GROUPS]:
        name = " ".join(str(g.get("name") or "").split())[:40]
        if name:
            out.append({"id": g["id"] if g.get("id") in known else new_id()[:8], "name": name})
    return out


def delete_class(teacher: str, cid: str) -> None:
    get_class(teacher, cid)
    for m in members(cid):
        remove_member(cid, m["student"])
    from app.services import partners
    partners.class_gone(cid)
    from app.services import partner_orders
    partner_orders.class_gone(cid)
    for part_ in ("lectures", "messages"):
        for d in store.list(f"classes/{cid}/{part_}"):
            store.delete(f"classes/{cid}/{part_}/{d['id']}")
    store.delete(f"classes/{cid}")


# ----------------------------------------------------------------------------- members
def _m(cid: str, student: str) -> str:
    return f"class_members/{cid}:{student}"


def members(cid: str) -> list[dict]:
    return sorted(store.list("class_members", where=("class_id", cid)), key=lambda m: m.get("name") or "")


def member(cid: str, student: str) -> dict | None:
    return store.get(_m(cid, student)) if "/" not in cid + student else None


def memberships(student: str) -> list[dict]:
    return store.list("class_members", where=("student", student))


def of_student(student: str) -> list[tuple[dict, dict]]:
    """(membership, class) of every class this student is in."""
    out = []
    for m in memberships(student):
        c = store.get(f"classes/{m['class_id']}")
        if c:
            out.append((m, c))
    return out


def targeted(target: dict | None, m: dict) -> bool:
    """Is this member one of the students something was sent to? target: class | group | students."""
    t = target or {"type": "class"}
    if t["type"] == "group":
        return m.get("group") == t.get("group")
    if t["type"] == "students":
        return m["student"] in (t.get("students") or [])
    return True


def clean_target(cls: dict, target: dict | None) -> dict:
    t = target or {"type": "class"}
    if t.get("type") == "group":
        if t.get("group") not in {g["id"] for g in cls.get("groups") or []}:
            raise MasarkError("Choose a group of this class.", status_code=422)
        return {"type": "group", "group": t["group"]}
    if t.get("type") == "students":
        here = {m["student"] for m in members(cls["id"])}
        chosen = [s for s in dict.fromkeys(t.get("students") or []) if s in here]
        if not chosen:
            raise MasarkError("Choose at least one student of this class.", status_code=422)
        return {"type": "students", "students": chosen}
    return {"type": "class"}


def join(student: str, code: str, cid: str) -> dict:
    profile = db.get_user(student) or {}
    if access.role_of(profile) != "student" or not profile.get("onboarding_completed"):
        raise MasarkError("Only student accounts can join a class.", status_code=403)
    teacher = find_teacher(code)
    cls = get_class(teacher, cid)
    if member(cid, student):
        return cls
    if not cls.get("open"):
        raise MasarkError("This class is closed to new students. Ask your teacher.", status_code=409)
    if len(memberships(student)) >= MAX_JOINED:
        raise MasarkError("You've reached the number of classes.", status_code=422)
    if len(members(cid)) >= MAX_MEMBERS:
        raise MasarkError("This class is full.", status_code=409)
    store.set(_m(cid, student), {
        "class_id": cid, "student": student, "teacher": teacher, "group": None, "rev": 0,
        "name": str(profile.get("full_name") or "—")[:80], "read_at": now_utc(), "joined_at": now_utc()})
    _share(student, teacher)
    sync_member(cls, member(cid, student))
    return cls


def _share(student: str, teacher: str) -> None:
    access.set_class_subjects(student, teacher, [c["subject_slug"] for _, c in of_student(student) if c["teacher"] == teacher])


def remove_member(cid: str, student: str) -> None:
    """The student left, or the teacher took them out: the sharing ends now. The lectures stay theirs."""
    m = member(cid, student)
    if not m:
        raise NotFoundError("Student not found")
    store.delete(_m(cid, student))
    _share(student, m["teacher"])
    from app.services import partners
    partners.left_class(student, cid)


def part(a: str, b: str) -> bool:
    """Either of the two ended the connection: the student leaves all classes of that teacher."""
    left = [m for m in memberships(a) if m["teacher"] == b] + [m for m in memberships(b) if m["teacher"] == a]
    for m in left:
        remove_member(m["class_id"], m["student"])
    return bool(left)


def rename(student: str, name: str) -> None:
    for m in memberships(student):
        store.set(f"class_members/{m['id']}", {"name": name[:80]}, merge=True)


def set_group(teacher: str, cid: str, student: str, group: str | None) -> None:
    cls = get_class(teacher, cid)
    if not member(cid, student):
        raise NotFoundError("Student not found")
    if group and group not in {g["id"] for g in cls.get("groups") or []}:
        raise MasarkError("Choose a group of this class.", status_code=422)
    store.set(_m(cid, student), {"group": group}, merge=True)


# ----------------------------------------------------------------------------- the schedule
def lectures(cid: str) -> list[dict]:
    return sorted(store.list(f"classes/{cid}/lectures"), key=lambda l: (l["lecture_date"], l["created_at"]))


def save_lecture(teacher: str, cid: str, data: dict, lid: str | None = None) -> dict:
    cls = get_class(teacher, cid)
    if lid and ("/" in lid or not store.get(f"classes/{cid}/lectures/{lid}")):
        raise NotFoundError("Lecture not found")
    if not lid and len(lectures(cid)) >= MAX_LECTURES:
        raise MasarkError("This class has too many lectures.", status_code=422)
    path = f"classes/{cid}/lectures/{lid or new_id()}"
    old = store.get(path) or {}
    doc = {k: data.get(k) for k in ("type", "title", "url", "duration_min", "homework_min")}
    doc |= {"lecture_date": data["lecture_date"].isoformat(), **checked_topics(teacher, data.get("topic_ids") or []),
            "created_at": old.get("created_at") or now_utc()}
    store.set(path, doc)
    _changed(cls)
    moved = bool(old) and old["lecture_date"] != doc["lecture_date"]
    if doc["lecture_date"] >= today_in_tz(None).isoformat() and moved:
        later(_tell_moved, cls, path.rsplit("/", 1)[1], doc)
    return store.get(path)


def _tell_moved(cls: dict, lid: str, doc: dict) -> None:
    from app.services import notification_service
    d = date.fromisoformat(doc["lecture_date"])
    what = doc.get("title") or cls["name"]
    for m in members(cls["id"]):
        notification_service.tell(m["student"], ("ميعاد محاضرة اتغير", f"{what}: {d.day}/{d.month}"), ("A lecture moved", f"{what}: {d.day}/{d.month}"),
                                  "schedule", key=f"moved-{lid}-{doc['lecture_date']}")


def delete_lecture(teacher: str, cid: str, lid: str) -> None:
    cls = get_class(teacher, cid)
    if "/" in lid or not store.get(f"classes/{cid}/lectures/{lid}"):
        raise NotFoundError("Lecture not found")
    store.delete(f"classes/{cid}/lectures/{lid}")
    _changed(cls)


def _changed(cls: dict) -> None:
    store.set(f"classes/{cls['id']}", {"rev": cls["rev"] + 1}, merge=True)
    later(sync_class, cls["id"])


def checked_topics(teacher: str, ids: list[str]) -> dict:
    """Topic ids + the names of the teacher's own topics, which are copied to each student who needs them."""
    return lecture_service.topic_fields(teacher, ids[:curriculum.MAX_TOPICS_PER_LECTURE])


def give_topics(student: str, names: dict[str, str] | None) -> None:
    """A teacher's own topic ("x.subject.hash of the name") gets the same id in the student's list."""
    for tid, name in (names or {}).items():
        if not curriculum.is_valid(student, tid):
            curriculum.add_custom(student, tid.split(".")[1], name)


def sync_class(cid: str) -> None:
    cls = store.get(f"classes/{cid}")
    if not cls:
        return
    plan = lectures(cid)
    for m in members(cid):
        try:
            sync_member(cls, m, plan)
        except Exception:  # noqa: BLE001 - it is tried again when the student opens the class (see refresh)
            log.warning("classroom.sync_failed", class_id=cid, exc_info=True)


def refresh(m: dict, cls: dict) -> dict:
    if m.get("rev") == cls["rev"]:
        return m
    sync_member(cls, m)
    return member(cls["id"], m["student"]) or m


def sync_member(cls: dict, m: dict, plan: list[dict] | None = None) -> None:
    """Bring one student's own subject in line with the class schedule. Safe to repeat."""
    student, slug = m["student"], cls["subject_slug"]
    profile = db.get_user(student) or {}
    today = today_in_tz(profile.get("timezone"))
    subject = next((e for e in db.list_enrollments(student) if e.get("subject_slug") == slug), None)
    if not subject:
        known = subject_catalog.get(slug) or {}
        doc = lecture_service.new_subject_doc(
            student, slug, known.get("en" if profile.get("language") == "en" else "ar") or slug, start=today)
        subject = {**doc, "id": db.create_enrollment(student, doc)}
    eid, days = subject["id"], {}
    added = dict(m.get("days") or {})  # the weekdays this class added: the student's own ones are never removed
    for key in ("upload_days", "offline_days"):
        own = set(subject.get(key) or []) - set(added.get(key) or [])
        days[key] = sorted(own | set(cls.get(key) or []))
        added[key] = sorted(set(cls.get(key) or []) - own)
    if any(days[k] != sorted(subject.get(k) or []) for k in days):
        db.update_enrollment(student, eid, days)
    _sync_lectures(student, eid, cls["id"], lectures(cls["id"]) if plan is None else plan, today)
    store.set(_m(cls["id"], student), {"rev": cls["rev"], "enrollment_id": eid, "days": added}, merge=True)


def _sync_lectures(student: str, eid: str, cid: str, plan: list[dict], today: date) -> None:
    mine = db.list_lectures(student, eid)
    linked = {l["class_lecture_id"]: l for l in mine if l.get("class_id") == cid}
    changed = False
    for lec in plan:
        give_topics(student, lec.get("custom_topics"))
        want = {"title": lec.get("title"), "lecture_date": lec["lecture_date"], "topic_ids": lec.get("topic_ids") or [],
                "custom_topics": lec.get("custom_topics") or {}, "homework_min": lec.get("homework_min")}
        if lec["type"] == "online":
            want |= {"url": lec.get("url"), "duration_min": lec.get("duration_min")}
        link = {"class_id": cid, "class_lecture_id": lec["id"]}
        have = linked.pop(lec["id"], None)
        if have is None:  # the student may have added this very lecture already: keep it, fill in what is missing
            have = next((l for l in mine if not l.get("class_id") and l.get("type") == lec["type"]
                         and to_date(l.get("lecture_date")) == to_date(lec["lecture_date"])), None)
            if have is None:
                made = lecture_service.new_lecture_doc(
                    LectureCreate(type=lec["type"], lecture_date=to_date(lec["lecture_date"])), today, mine)
                doc = {**made, **want, **link}
                mine.append({**doc, "id": db.create_lecture(student, eid, doc)})
                changed = True
                continue
            want = {k: v for k, v in want.items() if v and not have.get(k)} | link
        diff = {k: v for k, v in want.items() if have.get(k) != v}
        if diff:
            db.update_lecture(student, eid, have["id"], diff)
            have.update(diff)
            if "topic_ids" in diff or "title" in diff:
                academic.safely(academic.retag_lecture, student, have)
    for gone in linked.values():  # the teacher took it off the schedule
        if gone.get("watch_done") or gone.get("homework_done") or gone.get("homework_status"):
            db.update_lecture(student, eid, gone["id"], {"class_id": None, "class_lecture_id": None})
        else:
            db.delete_lecture(student, eid, gone["id"])
            academic.forget_lectures(student, lecture_id=gone["id"])
            changed = True
    if changed:
        lecture_service.recount_subject(student, eid)


def student_lecture(m: dict, class_lecture_id: str | None) -> dict | None:
    """The student's own copy of a class lecture."""
    if not class_lecture_id or not m.get("enrollment_id"):
        return None
    return next((l for l in db.list_lectures(m["student"], m["enrollment_id"])
                 if l.get("class_lecture_id") == class_lecture_id), None)


# ----------------------------------------------------------------------------- account deletion
def erase(uid: str) -> None:
    for m in memberships(uid):
        remove_member(m["class_id"], uid)
    for c in classes_of(uid):
        delete_class(uid, c["id"])
    mine = store.get(f"teachers/{uid}")
    if mine:
        store.delete(f"teacher_codes/{mine['code']}")
        store.delete(f"teachers/{uid}")
