"""
Phase 3, the parent: the app's parent side and the dashboard use the same addresses.

  GET  /family                        my children (how each one goes now) + what is new + my alert settings
  GET  /family/{student}              one child: state, unfinished, upcoming, 8 weeks, did the training help
  GET  /family/{student}/report       ?period=week|month&on=<any day in it>&subject=<slug>
  POST /family/alerts/seen
  PUT  /family/settings               {missed, changes, reports}: which alerts ring the phone

Details of a child's results, plan and homework come from /students/{student}/... like for every viewer.
A child who shared only some areas: the others are null.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from app.core.exceptions import MasarkError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import access, family
from app.services import firestore_service as db

router = APIRouter(prefix="/family", tags=["family"])


def _parent(uid: str) -> dict:
    me = db.get_user(uid) or {}
    if access.role_of(me) != "parent":
        raise MasarkError("Only parent accounts follow children here.", status_code=403)
    return me


def _open(uid: str, student: str) -> dict:
    """The link, after the same gate (and log) as every other look at a student."""
    link = None
    for scope in access.SCOPES:
        if scope == "plan" and link:
            break  # the plan has its own address; it only counts here for a parent who was given nothing else
        try:
            link = access.require(uid, student, scope)
        except NotFoundError:
            continue
    if not link:
        raise NotFoundError("Student not found")
    return link


@router.get("")
@limiter.limit("30/minute")
def home(request: Request, user: CurrentUser = Depends(get_current_user)):
    me = _parent(user.uid)
    lang = me.get("language", "ar")

    def card(link: dict) -> dict | None:
        try:
            return family.card(family.Child(_open(user.uid, link["student"]), lang))
        except NotFoundError:  # ended this very moment
            return None
    links = access.links_of_viewer(user.uid)
    with ThreadPoolExecutor(max_workers=4) as pool:
        children = [c for c in pool.map(card, links) if c]
    names = {c["uid"]: c["name"] for c in children}
    news = [{**{k: a[k] for k in ("id", "student", "kind", "tone", "text", "seen", "at", "report")}, "name": names[a["student"]]}
            for a in family.alerts(user.uid) if a["student"] in names]
    rank = {"attention": 0, "watch": 1, "good": 2, "new": 3}
    return {"name": me.get("full_name") or "", "children": sorted(children, key=lambda c: (rank[c["state"]], c["name"])),
            "alerts": news, "unseen": sum(not a["seen"] for a in news), "settings": family.settings(me)}


class SettingsBody(BaseModel):
    missed: bool | None = None
    changes: bool | None = None
    reports: bool | None = None


@router.put("/settings")
@limiter.limit("30/minute")
def settings(body: SettingsBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return family.save_settings(user.uid, body.model_dump())


@router.post("/alerts/seen")
@limiter.limit("30/minute")
def seen(request: Request, user: CurrentUser = Depends(get_current_user)):
    _parent(user.uid)
    family.seen(user.uid)
    return {"detail": "ok"}


@router.get("/{student}")
@limiter.limit("60/minute")
def one_child(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    me = _parent(user.uid)
    return family.overview(family.Child(_open(user.uid, student), me.get("language", "ar")))


@router.get("/{student}/report")
@limiter.limit("60/minute")
def report(student: str, request: Request, period: Literal["week", "month"] = "week", on: date | None = None,
           subject: str | None = Query(default=None, max_length=80), user: CurrentUser = Depends(get_current_user)):
    me = _parent(user.uid)
    c = family.Child(_open(user.uid, student), me.get("language", "ar"), subject)
    return family.report(c, period, on or c.today)
