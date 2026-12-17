"""
Phase 2, the teacher's side (the web dashboard). Every path checks that the class / work / session is this teacher's.

  GET    /teacher                                  my Teacher ID and classes
  POST   /teacher/classes                          PATCH, DELETE /teacher/classes/{cid}
  GET    /teacher/classes/{cid}                    members, groups, lectures
  GET    /teacher/classes/{cid}/overview           analytics (?fresh=true recomputes)
  GET    /teacher/classes/{cid}/report             ?period=week|month&on=  the whole class in one week or month
  PUT    /teacher/classes/{cid}/members/{uid}      {group}             DELETE takes the student out
  POST   /teacher/classes/{cid}/lectures           PUT, DELETE .../lectures/{lid}
  GET    /teacher/classes/{cid}/community          what my students posted in this subject, and who helps the others
  POST   /teacher/classes/{cid}/community/{pid}    {action: pick | unpick | correct | hide | restore, text, comment_id}
  GET    /teacher/classes/{cid}/ranking            ?by=progress|community&period=week|month|all
  GET    /teacher/classes/{cid}/messages           POST {text, group}  to the class or a group
  GET    /teacher/messages/{uid}                   POST {text}         with one student

  GET    /teacher/classes/{cid}/work               POST {kind, title}
  GET    /teacher/work/{id}                        PUT (edit), DELETE, POST .../send
  POST   /teacher/classes/{cid}/questions          the AI writes questions (nothing is saved)
  POST   /teacher/work/{id}/answers                the AI fills in missing answers (nothing is saved)
  POST   /teacher/work/{id}/photos                 a photographed paper or answer key -> into the draft
  POST   /teacher/work/{id}/files                  a PDF or photo to send with the questions, or as the homework itself;  DELETE .../{fid}
  GET    /teacher/work/{id}/results                who handed in what, question by question
  GET    /teacher/work/{id}/students/{uid}         one answer sheet;   PUT approves it;  POST .../reopen
  GET    /teacher/work/{id}/students/{uid}/photos/{n}
  POST   /teacher/work/{id}/approve-all            return everything the AI was sure about

  POST   /teacher/classes/{cid}/topics             {text}: a topic in the teacher's own words -> one of the list, or a new one
  POST   /teacher/classes/{cid}/book-page          a photographed page of their book -> notes a session follows
  GET    /teacher/classes/{cid}/sessions           POST: an AI session;  GET, DELETE /teacher/sessions/{id}
  GET    /teacher/classes/{cid}/members/{uid}/report    the numbers;  POST /reports  saves and shares it
  DELETE /teacher/reports/{id}
"""
from datetime import date
from typing import Literal, NamedTuple

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import AwareDatetime, BaseModel, Field, field_validator

from app.core.exceptions import MasarkError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.models.subject import _clean_days
from app.services import (
    academic, ai_tasks, class_insights, class_messages, class_period, class_reports, class_work, classroom, community, curriculum, egyptian_books,
    file_store, papers, schools, points, subject_catalog, topic_finder,
)
from app.services import firestore_service as db
from app.services.docstore import store
from app.services.schedule_service import today_in_tz

router = APIRouter(prefix="/teacher", tags=["teacher"])


class Teacher(NamedTuple):
    uid: str
    profile: dict


def teacher(user: CurrentUser = Depends(get_current_user)) -> Teacher:
    return Teacher(user.uid, classroom.require_teacher(user.uid))


def _lang(user: Teacher) -> str:
    return user.profile.get("language", "ar")


def _today(user: Teacher) -> date:
    return today_in_tz(user.profile.get("timezone"))


# ----------------------------------------------------------------------------- classes
class ClassBody(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    subject_slug: str = Field(min_length=1, max_length=40)
    grade: Literal["prep:year_1", "prep:year_2", "prep:year_3", "secondary:year_1", "secondary:year_2", "secondary:year_3"] = "secondary:year_3"
    lang: Literal["ar", "en"] = "en"
    upload_days: list[int] = Field(default_factory=list)
    offline_days: list[int] = Field(default_factory=list)
    _days = field_validator("upload_days", "offline_days")(_clean_days)


class GroupBody(BaseModel):
    id: str | None = Field(None, max_length=20)
    name: str = Field(min_length=1, max_length=40)


class ClassUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=60)
    grade: str | None = Field(None, pattern=r"^(prep|secondary):year_[123]$")
    lang: Literal["ar", "en"] | None = None
    upload_days: list[int] | None = None
    offline_days: list[int] | None = None
    open: bool | None = None
    groups: list[GroupBody] | None = Field(None, max_length=classroom.MAX_GROUPS)

    @field_validator("upload_days", "offline_days")
    @classmethod
    def _days(cls, v):
        return None if v is None else _clean_days(v)


class LectureBody(BaseModel):
    type: Literal["online", "offline"] = "online"
    lecture_date: date
    title: str | None = Field(None, max_length=120)
    url: str | None = Field(None, max_length=500, pattern=r"^https?://")
    duration_min: int | None = Field(None, ge=1, le=600)
    homework_min: int | None = Field(None, ge=1, le=600)
    topic_ids: list[str] = Field(default_factory=list, max_length=5)


def _class_out(c: dict, lang: str) -> dict:
    return {**{k: c.get(k) for k in ("id", "name", "subject_slug", "grade", "lang", "upload_days", "offline_days", "groups", "open")},
            "subject_name": academic._subject_label(c["subject_slug"], None, lang), "color": subject_catalog.color_for(c["subject_slug"]),
            "school": schools.name_of(c.get("school"))}


@router.get("")
@limiter.limit("60/minute")
def home(request: Request, user: Teacher = Depends(teacher)):
    threads = class_messages.threads_of_teacher(user.uid)
    return {"code": classroom.teacher_code(user.uid), "unread": sum(t["unread"] for t in threads.values()),
            "classes": [{**_class_out(c, _lang(user)), "students": len(classroom.members(c["id"])),
                         "to_check": sum(class_work.summary(w)["to_check"] for w in class_work.of_class(c["id"]) if w["status"] == "sent")}
                        for c in classroom.classes_of(user.uid)]}


@router.post("/classes", status_code=201)
@limiter.limit("20/minute")
def new_class(body: ClassBody, request: Request, user: Teacher = Depends(teacher)):
    return _class_out(classroom.save_class(user.uid, body.model_dump()), _lang(user))


@router.get("/classes/{cid}")
@limiter.limit("120/minute")
def one_class(cid: str, request: Request, user: Teacher = Depends(teacher)):
    c = classroom.get_class(user.uid, cid)
    threads = class_messages.threads_of_teacher(user.uid)
    lang, own = _lang(user), {x["id"]: x["name"] for x in curriculum.custom_for(user.uid, c["subject_slug"])}
    return {**_class_out(c, lang), "code": classroom.teacher_code(user.uid),
            "members": [{"student": m["student"], "name": m["name"], "group": m.get("group"), "joined_at": m["joined_at"],
                         "unread": (threads.get(m["student"]) or {}).get("unread", 0)} for m in classroom.members(cid)],
            "lectures": [{**{k: l.get(k) for k in ("id", "type", "lecture_date", "title", "url", "duration_min", "homework_min")},
                          "topics": [{"id": t, "name": curriculum.label(t, lang, own)} for t in l.get("topic_ids") or []]}
                         for l in classroom.lectures(cid)]}


@router.patch("/classes/{cid}")
@limiter.limit("30/minute")
def edit_class(cid: str, body: ClassUpdate, request: Request, user: Teacher = Depends(teacher)):
    return _class_out(classroom.save_class(user.uid, body.model_dump(exclude_unset=True), cid), _lang(user))


@router.delete("/classes/{cid}")
@limiter.limit("10/minute")
def remove_class(cid: str, request: Request, user: Teacher = Depends(teacher)):
    classroom.get_class(user.uid, cid)
    for w in class_work.of_class(cid):
        class_work.delete(user.uid, w["id"])
    for t in ai_tasks.of_class(cid):
        ai_tasks.delete(user.uid, t["id"])
    classroom.delete_class(user.uid, cid)
    return {"detail": "deleted"}


@router.get("/classes/{cid}/overview")
@limiter.limit("30/minute")
def class_overview(cid: str, request: Request, fresh: bool = Query(False), user: Teacher = Depends(teacher)):
    return class_insights.overview(classroom.get_class(user.uid, cid), _today(user), _lang(user), fresh=fresh)


class MemberBody(BaseModel):
    group: str | None = Field(None, max_length=20)


@router.put("/classes/{cid}/members/{student}")
@limiter.limit("120/minute")
def move_member(cid: str, student: str, body: MemberBody, request: Request, user: Teacher = Depends(teacher)):
    classroom.set_group(user.uid, cid, student, body.group)
    class_insights.forget(cid)
    return {"detail": "saved"}


@router.delete("/classes/{cid}/members/{student}")
@limiter.limit("60/minute")
def take_out(cid: str, student: str, request: Request, user: Teacher = Depends(teacher)):
    classroom.get_class(user.uid, cid)
    classroom.remove_member(cid, student)
    class_insights.forget(cid)
    return {"detail": "removed"}


@router.post("/classes/{cid}/lectures", status_code=201)
@limiter.limit("60/minute")
def new_lecture(cid: str, body: LectureBody, request: Request, user: Teacher = Depends(teacher)):
    return {"id": classroom.save_lecture(user.uid, cid, body.model_dump())["id"]}


@router.put("/classes/{cid}/lectures/{lid}")
@limiter.limit("60/minute")
def edit_lecture(cid: str, lid: str, body: LectureBody, request: Request, user: Teacher = Depends(teacher)):
    return {"id": classroom.save_lecture(user.uid, cid, body.model_dump(), lid)["id"]}


@router.delete("/classes/{cid}/lectures/{lid}")
@limiter.limit("60/minute")
def remove_lecture(cid: str, lid: str, request: Request, user: Teacher = Depends(teacher)):
    classroom.delete_lecture(user.uid, cid, lid)
    return {"detail": "deleted"}


# ----------------------------------------------------------------------------- messages
class MessageBody(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    group: str | None = Field(None, max_length=20)


@router.get("/classes/{cid}/messages")
@limiter.limit("60/minute")
def class_messages_list(cid: str, request: Request, user: Teacher = Depends(teacher)):
    classroom.get_class(user.uid, cid)
    return class_messages.of_class(cid)


@router.post("/classes/{cid}/messages", status_code=201)
@limiter.limit("20/minute")
def message_class(cid: str, body: MessageBody, request: Request, user: Teacher = Depends(teacher)):
    m = class_messages.announce(user.uid, cid, body.text, body.group)
    return {k: m.get(k) for k in ("id", "text", "group", "at")}


@router.get("/messages/{student}")
@limiter.limit("60/minute")
def read_thread(student: str, request: Request, user: Teacher = Depends(teacher)):
    return class_messages.read(user.uid, user.uid, student)


@router.post("/messages/{student}", status_code=201)
@limiter.limit("30/minute")
def message_student(student: str, body: MessageBody, request: Request, user: Teacher = Depends(teacher)):
    return class_messages.write(user.uid, user.uid, student, body.text)


# ----------------------------------------------------------------------------- homework and exams
class NewWork(BaseModel):
    kind: Literal["homework", "exam"] = "homework"
    title: str = Field(min_length=1, max_length=120)


class Question(BaseModel):
    id: str = Field("", max_length=20)
    type: Literal["choice", "truefalse", "short", "long"]
    q: str = Field("", max_length=1500)
    choices: list[str] = Field(default_factory=list, max_length=6)
    answer: str = Field("", max_length=3000)
    scheme: str = Field("", max_length=1500)
    marks: float = Field(1, gt=0, le=100)
    topic_id: str | None = Field(None, max_length=120)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class Target(BaseModel):
    type: Literal["class", "group", "students"] = "class"
    group: str | None = Field(None, max_length=20)
    students: list[str] = Field(default_factory=list, max_length=classroom.MAX_MEMBERS)


class WorkBody(BaseModel):
    kind: Literal["homework", "exam"] | None = None
    title: str | None = Field(None, min_length=1, max_length=120)
    note: str | None = Field(None, max_length=1000)
    questions: list[Question] | None = Field(None, max_length=class_work.MAX_QUESTIONS)
    file_marks: float | None = Field(None, gt=0, le=500)
    file_topic: str | None = Field(None, max_length=120)
    target: Target | None = None
    starts_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None
    minutes: int | None = Field(None, ge=5, le=300)
    lecture_id: str | None = Field(None, max_length=40)


class AskQuestions(BaseModel):
    kind: Literal["homework", "exam"] = "homework"
    topics: list[str] = Field(default_factory=list, max_length=12)
    counts: dict[Literal["choice", "truefalse", "short", "long"], int]
    difficulty: Literal["easy", "medium", "hard", "mixed"] = "mixed"
    about: str = Field("", max_length=500)
    use_mistakes: bool = False
    avoid: list[str] = Field(default_factory=list, max_length=60)


class FillAnswers(BaseModel):
    questions: list[Question] = Field(min_length=1, max_length=class_work.MAX_QUESTIONS)


def _work_out(w: dict, lang: str) -> dict:
    return {**class_work.summary(w), **{k: w.get(k) for k in ("class_id", "subject_slug", "note", "questions", "lecture_id", "reading", "file_marks", "file_topic", "from_partner")},
            "files": class_work.files_out(w),
            "subject_name": academic._subject_label(w["subject_slug"], None, lang)}


@router.get("/classes/{cid}/work")
@limiter.limit("60/minute")
def list_work(cid: str, request: Request, user: Teacher = Depends(teacher)):
    classroom.get_class(user.uid, cid)
    return [class_work.summary(w) for w in class_work.of_class(cid)]


@router.post("/classes/{cid}/work", status_code=201)
@limiter.limit("30/minute")
def new_work(cid: str, body: NewWork, request: Request, user: Teacher = Depends(teacher)):
    return _work_out(class_work.create(user.uid, classroom.get_class(user.uid, cid), body.model_dump()), _lang(user))


@router.post("/classes/{cid}/questions")
@limiter.limit("6/minute")
def write_questions(cid: str, body: AskQuestions, request: Request, user: Teacher = Depends(teacher)):
    c = classroom.get_class(user.uid, cid)
    spec = body.model_dump()
    if body.use_mistakes:
        seen = class_insights.overview(c, _today(user), "en")["mistakes"]
        spec["mistakes"] = [f"{m['name']}: {m['mistake']} ({m['students']} students)" for m in seen]
    spec["level"] = (c.get("grade") or "secondary:year_3").replace(":", " ")
    return {"questions": class_work.ai_questions(user.uid, c, spec)}


@router.get("/work/{wid}")
@limiter.limit("120/minute")
def get_work(wid: str, request: Request, user: Teacher = Depends(teacher)):
    return _work_out(class_work.get(user.uid, wid), _lang(user))


@router.put("/work/{wid}")
@limiter.limit("60/minute")
def save_work(wid: str, body: WorkBody, request: Request, user: Teacher = Depends(teacher)):
    sent = body.model_dump(exclude_unset=True)
    for k in ("title", "kind", "note"):  # these can't be emptied with null
        if k in sent and sent[k] is None:
            sent.pop(k)
    return _work_out(class_work.update(user.uid, wid, sent), _lang(user))


@router.delete("/work/{wid}")
@limiter.limit("30/minute")
def remove_work(wid: str, request: Request, user: Teacher = Depends(teacher)):
    class_work.delete(user.uid, wid)
    return {"detail": "deleted"}


@router.post("/work/{wid}/send")
@limiter.limit("20/minute")
def send_work(wid: str, request: Request, user: Teacher = Depends(teacher)):
    return _work_out(class_work.send(user.uid, wid), _lang(user))


@router.post("/work/{wid}/answers")
@limiter.limit("6/minute")
def fill_answers(wid: str, body: FillAnswers, request: Request, user: Teacher = Depends(teacher)):
    w = class_work.get(user.uid, wid)
    c = classroom.get_class(user.uid, w["class_id"])
    return {"questions": class_work.ai_answers(user.uid, c, [q.model_dump() for q in body.questions])}


@router.post("/work/{wid}/photos")
@limiter.limit("6/minute")
async def add_photos(wid: str, request: Request, photos: list[UploadFile] = File(...), what: Literal["questions", "key"] = Form("questions"),
                     user: Teacher = Depends(teacher)):
    data = [await p.read(papers.MAX_PHOTO_BYTES + 1) for p in photos[:class_work.MAX_PHOTOS + 1]]
    if any(len(d) > papers.MAX_PHOTO_BYTES for d in data):
        raise MasarkError("This photo is too big.", status_code=413)
    w = await run_in_threadpool(class_work.read_photos, user.uid, wid, data, what)
    return _work_out(w, _lang(user))


@router.post("/work/{wid}/files", status_code=201)
@limiter.limit("20/minute")
async def add_file(wid: str, request: Request, file: UploadFile = File(...), user: Teacher = Depends(teacher)):
    data = await file.read(file_store.MAX_PDF_BYTES + 1)
    return _work_out(await run_in_threadpool(class_work.add_file, user.uid, wid, data, file.filename or ""), _lang(user))


@router.delete("/work/{wid}/files/{fid}")
@limiter.limit("30/minute")
def drop_file(wid: str, fid: str, request: Request, user: Teacher = Depends(teacher)):
    return _work_out(class_work.drop_file(user.uid, wid, fid), _lang(user))


@router.get("/work/{wid}/results")
@limiter.limit("60/minute")
def work_results(wid: str, request: Request, user: Teacher = Depends(teacher)):
    return class_work.results(user.uid, wid)


@router.post("/work/{wid}/approve-all")
@limiter.limit("6/minute")
def approve_all(wid: str, request: Request, user: Teacher = Depends(teacher)):
    out = class_work.approve_all(user.uid, wid)
    class_insights.forget(class_work.get(user.uid, wid)["class_id"])
    return out


@router.get("/work/{wid}/students/{student}")
@limiter.limit("120/minute")
def answer_sheet(wid: str, student: str, request: Request, user: Teacher = Depends(teacher)):
    return class_work.sheet(user.uid, wid, student)


class Mark(BaseModel):
    marks: float = Field(ge=0, le=500)  # a whole sheet can be worth more than one question
    feedback: str = Field("", max_length=800)
    mistake: Literal["concept", "calculation", "incomplete", "unit", "reading", "blank", "other"] | None = None


class ApproveBody(BaseModel):
    marks: dict[str, Mark]
    comment: str = Field("", max_length=800)


@router.put("/work/{wid}/students/{student}")
@limiter.limit("60/minute")
def approve_sheet(wid: str, student: str, body: ApproveBody, request: Request, user: Teacher = Depends(teacher)):
    out = class_work.approve(user.uid, wid, student, {k: v.model_dump() for k, v in body.marks.items()}, body.comment)
    class_insights.forget(class_work.get(user.uid, wid)["class_id"])
    return out


@router.post("/work/{wid}/students/{student}/reopen")
@limiter.limit("30/minute")
def reopen_sheet(wid: str, student: str, request: Request, user: Teacher = Depends(teacher)):
    class_work.reopen(user.uid, wid, student)
    return {"detail": "open again"}


@router.get("/work/{wid}/students/{student}/photos/{n}")
@limiter.limit("120/minute")
def sheet_photo(wid: str, student: str, n: int, request: Request, user: Teacher = Depends(teacher)):
    w = class_work.get(user.uid, wid)
    if not classroom.member(w["class_id"], student):
        raise NotFoundError("Not found")
    return FileResponse(class_work.photo_of(store.get(class_work._s(wid, student)), n), media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=3600"})


# ----------------------------------------------------------------------------- topics in the teacher's words, book pages
class FindTopic(BaseModel):
    text: str = Field(min_length=2, max_length=200)
    as_it_is: bool = False


@router.post("/classes/{cid}/topics")
@limiter.limit("15/minute")
def find_topic(cid: str, body: FindTopic, request: Request, user: Teacher = Depends(teacher)):
    found = topic_finder.find(user.uid, classroom.get_class(user.uid, cid), body.text, body.as_it_is)
    if found["topic"] and not found["topic"]["name"]:
        found["topic"]["name"] = curriculum.label(found["topic"]["id"], _lang(user))
    return found


@router.post("/classes/{cid}/book-page")
@limiter.limit("6/minute")
async def book_page(cid: str, request: Request, photo: UploadFile = File(...), user: Teacher = Depends(teacher)):
    """A page of the teacher's own book -> notes on what it teaches and how. The photo is not kept."""
    await run_in_threadpool(classroom.get_class, user.uid, cid)
    data = await photo.read(papers.MAX_PHOTO_BYTES + 1)
    if len(data) > papers.MAX_PHOTO_BYTES:
        raise MasarkError("This photo is too big.", status_code=413)
    return {"notes": await run_in_threadpool(egyptian_books.page_notes, user.uid, data, _today(user))}


# ----------------------------------------------------------------------------- AI sessions
class SessionBody(BaseModel):
    topic_id: str = Field(min_length=3, max_length=120, pattern=r"^[^/]+$")
    type: Literal["explain", "practice", "test"] = "explain"
    objective: str = Field("", max_length=300)
    page: str = Field("", max_length=2500)  # notes from a page of the teacher's book (POST /book-page), as the teacher left them
    target: Target = Target()
    starts_at: AwareDatetime | None = None
    due_at: AwareDatetime | None = None


@router.get("/classes/{cid}/sessions")
@limiter.limit("60/minute")
def list_sessions(cid: str, request: Request, user: Teacher = Depends(teacher)):
    classroom.get_class(user.uid, cid)
    return ai_tasks.listing(cid, _lang(user))


@router.post("/classes/{cid}/sessions", status_code=201)
@limiter.limit("20/minute")
def new_session(cid: str, body: SessionBody, request: Request, user: Teacher = Depends(teacher)):
    return ai_tasks.brief(ai_tasks.create(user.uid, classroom.get_class(user.uid, cid), body.model_dump()), _lang(user))


@router.get("/sessions/{tid}")
@limiter.limit("60/minute")
def session_report(tid: str, request: Request, user: Teacher = Depends(teacher)):
    return ai_tasks.report(user.uid, tid, _lang(user))


@router.delete("/sessions/{tid}")
@limiter.limit("30/minute")
def remove_session(tid: str, request: Request, user: Teacher = Depends(teacher)):
    ai_tasks.delete(user.uid, tid)
    return {"detail": "deleted"}


# ----------------------------------------------------------------------------- reports
class ReportBody(BaseModel):
    comment: str = Field("", max_length=2000)
    share_student: bool = False
    share_parents: bool = False


@router.get("/classes/{cid}/members/{student}/report")
@limiter.limit("30/minute")
def student_report(cid: str, student: str, request: Request, user: Teacher = Depends(teacher)):
    c, m = classroom.get_class(user.uid, cid), classroom.member(cid, student)
    if not m:
        raise NotFoundError("Student not found")
    return {"name": m["name"], "data": class_insights.student_report(c, m, _today(user), _lang(user)),
            "saved": class_reports.of_student(student, teacher=user.uid)}


@router.post("/classes/{cid}/members/{student}/reports", status_code=201)
@limiter.limit("20/minute")
def save_report(cid: str, student: str, body: ReportBody, request: Request, user: Teacher = Depends(teacher)):
    profile = db.get_user(student) or {}
    return class_reports.create(user.uid, cid, student, comment=body.comment, share_student=body.share_student,
                                share_parents=body.share_parents, today=_today(user), lang=profile.get("language", "ar"))


@router.delete("/reports/{rid}")
@limiter.limit("30/minute")
def remove_report(rid: str, request: Request, user: Teacher = Depends(teacher)):
    class_reports.delete(user.uid, rid)
    return {"detail": "deleted"}


# ----------------------------------------------------------------------------- the community + rankings
class ModerateBody(BaseModel):
    action: Literal["pick", "unpick", "correct", "hide", "restore"]
    text: str = Field(default="", max_length=500)
    comment_id: str | None = Field(default=None, max_length=40)


@router.get("/classes/{cid}/community")
@limiter.limit("30/minute")
def class_community(cid: str, request: Request, user: Teacher = Depends(teacher)):
    return community.class_posts(classroom.get_class(user.uid, cid), _lang(user))


@router.post("/classes/{cid}/community/{pid}")
@limiter.limit("60/minute")
def moderate(cid: str, pid: str, body: ModerateBody, request: Request, user: Teacher = Depends(teacher)):
    cls = classroom.get_class(user.uid, cid)
    community.moderate(user.uid, cls, pid, body.action, body.text, body.comment_id)
    return community.class_posts(cls, _lang(user))


@router.get("/classes/{cid}/ranking")
@limiter.limit("30/minute")
def ranking(cid: str, request: Request, by: Literal["all", "learning", "progress", "community"] = "progress",
            period: Literal["week", "month", "all"] = "month", user: Teacher = Depends(teacher)):
    cls = classroom.get_class(user.uid, cid)
    names = {m["student"]: m["name"] for m in classroom.members(cid)}
    board = points.leaderboard(user.uid, "class", period, by=by, only=set(names))
    return [{"rank": e["rank"], "student": e["uid"], "name": names[e["uid"]], "score": e["score"]} for e in board["entries"]]


@router.get("/classes/{cid}/report")
@limiter.limit("20/minute")
def class_report(cid: str, request: Request, period: Literal["week", "month"] = "month", on: date | None = None, user: Teacher = Depends(teacher)):
    today = _today(user)
    return class_period.report(classroom.get_class(user.uid, cid), period, on or today, today, user.profile.get("timezone"), _lang(user))
