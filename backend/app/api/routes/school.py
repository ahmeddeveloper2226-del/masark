"""
The school platform (services/schools.py, school_insights.py, school_actions.py, teacher_training.py), on the dashboard.

  GET    /school/me                         my school and my role, or 404
  POST   /school/join                       {code, full_name}          POST /school/leave
  GET    /school/overview?period=&on=       the school's numbers (administrators and heads)
  GET    /school/students                   GET /school/classes/{cid}: one class, as its teacher sees it
  DELETE /school/classes/{cid}              take a class out of the school (administrators)
  GET    /school/staff                      people, departments, codes
  POST   /school/codes                      {role, departments}        DELETE /school/codes/{code}
  PUT    /school/departments                PATCH, DELETE /school/staff/{uid}
  GET    /school/subjects/{slug}/topics     for the forms
  GET    /school/actions                    POST: an AI session for students;  POST /school/actions/draft {text}: in your own words
  GET    /school/actions/{id}               the report;  DELETE: cancel
  GET    /school/trainings                  POST: AI training for teachers;  GET, DELETE /school/trainings/{id}
  GET    /school/needs                      where a teacher's students struggle more than the rest of the school

  PUT    /teacher/classes/{cid}/school      {on}: this class belongs to my school, or not
  GET    /teacher/trainings                 GET /teacher/trainings/{id} opens it;  POST .../ask {text}
         /teacher/trainings/{id}/step       {do, ...}: what the teacher does in this stage (teacher_paths/);  .../speech (file) -> its words;  .../visual {text}
"""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import AwareDatetime, BaseModel, Field

from app.api.routes.teacher import Teacher, teacher
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import (
    class_insights, classroom, curriculum, school_actions, school_insights, schools, speech, subject_catalog, teacher_training,
)
from app.services import firestore_service as db
from app.services.schedule_service import today_in_tz

router = APIRouter(tags=["school"])


def _lang(uid: str) -> str:
    return (db.get_user(uid) or {}).get("language", "ar")


def anybody(user: CurrentUser = Depends(get_current_user)) -> dict:
    return schools.me(user.uid)


def member(m: dict = Depends(anybody)) -> dict:
    schools.check_open(m["school_doc"])
    return m


def leader(m: dict = Depends(member)) -> dict:
    if m["role"] == "teacher":
        raise schools.MasarkError("Your role in the school does not allow this.", status_code=403)
    return m


def admin(m: dict = Depends(member)) -> dict:
    if m["role"] != "admin":
        raise schools.MasarkError("Only the school's administrators can do this.", status_code=403)
    return m


def _me_out(m: dict) -> dict:
    s = m["school_doc"]
    return {"school": m["school"], "name": s["name"], "role": m["role"], "paused": bool(s.get("paused")), "departments": m.get("departments") or [], "subjects": m.get("subjects") or [],
            "school_departments": s.get("departments") or [],
            "can_see": None if schools.subjects_of(m) is None else sorted(schools.subjects_of(m) or [])}


@router.get("/school/me")
@limiter.limit("60/minute")
def me(request: Request, m: dict = Depends(anybody)):
    return _me_out(m)


class JoinBody(BaseModel):
    code: str = Field(min_length=6, max_length=20)
    full_name: str = Field("", max_length=80)


@router.post("/school/join")
@limiter.limit("10/minute")
def join(body: JoinBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    schools.join(user.uid, body.code, body.full_name)
    return _me_out(schools.me(user.uid))


@router.post("/school/leave")
@limiter.limit("10/minute")
def leave(request: Request, m: dict = Depends(anybody)):
    schools.remove(m["school"], m["uid"])
    return {"detail": "left"}


# ----------------------------------------------------------------------------- seeing
@router.get("/school/overview")
@limiter.limit("30/minute")
def overview(request: Request, period: Literal["week", "month", "term"] = "month", on: date | None = None, m: dict = Depends(leader)):
    profile = db.get_user(m["uid"]) or {}
    today = today_in_tz(profile.get("timezone"))
    return school_insights.overview(m, period, on or today, today, profile.get("language", "ar"))


@router.get("/school/students")
@limiter.limit("30/minute")
def students(request: Request, m: dict = Depends(leader)):
    return school_insights.students(m, _lang(m["uid"]))


@router.get("/school/classes/{cid}")
@limiter.limit("60/minute")
def one_class(cid: str, request: Request, m: dict = Depends(leader)):
    cls = schools.class_of(m, cid)
    profile = db.get_user(m["uid"]) or {}
    return {"id": cid, "name": cls["name"], "teacher": classroom.teacher_name(cls["teacher"]), "subject_slug": cls["subject_slug"], "grade": cls.get("grade"),
            "overview": class_insights.overview(cls, today_in_tz(profile.get("timezone")), profile.get("language", "ar"))}


@router.delete("/school/classes/{cid}")
@limiter.limit("20/minute")
def take_out(cid: str, request: Request, m: dict = Depends(admin)):
    schools.link_class(m["school"], schools.class_of(m, cid), False)
    school_insights.forget(m["school"])
    return {"detail": "removed"}


@router.get("/school/subjects/{slug}/topics")
@limiter.limit("60/minute")
def topics(slug: str, request: Request, grade: str = Query(default="all", max_length=30), m: dict = Depends(leader)):
    if not subject_catalog.get(slug):
        raise schools.NotFoundError("Not found")
    return curriculum.tree_for(m["uid"], slug, _lang(m["uid"]), grade)


# ----------------------------------------------------------------------------- people
@router.get("/school/staff")
@limiter.limit("60/minute")
def staff(request: Request, m: dict = Depends(leader)):
    only = schools.subjects_of(m)
    people = schools.staff(m["school"])
    mine = {}
    for c in schools.classes(m["school"]):
        mine.setdefault(c["teacher"], []).append({"id": c["id"], "name": c["name"], "subject_slug": c["subject_slug"], "grade": c.get("grade") or "", "students": len(classroom.members(c["id"]))})
    return {"departments": m["school_doc"].get("departments") or [], "codes": schools.codes(m["school"]) if m["role"] == "admin" else [],
            "staff": [{**{k: p.get(k) for k in ("uid", "name", "role", "departments", "subjects", "joined_at")},
                       "classes": [c for c in mine.get(p["uid"], []) if only is None or c["subject_slug"] in only]} for p in people]}


class CodeBody(BaseModel):
    role: Literal["admin", "head", "teacher"]
    departments: list[str] = Field(default_factory=list, max_length=schools.MAX_DEPARTMENTS)


@router.post("/school/codes", status_code=201)
@limiter.limit("20/minute")
def new_code(body: CodeBody, request: Request, m: dict = Depends(admin)):
    c = schools.new_code(m["school"], body.role, body.departments, m["uid"])
    return {k: c[k] for k in ("code", "role", "departments", "expires_at")}


@router.delete("/school/codes/{code}")
@limiter.limit("30/minute")
def drop_code(code: str, request: Request, m: dict = Depends(admin)):
    schools.drop_code(m["school"], code)
    return {"detail": "deleted"}


class Department(BaseModel):
    id: str | None = Field(None, max_length=20)
    name: str = Field(min_length=1, max_length=60)
    subjects: list[str] = Field(default_factory=list, max_length=20)


@router.put("/school/departments")
@limiter.limit("20/minute")
def departments(body: list[Department], request: Request, m: dict = Depends(admin)):
    return schools.set_departments(m["school"], [d.model_dump() for d in body[: schools.MAX_DEPARTMENTS]])["departments"]


class PersonBody(BaseModel):
    role: Literal["admin", "head", "teacher"] | None = None
    departments: list[str] | None = Field(None, max_length=schools.MAX_DEPARTMENTS)
    subjects: list[str] | None = Field(None, max_length=10)


@router.patch("/school/staff/{uid}")
@limiter.limit("30/minute")
def set_person(uid: str, body: PersonBody, request: Request, m: dict = Depends(admin)):
    p = schools.set_person(m["school"], m["uid"], uid, body.model_dump())
    school_insights.forget(m["school"])
    return {k: p.get(k) for k in ("uid", "name", "role", "departments", "subjects")}


@router.delete("/school/staff/{uid}")
@limiter.limit("20/minute")
def remove_person(uid: str, request: Request, m: dict = Depends(admin)):
    schools.remove(m["school"], uid)
    school_insights.forget(m["school"])
    return {"detail": "removed"}


# ----------------------------------------------------------------------------- acting
class ActionBody(BaseModel):
    title: str = Field("", max_length=120)
    subject_slug: str = Field(min_length=1, max_length=40)
    topic_id: str = Field(min_length=1, max_length=120)
    type: Literal["explain", "practice", "test"]
    objective: str = Field("", max_length=500)
    mode: Literal["classes", "students", "weak"] = "classes"
    classes: list[str] = Field(default_factory=list, max_length=100)
    students: list[dict] = Field(default_factory=list, max_length=500)
    starts_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    from_text: str = Field("", max_length=1500)


@router.get("/school/actions")
@limiter.limit("60/minute")
def actions(request: Request, m: dict = Depends(leader)):
    return school_actions.listing(m, _lang(m["uid"]))


@router.post("/school/actions", status_code=201)
@limiter.limit("20/minute")
def act(body: ActionBody, request: Request, m: dict = Depends(leader)):
    students_ = [{"class_id": str(s.get("class_id")), "student": str(s.get("student"))} for s in body.students]
    a = school_actions.create(m, {**body.model_dump(), "students": students_})
    return school_actions.brief(a, _lang(m["uid"]))


class DraftBody(BaseModel):
    text: str = Field(min_length=5, max_length=1500)


@router.post("/school/actions/draft")
@limiter.limit("10/minute")
def draft(body: DraftBody, request: Request, m: dict = Depends(leader)):
    return school_actions.draft(m, body.text, _lang(m["uid"]))


@router.get("/school/actions/{aid}")
@limiter.limit("60/minute")
def action_report(aid: str, request: Request, m: dict = Depends(leader)):
    return school_actions.report(m, aid, _lang(m["uid"]))


@router.delete("/school/actions/{aid}")
@limiter.limit("20/minute")
def cancel(aid: str, request: Request, m: dict = Depends(leader)):
    school_actions.cancel(m, aid)
    return {"detail": "cancelled"}


class TrainingBody(BaseModel):
    title: str = Field("", max_length=120)
    subject_slug: str = Field(min_length=1, max_length=40)
    path: Literal["skill", "learn"] = "skill"             # they know the lesson / they do not know it yet (teacher_paths/)
    topic_id: str | None = Field(None, max_length=120)
    topics: list[str] = Field(default_factory=list, max_length=60)   # learn: the lessons
    focus: str = Field("", max_length=200)
    objective: str = Field("", max_length=500)
    teachers: list[str] = Field(min_length=1, max_length=schools.MAX_STAFF)
    starts_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    from_text: str = Field("", max_length=1500)


@router.get("/school/trainings")
@limiter.limit("60/minute")
def trainings(request: Request, m: dict = Depends(leader)):
    return teacher_training.listing(m, _lang(m["uid"]))


@router.post("/school/trainings", status_code=201)
@limiter.limit("20/minute")
def train(body: TrainingBody, request: Request, m: dict = Depends(leader)):
    return teacher_training.brief(teacher_training.create(m, body.model_dump()), _lang(m["uid"]))


@router.get("/school/trainings/{tid}")
@limiter.limit("60/minute")
def training_report(tid: str, request: Request, m: dict = Depends(leader)):
    return teacher_training.report(m, tid, _lang(m["uid"]))


@router.delete("/school/trainings/{tid}")
@limiter.limit("20/minute")
def delete_training(tid: str, request: Request, m: dict = Depends(leader)):
    teacher_training.delete(m, tid)
    return {"detail": "deleted"}


@router.get("/school/needs")
@limiter.limit("20/minute")
def needs(request: Request, m: dict = Depends(leader), days: int = Query(90, ge=14, le=365)):
    return teacher_training.needs(m, _lang(m["uid"]), days)


# ----------------------------------------------------------------------------- the teacher
class LinkBody(BaseModel):
    on: bool


@router.put("/teacher/classes/{cid}/school")
@limiter.limit("20/minute")
def link(cid: str, body: LinkBody, request: Request, user: Teacher = Depends(teacher)):
    cls = classroom.get_class(user.uid, cid)
    m = schools.membership(user.uid)
    if not m:
        raise schools.NotFoundError("You are not in a school.")
    out = schools.link_class(m["school"], cls, body.on)
    school_insights.forget(m["school"])
    return {"id": cid, "school": schools.name_of(out.get("school"))}


@router.get("/teacher/trainings")
@limiter.limit("60/minute")
def my_trainings(request: Request, user: CurrentUser = Depends(get_current_user)):
    return teacher_training.mine(user.uid, _lang(user.uid))


@router.get("/teacher/trainings/{tid}")
@limiter.limit("30/minute")
def open_training(tid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return teacher_training.open_(user.uid, tid, _lang(user.uid))


class AskBody(BaseModel):
    text: str = Field(min_length=2, max_length=1200)


@router.post("/teacher/trainings/{tid}/ask")
@limiter.limit("10/minute")
def ask(tid: str, body: AskBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return teacher_training.ask(user.uid, tid, body.text)


class MapRow(BaseModel):
    goal: str = Field("", max_length=600)
    ideas: str = Field("", max_length=600)
    needs: str = Field("", max_length=600)
    hard: str = Field("", max_length=600)
    on: list[int] = Field(default_factory=list, max_length=20)


class StepBody(BaseModel):
    do: Literal["prepare", "next", "teach", "skill", "compare", "section", "map", "task", "test", "design", "say", "end", "again", "redo"]
    text: str = Field("", max_length=20000)
    texts: list[Annotated[str, Field(max_length=3000)]] = Field(default_factory=list, max_length=10)
    seconds: float = Field(0, ge=0, le=3600)      # how long the recording was; 0 = typed
    key: str | None = Field(None, max_length=30)
    index: int | None = Field(None, ge=0, le=20)
    map: list[MapRow] = Field(default_factory=list, max_length=20)


@router.post("/teacher/trainings/{tid}/step")
@limiter.limit("20/minute")
def training_step(tid: str, body: StepBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return teacher_training.step(user.uid, tid, body.do, body.model_dump(exclude={"do"}))


@router.post("/teacher/trainings/{tid}/speech")
@limiter.limit("12/minute")
async def training_speech(tid: str, request: Request, file: UploadFile = File(...), user: CurrentUser = Depends(get_current_user)):
    data = await file.read(speech.MAX_BYTES + 1)
    return await run_in_threadpool(teacher_training.listen, user.uid, tid, data, file.filename or "")


class DrawBody(BaseModel):
    text: str = Field(min_length=1, max_length=12000)


@router.post("/teacher/trainings/{tid}/visual")
@limiter.limit("30/minute")
def training_visual(tid: str, body: DrawBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return teacher_training.draw(user.uid, tid, body.text)
