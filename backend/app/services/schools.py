"""
A school on Masark: its people, their roles, its departments, and the classes that belong to it.

A school is made by Masark itself (the owner approves a request: services/school_requests.py, or app/school_cli.py), never
by signing up, because its administrators see the results of many students. Everybody else joins with a one-time code the school gives them, and a teacher decides which of their
classes belong to the school. The students of such a class are told, and from then on the school sees what the teacher
of the class sees: the results in the subject of the class, nothing else.

  schools/{sid}                  name, departments [{id, name, subjects}], created_at, city, contact, paused (by the owner of Masark)
  school_staff/{sid}:{uid}       school, uid, name, role: admin | head | teacher, departments, subjects, joined_at
  school_codes/{code}            school, role, departments, by, expires_at        used once, 7 days
  classes/{cid}.school           the school the class belongs to (None: the teacher's own)

  admin     everything of the school
  head      the classes, teachers and students of the subjects of their departments
  teacher   their own classes, and the trainings the school gave them
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from app.core.exceptions import MasarkError, NotFoundError
from app.services import access, classroom, notification_service, subject_catalog
from app.services import firestore_service as db
from app.services.docstore import new_id, now_utc, store

ROLES = ("admin", "head", "teacher")
CODE_DAYS = 7
MAX_STAFF, MAX_DEPARTMENTS, MAX_OPEN_CODES = 400, 30, 50


def _s(sid: str) -> str:
    return f"schools/{sid}"


def _st(sid: str, uid: str) -> str:
    return f"school_staff/{sid}:{uid}"


# ----------------------------------------------------------------------------- made by Masark
def create(name: str, sid: str | None = None, city: str = "", contact: dict | None = None) -> tuple[dict, str]:
    """-> the school and the first administrator's code."""
    name = " ".join(name.split())[:80]
    if len(name) < 3:
        raise MasarkError("The name of the school is too short.", status_code=422)
    sid = sid or "sch_" + new_id()[:12]
    store.set(_s(sid), {"name": name, "city": city, "contact": contact, "departments": [], "paused": False, "created_at": now_utc()})
    return store.get(_s(sid)), new_code(sid, "admin", [], by="masark")["code"]


# ----------------------------------------------------------------------------- who is who
def membership(uid: str) -> dict | None:
    """One school per person."""
    rows = store.list("school_staff", where=("uid", uid), limit=1)
    return rows[0] if rows else None


def me(uid: str) -> dict:
    m = membership(uid)
    if not m:
        raise NotFoundError("Not in a school")
    school = store.get(_s(m["school"]))
    if not school:
        raise NotFoundError("Not in a school")
    return {**m, "school_doc": school}


def check_open(school: dict | None) -> None:
    if (school or {}).get("paused"):
        raise MasarkError("This school is paused.", status_code=403)


def require(uid: str, *roles: str) -> dict:
    m = me(uid)
    if roles and m["role"] not in roles:
        raise MasarkError("Your role in the school does not allow this.", status_code=403)
    return m


def subjects_of(m: dict) -> set[str] | None:
    """What this person may see of the school. None = everything."""
    if m["role"] == "admin":
        return None
    if m["role"] == "head":
        deps = {d["id"]: d for d in m["school_doc"].get("departments") or []}
        return {s for d in m.get("departments") or [] if d in deps for s in deps[d]["subjects"]}
    return set()


def staff(sid: str) -> list[dict]:
    return sorted(store.list("school_staff", where=("school", sid)), key=lambda x: x.get("name") or "")


def classes(sid: str, only: set[str] | None = None) -> list[dict]:
    rows = store.list("classes", where=("school", sid))
    return sorted([c for c in rows if only is None or c["subject_slug"] in only], key=lambda c: (c["subject_slug"], c["name"]))


def class_of(m: dict, cid: str) -> dict:
    c = store.get(f"classes/{cid}") if "/" not in cid else None
    only = subjects_of(m)
    if not c or c.get("school") != m["school"] or (only is not None and c["subject_slug"] not in only):
        raise NotFoundError("Class not found")
    return c


# ----------------------------------------------------------------------------- codes
def new_code(sid: str, role: str, departments: list[str], by: str) -> dict:
    if role not in ROLES:
        raise MasarkError("Choose a role.", status_code=422)
    school = store.get(_s(sid)) or {}
    known = {d["id"] for d in school.get("departments") or []}
    deps = [d for d in dict.fromkeys(departments) if d in known]
    if role == "head" and not deps:
        raise MasarkError("Choose the department of the head.", status_code=422)
    live = [c for c in store.list("school_codes", where=("school", sid)) if c["expires_at"] > now_utc()]
    if len(live) >= MAX_OPEN_CODES:
        raise MasarkError("Too many unused codes. Wait until some of them are used or expire.", status_code=422)
    while True:
        code = "".join(secrets.choice(access._ALPHABET) for _ in range(8))
        doc = {"school": sid, "role": role, "departments": deps if role == "head" else [], "by": by, "expires_at": now_utc() + timedelta(days=CODE_DAYS),
               "created_at": now_utc()}
        if store.create(f"school_codes/{code}", doc):
            return {"code": code, **doc}


def codes(sid: str) -> list[dict]:
    rows = [{"code": c["id"], **{k: c[k] for k in ("role", "departments", "expires_at")}}
            for c in store.list("school_codes", where=("school", sid)) if c["expires_at"] > now_utc()]
    return sorted(rows, key=lambda c: c["expires_at"])


def drop_code(sid: str, code: str) -> None:
    c = store.get(f"school_codes/{code}") if code.isalnum() else None
    if c and c["school"] == sid:
        store.delete(f"school_codes/{code}")


def join(uid: str, code: str, full_name: str = "") -> dict:
    """A teacher, or somebody without a role yet, joins with a code. A student or a parent never does."""
    code = "".join(ch for ch in code.upper() if ch in access._ALPHABET)
    c = store.get(f"school_codes/{code}") if len(code) == 8 else None
    if not c or c["expires_at"] <= now_utc():
        raise NotFoundError("This code is wrong or expired. Ask your school for a new one.")
    check_open(store.get(_s(c["school"])))
    profile = db.get_user(uid) or {}
    role = profile.get("role")
    if role in ("student", "parent") or (profile.get("onboarding_completed") and access.role_of(profile) == "student"):
        raise MasarkError("Use a teacher account, or a new account, to join a school.", status_code=409)
    if role not in ("teacher", "school_admin") and c["role"] != "admin" and not (full_name.strip() or profile.get("full_name")):
        raise MasarkError("Write your name.", status_code=422)
    old = membership(uid)
    if old and old["school"] != c["school"]:
        raise MasarkError("You are in another school. Leave it first.", status_code=409)
    if not old and len(staff(c["school"])) >= MAX_STAFF:
        raise MasarkError("This school is full.", status_code=422)
    if not _take(code):
        raise NotFoundError("This code was just used.")
    if not role:
        db.create_or_update_user(uid, {"role": "school_admin" if c["role"] == "admin" else "teacher",
                                       "full_name": (full_name.strip() or profile.get("full_name") or "")[:80]})
    name = classroom.teacher_name(uid)
    store.set(_st(c["school"], uid), {"school": c["school"], "uid": uid, "name": name, "role": c["role"], "departments": c["departments"],
                                      "subjects": (old or {}).get("subjects") or [], "joined_at": (old or {}).get("joined_at") or now_utc()})
    return store.get(_st(c["school"], uid))


def _take(code: str) -> bool:
    if not store.get(f"school_codes/{code}"):
        return False
    store.delete(f"school_codes/{code}")
    return True


# ----------------------------------------------------------------------------- the administrator
def set_departments(sid: str, wanted: list[dict]) -> dict:
    school = store.get(_s(sid))
    known = {d["id"] for d in school.get("departments") or []}
    out = []
    for d in wanted[:MAX_DEPARTMENTS]:
        name = " ".join(str(d.get("name") or "").split())[:60]
        subjects = [s for s in dict.fromkeys(d.get("subjects") or []) if subject_catalog.get(s)]
        if name:
            out.append({"id": d["id"] if d.get("id") in known else new_id()[:8], "name": name, "subjects": subjects})
    store.set(_s(sid), {"departments": out}, merge=True)
    kept = {d["id"] for d in out}
    for p in staff(sid):
        if set(p.get("departments") or []) - kept:
            store.set(f"school_staff/{p['id']}", {"departments": [d for d in p["departments"] if d in kept]}, merge=True)
    return store.get(_s(sid))


def set_person(sid: str, by: str, uid: str, data: dict) -> dict:
    p = store.get(_st(sid, uid)) if "/" not in uid else None
    if not p:
        raise NotFoundError("Not found")
    changes = {}
    if data.get("role") in ROLES:
        if uid == by and data["role"] != "admin":
            raise MasarkError("Another administrator has to change your own role.", status_code=409)
        changes["role"] = data["role"]
    if data.get("departments") is not None:
        known = {d["id"] for d in store.get(_s(sid)).get("departments") or []}
        changes["departments"] = [d for d in dict.fromkeys(data["departments"]) if d in known]
    if data.get("subjects") is not None:
        changes["subjects"] = [s for s in dict.fromkeys(data["subjects"]) if subject_catalog.get(s)][:10]
    store.set(_st(sid, uid), changes, merge=True)
    _keep_an_admin(sid)
    return store.get(_st(sid, uid))


def _keep_an_admin(sid: str) -> None:
    if not any(p["role"] == "admin" for p in staff(sid)):
        raise MasarkError("A school needs at least one administrator.", status_code=409)


def remove(sid: str, uid: str) -> None:
    """Leaving, or being removed: their classes are their own again, and what they did for the school stays."""
    p = store.get(_st(sid, uid)) if "/" not in uid else None
    if not p:
        raise NotFoundError("Not found")
    if p["role"] == "admin" and sum(x["role"] == "admin" for x in staff(sid)) == 1 and len(staff(sid)) > 1:
        raise MasarkError("Make somebody else an administrator first.", status_code=409)
    for c in store.list("classes", where=("teacher", uid)):
        if c.get("school") == sid:
            link_class(sid, c, False)
    store.delete(_st(sid, uid))
    from app.services import teacher_training
    teacher_training.forget(sid, uid)


# ----------------------------------------------------------------------------- classes
def link_class(sid: str, cls: dict, on: bool) -> dict:
    """The teacher's choice (or the school's, to take a class out). The students are told either way."""
    if bool(cls.get("school")) == on and (not on or cls.get("school") == sid):
        return cls
    if on and cls.get("school") and cls["school"] != sid:
        raise MasarkError("This class belongs to another school.", status_code=409)
    if on:
        check_open(store.get(_s(sid)))
    store.set(f"classes/{cls['id']}", {"school": sid if on else None}, merge=True)
    name = store.get(_s(sid))["name"]
    for m in classroom.members(cls["id"]):
        if on:
            notification_service.tell(m["student"], (f"فصل {cls['name']} بقى تبع {name}", "المدرسة هتشوف نتايجك في المادة دي بس، زي مدرسك بالظبط."),
                                      (f"{cls['name']} is now part of {name}", "The school sees your results in this subject only, like your teacher."), "school")
        else:
            notification_service.tell(m["student"], (f"فصل {cls['name']} مبقاش تبع {name}", "المدرسة مبقتش تشوف نتايجك."),
                                      (f"{cls['name']} left {name}", "The school no longer sees your results."), "school")
    return store.get(f"classes/{cls['id']}")


def school_of_class(cls: dict) -> dict | None:
    return store.get(_s(cls["school"])) if cls.get("school") else None


def name_of(sid: str | None) -> str:
    return (store.get(_s(sid)) or {}).get("name", "") if sid else ""


# ----------------------------------------------------------------------------- the end
def erase(uid: str) -> None:
    m = membership(uid)
    if not m:
        return
    for c in store.list("classes", where=("teacher", uid)):
        if c.get("school"):
            store.set(f"classes/{c['id']}", {"school": None}, merge=True)
    store.delete(_st(m["school"], uid))
    from app.services import teacher_training
    teacher_training.forget(m["school"], uid)
