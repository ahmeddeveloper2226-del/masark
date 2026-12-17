"""
Who may see a student's data.

The rule: nobody but the student, unless the STUDENT gave that person access. The student creates a
one-time code in the app and hands it to a parent or teacher; using it creates a link. The student can
see every link and every visit, and can end a link at any time; from that moment nothing is visible.

  link_codes/{code}                {student, role, scopes, expires_at}   used once, valid 48 h
  links/{student}:{viewer}         {student, viewer, role, scopes, class_subjects, created_at}
  users/{student}/access_log/{id}  who looked at what and when (one line per person + area + hour)

Scopes: progress (subjects, lectures done, overdue) · results (tests, topics, weaknesses) · plan.
`scopes` come from a code and cover every subject. `class_subjects` come from joining a teacher's class
(services/classroom.py): that teacher sees progress + results, and only of those subjects.
NEVER shared, whatever the scope: private notes, AI chats, community activity, phone number, e-mail. (A class teacher
moderates the posts their own students publish to the whole grade in the subject of the class: services/community.py.)
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from app.core.exceptions import MasarkError, NotFoundError
from app.services import firestore_service as db
from app.services.docstore import now_utc, store

ROLES = ("student", "parent", "teacher", "school_admin")
VIEWER_ROLES = ("parent", "teacher")
SCOPES = ("progress", "results", "plan")
CLASS_SCOPES = ("progress", "results")  # what joining a class shares, for the subject of the class
CODE_HOURS = 48
MAX_LINKS = 10
_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L


def role_of(profile: dict | None) -> str:
    r = (profile or {}).get("role")
    return r if r in ROLES else "student"


def choose_role(uid: str, role: str, full_name: str) -> None:
    """A new account picks parent or teacher once. A student account (onboarded in the app) never turns
    into a viewer, and school_admin is never self-assigned."""
    if role not in VIEWER_ROLES:
        raise MasarkError("Choose: parent or teacher.", status_code=422)
    profile = db.get_user(uid) or {}
    if profile.get("onboarding_completed") and role_of(profile) == "student":
        raise MasarkError("This is a student account. Use another e-mail for a parent or teacher account.", status_code=409)
    current = profile.get("role")
    if current and current != role:
        raise MasarkError(f"This is already a {current} account.", status_code=409)
    db.create_or_update_user(uid, {"role": role, "full_name": full_name.strip()[:80]})


# ----------------------------------------------------------------------------- linking
def create_code(student: str, role: str, scopes: list[str]) -> dict:
    if role not in VIEWER_ROLES:
        raise MasarkError("Choose: parent or teacher.", status_code=422)
    scopes = [s for s in SCOPES if s in scopes]
    if not scopes:
        raise MasarkError("Choose at least one thing to share.", status_code=422)
    if len(links_of_student(student)) >= MAX_LINKS:
        raise MasarkError("You've reached the number of people you can share with.", status_code=422)
    for old in store.list("link_codes", where=("student", student)):
        store.delete(f"link_codes/{old['id']}")  # only the newest code works
    expires = now_utc() + timedelta(hours=CODE_HOURS)
    while True:
        code = "".join(secrets.choice(_ALPHABET) for _ in range(8))
        if store.create(f"link_codes/{code}", {"student": student, "role": role, "scopes": scopes, "expires_at": expires}):
            return {"code": code, "role": role, "scopes": scopes, "expires_at": expires}


def use_code(viewer: str, code: str) -> dict:
    role = role_of(db.get_user(viewer))
    if role not in VIEWER_ROLES:
        raise MasarkError("Only parent and teacher accounts can follow a student.", status_code=403)
    code = "".join(c for c in code.upper() if c in _ALPHABET)
    doc = store.get(f"link_codes/{code}") if len(code) == 8 else None
    # one answer for wrong / expired / other-role codes: it must not reveal which codes exist
    bad = MasarkError("This code is wrong or has expired. Ask the student for a new one.", status_code=422)
    if not doc or doc["expires_at"] < now_utc() or doc["role"] != role or doc["student"] == viewer:
        raise bad
    store.delete(f"link_codes/{code}")
    student = doc["student"]
    store.set(f"links/{student}:{viewer}", {
        "student": student, "viewer": viewer, "role": role, "scopes": doc["scopes"], "created_at": now_utc()}, merge=True)
    log(student, viewer, "linked")
    return {"student": student, "scopes": doc["scopes"]}


def set_class_subjects(student: str, teacher: str, subjects: list[str]) -> None:
    """The subjects of this teacher's classes the student is in now. The link ends with the last one, unless the
    student also gave the teacher a code."""
    path = f"links/{student}:{teacher}"
    link = store.get(path)
    if subjects:
        new = {} if link else {"student": student, "viewer": teacher, "role": "teacher", "scopes": [], "created_at": now_utc()}
        store.set(path, {**new, "class_subjects": sorted(set(subjects))}, merge=True)
        if not link:
            log(student, teacher, "linked")
    elif link and link.get("scopes"):
        store.set(path, {"class_subjects": []}, merge=True)
    elif link:
        store.delete(path)
        log(student, teacher, "ended")


def shared(link: dict) -> list[str]:
    """Everything this link opens, for all subjects or for the class's."""
    return [s for s in SCOPES if s in link.get("scopes", []) or (link.get("class_subjects") and s in CLASS_SCOPES)]


def only(link: dict | None, scope: str) -> set[str] | None:
    """The subjects this viewer may see in this area (None = all of them)."""
    return None if link is None or scope in link.get("scopes", []) else set(link.get("class_subjects") or [])


def links_of_student(student: str) -> list[dict]:
    return store.list("links", where=("student", student))


def links_of_viewer(viewer: str) -> list[dict]:
    return store.list("links", where=("viewer", viewer))


def end_link(by: str, other: str) -> None:
    """Either side can end it."""
    for path in (f"links/{by}:{other}", f"links/{other}:{by}"):
        link = store.get(path)
        if link:
            store.delete(path)
            forget_alerts(link["viewer"], link["student"])
            log(link["student"], link["viewer"], "ended", by=by)
            return
    raise NotFoundError("Not found")


def forget_alerts(viewer: str, student: str) -> None:
    """What a parent was told about a student goes with the sharing (services/family.py)."""
    for a in store.list(f"users/{viewer}/alerts", where=("student", student)):
        store.delete(f"users/{viewer}/alerts/{a['id']}")


# ----------------------------------------------------------------------------- checking + the log
def require(viewer: str, student: str, scope: str) -> dict | None:
    """The single gate in front of a student's data. Returns the link (None for the student themself);
    anything not allowed looks exactly like a student who does not exist."""
    if viewer == student:
        return None
    link = store.get(f"links/{student}:{viewer}") if "/" not in student else None
    if not link or scope not in shared(link) or role_of(db.get_user(viewer)) != link.get("role"):
        raise NotFoundError("Student not found")
    log(student, viewer, f"viewed:{scope}")
    return link


def log(student: str, actor: str, action: str, **extra) -> None:
    t = now_utc()
    key = f"{t:%Y%m%d%H}-{actor}-{action.replace(':', '-')}" if action.startswith("viewed") \
        else f"{t:%Y%m%d%H%M%S%f}-{actor}-{action}"
    store.increment(f"users/{student}/access_log/{key}", {"times": 1},
                    extra={"actor": actor, "action": action, "at": t, **extra})


def history(student: str, limit: int = 50) -> list[dict]:
    return store.list(f"users/{student}/access_log", order_by="at", descending=True, limit=limit)


def erase(uid: str) -> None:
    """Account deletion: links in both directions and unused codes (the log is under users/{uid})."""
    for link in links_of_student(uid) + links_of_viewer(uid):
        store.delete(f"links/{link['id']}")
        forget_alerts(link["viewer"], link["student"])
    for c in store.list("link_codes", where=("student", uid)):
        store.delete(f"link_codes/{c['id']}")
