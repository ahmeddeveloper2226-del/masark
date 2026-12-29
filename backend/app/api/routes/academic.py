"""
The academic record and who may see it.

  Topics
    GET    /curriculum/{subject}?text=            the subject's topic tree (+ suggestions for a lesson name)
    POST   /curriculum/{subject}/topics           {name} a topic of my own

  A student's record. {student} = "me", or a student who gave me access
    GET    /students/{student}/progress           subjects, lectures done, overdue        (scope progress)
    GET    /students/{student}/academic           level per subject, weaknesses, results  (scope results)
    GET    /students/{student}/timeline           results + how weaknesses developed      (scope results)
    GET    /students/{student}/plan               this week's plan                        (scope plan)
    GET    /students/{student}/report             ?period=week|month&on=&subject=         (what is shared of progress + results)

  Access
    POST   /me/role                               {role: parent | teacher, full_name}  (new accounts only)
    POST   /me/access/code                        {role, scopes} one-time code for a parent / teacher
    GET    /me/access                             who can see my data + the visits
    DELETE /me/access/{uid}                       stop sharing (or stop following)
    POST   /links                                 {code} a parent / teacher uses a code
    GET    /links                                 the students I follow
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.core.exceptions import MasarkError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import academic, access, catch_up, classroom, curriculum, family, homework, points, subject_catalog
from app.services import firestore_service as db
from app.services.progress_service import _week_bounds, compute_overall_progress
from app.services.schedule_service import today_in_tz

router = APIRouter(tags=["academic"])


def _lang(uid: str) -> str:
    return (db.get_user(uid) or {}).get("language", "ar")


def _open(user: CurrentUser, student: str, scope: str) -> tuple[str, dict, date, str, dict | None]:
    """Check access -> (student uid, their profile, their today, the VIEWER's language, the link)."""
    sid = user.uid if student == "me" else student
    link = access.require(user.uid, sid, scope)
    profile = db.get_user(sid) or {}
    return sid, profile, today_in_tz(profile.get("timezone")), _lang(user.uid), link


# ----------------------------------------------------------------------------- topics
class TopicBody(BaseModel):
    name: str = Field(min_length=2, max_length=80)


def _known_subject(uid: str, slug: str) -> None:
    if not subject_catalog.get(slug) and not any(e.get("subject_slug") == slug for e in db.list_enrollments(uid)):
        raise NotFoundError("Subject not found")


@router.get("/curriculum/{subject}")
@limiter.limit("60/minute")
def topic_tree(subject: str, request: Request, text: str = Query(default="", max_length=120), grade: str | None = Query(default=None, max_length=30),
               user: CurrentUser = Depends(get_current_user)):
    _known_subject(user.uid, subject)
    grade = grade or points.grade_key(db.get_user(user.uid) or {})  # a teacher asks for the year of the class
    return {"subject_slug": subject, "units": curriculum.tree_for(user.uid, subject, _lang(user.uid), grade),
            "suggested": curriculum.suggest(subject, text, grade=grade) if text.strip() else [],
            "max_per_lecture": curriculum.MAX_TOPICS_PER_LECTURE}


@router.post("/curriculum/{subject}/topics", status_code=201)
@limiter.limit("20/minute")
def add_topic(subject: str, body: TopicBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    _known_subject(user.uid, subject)
    if len(curriculum.custom_for(user.uid, subject)) >= 60:
        raise MasarkError("That's a lot of topics for one subject.", status_code=422)
    return curriculum.add_custom(user.uid, subject, body.name)


# ----------------------------------------------------------------------------- the record
@router.get("/students/{student}/progress")
@limiter.limit("60/minute")
def student_progress(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid, profile, today, lang, link = _open(user, student, "progress")
    only = access.only(link, "progress")
    if only is None:
        behind = catch_up.status(sid, today)
    else:  # a class teacher: what is late in their own subject
        late = [date.fromisoformat(i["due"]) for i in homework.overview(sid, today, lang, only=only)["open"] if i["late"]]
        behind = {"behind": len(late) >= 3, "overdue_items": len(late), "overdue_minutes": 0,
                  "oldest_days": (today - min(late)).days if late else 0}
    return {"name": points.public_name(profile), "grade": points.grade_key(profile),
            "progress": compute_overall_progress(sid, only), "behind": behind}


@router.get("/students/{student}/academic")
@limiter.limit("60/minute")
def student_academic(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid, _, _, lang, link = _open(user, student, "results")
    return academic.profile(sid, lang, answers=link is None or link["role"] == "teacher", only=access.only(link, "results"))


@router.get("/students/{student}/timeline")
@limiter.limit("60/minute")
def student_timeline(student: str, request: Request, limit: int = Query(default=40, ge=1, le=100),
                     user: CurrentUser = Depends(get_current_user)):
    sid = user.uid if student == "me" else student
    link = access.require(user.uid, sid, "results")
    return academic.timeline(sid, _lang(user.uid), limit, lectures=link is None or "progress" in access.shared(link),
                             only=access.only(link, "results"))


@router.get("/students/{student}/plan")
@limiter.limit("60/minute")
def student_plan(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid, _, today, _, _ = _open(user, student, "plan")
    start, end = _week_bounds(today)
    plan = db.get_study_plan(sid, start.isoformat())
    keep = ("id", "day", "subject_slug", "subject_name", "lecture_title", "kind", "estimated_minutes", "is_done", "reason", "topic_id")
    return {"week_start": start.isoformat(), "week_end": end.isoformat(), "today": today.isoformat(),
            "has_plan": bool(plan), "tasks": [{k: t.get(k) for k in keep} for t in (plan or {}).get("tasks", [])]}


@router.get("/students/{student}/report")
@limiter.limit("60/minute")
def student_report(student: str, request: Request, period: Literal["week", "month"] = "week", on: date | None = None,
                   subject: str | None = Query(default=None, max_length=80), user: CurrentUser = Depends(get_current_user)):
    """The same report for everybody who may read it: the student, a parent, a class teacher (their subject)."""
    sid = user.uid if student == "me" else student
    if sid == user.uid:
        link = family.myself(sid)
    else:
        link = access.require(user.uid, sid, "results")
        if "progress" in access.shared(link):
            access.log(sid, user.uid, "viewed:progress")
    c = family.Child(link, _lang(user.uid), subject)
    return family.report(c, period, on or c.today)


# ----------------------------------------------------------------------------- access
class RoleBody(BaseModel):
    role: Literal["parent", "teacher"]
    full_name: str = Field(min_length=2, max_length=80)


class CodeBody(BaseModel):
    role: Literal["parent", "teacher"]
    scopes: list[Literal["progress", "results", "plan"]] = Field(default=["progress", "results", "plan"], min_length=1)


class UseCodeBody(BaseModel):
    code: str = Field(min_length=8, max_length=20)


def _viewer_name(uid: str) -> str:
    return str((db.get_user(uid) or {}).get("full_name") or "") or "—"


@router.post("/me/role")
@limiter.limit("10/minute")
def choose_role(body: RoleBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    access.choose_role(user.uid, body.role, body.full_name)
    return {"role": body.role}


@router.post("/me/access/code", status_code=201)
@limiter.limit("10/minute")
def make_code(body: CodeBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    profile = db.get_user(user.uid) or {}
    if access.role_of(profile) != "student" or not profile.get("onboarding_completed"):
        raise MasarkError("Only student accounts share their data.", status_code=403)
    return access.create_code(user.uid, body.role, body.scopes)


@router.get("/me/access")
@limiter.limit("60/minute")
def my_access(request: Request, user: CurrentUser = Depends(get_current_user)):
    links = access.links_of_student(user.uid)
    names = {l["viewer"]: _viewer_name(l["viewer"]) for l in links}
    visits = access.history(user.uid)
    return {
        "people": [{"uid": l["viewer"], "name": names[l["viewer"]], "role": l["role"], "scopes": access.shared(l),
                    "subjects": sorted(access.only(l, "results") or []),
                    "since": l["created_at"]} for l in links],
        "visits": [{"name": names.get(v["actor"]) or _viewer_name(v["actor"]), "action": v["action"], "at": v["at"],
                    "times": v.get("times", 1)} for v in visits],
    }


@router.delete("/me/access/{other_uid}")
@limiter.limit("20/minute")
def stop_access(other_uid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    in_class = classroom.part(user.uid, other_uid)  # leaving the person is leaving their classes
    try:
        access.end_link(user.uid, other_uid)
    except NotFoundError:
        if not in_class:
            raise
    return {"detail": "ended"}


@router.post("/links", status_code=201)
@limiter.limit("6/minute")
def use_code(body: UseCodeBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return access.use_code(user.uid, body.code)


@router.get("/links")
@limiter.limit("60/minute")
def my_students(request: Request, user: CurrentUser = Depends(get_current_user)):
    out = []
    for l in access.links_of_viewer(user.uid):
        p = db.get_user(l["student"]) or {}
        out.append({"uid": l["student"], "name": points.public_name(p), "photo_url": p.get("photo_url"),
                    "grade": points.grade_key(p), "scopes": access.shared(l),
                    "subjects": sorted(access.only(l, "results") or []), "since": l["created_at"]})
    return sorted(out, key=lambda s: s["name"])
