"""
A school asks to use Masark, and the owner of Masark answers.

Anybody can ask, without an account. Nothing happens until the owner has called the school and approved it: a school's
administrators see the results of many students, so somebody pretending to be a school must never get in alone.

  school_requests/{id}   school, city, person, job, phone, note, status: new | refused, created_at, decided_at
  schools/{sid}          + city, contact {person, job, phone} (from the request), paused

An approved request becomes a school and is deleted. A refused one is deleted after 30 days, an unanswered one after 90.
The owner is whoever signs in with one of OWNER_EMAILS (backend/.env), and the e-mail has to be verified.
"""
from __future__ import annotations

import re
from datetime import timedelta

import structlog

from app.core.config import get_settings
from app.core.exceptions import MasarkError, NotFoundError
from app.core.security import CurrentUser
from app.services import classroom, notification_service, schools
from app.services.docstore import new_id, now_utc, store

log = structlog.get_logger()

MAX_OPEN, MAX_PER_PHONE = 200, 3
REFUSED_DAYS, OPEN_DAYS = 30, 90
LIMITS = {"school": 80, "city": 60, "person": 80, "job": 60, "note": 500}


def _r(rid: str) -> str:
    return f"school_requests/{rid}"


def is_owner(user: CurrentUser) -> bool:
    mine = {e.strip().lower() for e in get_settings().OWNER_EMAILS.split(",") if e.strip()}
    return bool(user.email_verified and user.email and user.email.lower() in mine)


# ----------------------------------------------------------------------------- the school asks
def phone_of(text: str) -> str:
    """Digits as people type them (also ٠١٢ and spaces) -> "01012345678" or "+20..."."""
    digits = "".join(str(int(c)) for c in text if c.isdecimal())
    if not 7 <= len(digits) <= 15 or re.search(r"[^\d\s()+./-]", text):
        raise MasarkError("Write a correct phone number.", status_code=422)
    return ("+" if text.strip().startswith("+") else "") + digits


def ask(data: dict) -> dict | None:
    """-> the request, or None when the same phone already has enough of them waiting."""
    doc = {k: " ".join(str(data.get(k) or "").split())[:n] for k, n in LIMITS.items()}
    if any(len(doc[k]) < 2 for k in ("school", "city", "person", "job")) or len(doc["school"]) < 3:
        raise MasarkError("Fill in every field.", status_code=422)
    doc["phone"] = phone_of(str(data.get("phone") or ""))
    waiting = store.list("school_requests", where=("status", "new"))
    if sum(r["phone"] == doc["phone"] for r in waiting) >= MAX_PER_PHONE:
        return None
    if len(waiting) >= MAX_OPEN:
        raise MasarkError("Too many requests right now. Try again tomorrow.", status_code=429)
    rid = new_id()
    store.set(_r(rid), {**doc, "status": "new", "created_at": now_utc(), "decided_at": None})
    return store.get(_r(rid))


def tell_owner(req: dict) -> None:
    """On the owner's phone, if they use the app with the same e-mail. The page shows the request either way."""
    from firebase_admin import auth as fb_auth
    for email in filter(None, (e.strip() for e in get_settings().OWNER_EMAILS.split(","))):
        try:
            uid = fb_auth.get_user_by_email(email).uid
        except Exception:  # noqa: BLE001 - no such account
            log.warning("school_request.owner_unknown")
            continue
        notification_service.tell(uid, ("مدرسة عايزة تنضم لمسارك", f"{req['school']}، {req['city']}. افتح رابط الموافقة على المدارس."),
                                  ("A school wants to join Masark", f"{req['school']}, {req['city']}. Open your link for approving schools."), "school", route="/")


# ----------------------------------------------------------------------------- the owner answers
def listing() -> dict:
    rows = sorted(store.list("school_requests"), key=lambda r: r["created_at"], reverse=True)
    return {"waiting": [r for r in rows if r["status"] == "new"], "refused": [r for r in rows if r["status"] == "refused"],
            "schools": sorted((_school(s) for s in store.list("schools")), key=lambda s: s["created_at"], reverse=True)}


def _school(s: dict) -> dict:
    people = schools.staff(s["id"])
    classes = schools.classes(s["id"])
    return {"id": s["id"], "name": s["name"], "city": s.get("city") or "", "contact": s.get("contact"), "paused": bool(s.get("paused")),
            "created_at": s["created_at"], "admins": sum(p["role"] == "admin" for p in people), "staff": len(people), "classes": len(classes),
            "students": len({m["student"] for c in classes for m in classroom.members(c["id"])}), "code": _owner_code(s["id"])}


def _owner_code(sid: str) -> dict | None:
    """The newest unused administrator's code the owner made. Codes the school makes itself are its own business."""
    live = [c for c in store.list("school_codes", where=("school", sid)) if c["by"] == "masark" and c["role"] == "admin" and c["expires_at"] > now_utc()]
    last = max(live, key=lambda c: c["expires_at"], default=None)
    return last and {"code": last["id"], "expires_at": last["expires_at"]}


def _request(rid: str) -> dict:
    r = store.get(_r(rid)) if rid.isalnum() else None
    if not r:
        raise NotFoundError("This request was already answered.")
    return r


def approve(rid: str) -> dict:
    """The school of a request always gets the same id, so pressing twice, or again after a failure, never makes two."""
    r = _request(rid)
    sid = "sch_" + rid[:12]
    if not store.get(f"schools/{sid}"):
        schools.create(r["school"], sid=sid, city=r["city"], contact={k: r[k] for k in ("person", "job", "phone")})
    store.delete(_r(rid))
    return _school(store.get(f"schools/{sid}"))


def refuse(rid: str) -> None:
    _request(rid)
    store.set(_r(rid), {"status": "refused", "decided_at": now_utc()}, merge=True)


def add(name: str, city: str) -> dict:
    """A school the owner knows already: no request needed."""
    school, _ = schools.create(name, city=" ".join(city.split())[:60])
    return _school(school)


def _known(sid: str) -> dict:
    s = store.get(f"schools/{sid}") if "/" not in sid else None
    if not s:
        raise NotFoundError("School not found")
    return s


def new_admin_code(sid: str) -> dict:
    """The one before stops working: a code sent to the wrong person can be taken back."""
    if _known(sid).get("paused"):
        raise MasarkError("This school is paused.", status_code=409)
    old = [c["id"] for c in store.list("school_codes", where=("school", sid)) if c["by"] == "masark"]
    schools.new_code(sid, "admin", [], by="masark")
    for code in old:
        store.delete(f"school_codes/{code}")
    return _school(_known(sid))


def pause(sid: str, on: bool) -> dict:
    """Paused: nobody sees the school's pages or joins it. Teachers and students go on with their classes as before."""
    _known(sid)
    store.set(f"schools/{sid}", {"paused": on}, merge=True)
    return _school(_known(sid))


def tick() -> None:
    now = now_utc()
    for r in store.list("school_requests"):
        if (r["status"] == "refused" and r["decided_at"] < now - timedelta(days=REFUSED_DAYS)) or r["created_at"] < now - timedelta(days=OPEN_DAYS):
            store.delete(_r(r["id"]))
