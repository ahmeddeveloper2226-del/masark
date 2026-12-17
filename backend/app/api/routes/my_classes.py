"""
Phase 2, the student's side (the app).

  GET    /classes/find/{code}             a Teacher ID -> the teacher's name and open classes
  GET    /classes                         my classes + everything teachers gave me (work, sessions)
  POST   /classes/{cid}/join              {code}: from now on this teacher sees my results in this subject
  DELETE /classes/{cid}                   leave: the sharing ends at once
  GET    /classes/{cid}                   its work, sessions, messages
  GET    /classes/{cid}/chat              POST {text}: my private conversation with this teacher

  GET    /work/{id}                       homework / exam; its answers only after the teacher returned it
  POST   /work/{id}/start                 an exam's clock starts here
  PUT    /work/{id}/answers               {answers: {question: text}} saved while working
  POST   /work/{id}/photos                one photo of my notebook;  DELETE removes them all;  GET .../{n}
  POST   /work/{id}/submit
  POST   /work/{id}/explain               {key, lang} one lost question in detail

  POST   /ai-sessions/{id}/start          the session my teacher set up (then /training/{id}/answer as usual)
  GET    /students/{student}/reports      reports teachers shared; {student} = "me", or a child (parents)
"""
from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.routes.study_help import ExplainBody, SimilarBody, _me
from app.api.routes.teacher import _class_out
from app.core.exceptions import NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import academic, access, ai_tasks, class_messages, class_reports, class_work, classroom, papers, partner_orders, similar
from app.services.docstore import store

router = APIRouter(tags=["my classes"])


def _mine(uid: str, cid: str) -> tuple[dict, dict]:
    m = classroom.member(cid, uid)
    c = store.get(f"classes/{cid}") if m else None
    if not c:
        raise NotFoundError("Class not found")
    return m, c


def _brief(m: dict, c: dict, lang: str) -> dict:
    out = _class_out(c, lang)
    return {**{k: out[k] for k in ("id", "name", "subject_slug", "subject_name", "color")}, "teacher": classroom.teacher_name(c["teacher"]),
            "group": next((g["name"] for g in c.get("groups") or [] if g["id"] == m.get("group")), None),
            "unread": class_messages.unread_for(m["student"], m)}


@router.get("/classes/find/{code}")
@limiter.limit("10/minute")
def find_teacher(code: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    uid, lang = classroom.find_teacher(code), _me(user.uid)[1]
    here = {m["class_id"] for m in classroom.memberships(user.uid)}
    return {"teacher": classroom.teacher_name(uid),
            "classes": [{**{k: v for k, v in _class_out(c, lang).items() if k in ("id", "name", "subject_name", "color", "grade")},
                         "joined": c["id"] in here} for c in classroom.classes_of(uid) if c.get("open") or c["id"] in here]}


@router.get("/classes")
@limiter.limit("60/minute")
def my_classes(request: Request, user: CurrentUser = Depends(get_current_user)):
    lang = _me(user.uid)[1]
    mine = [(classroom.refresh(m, c), c) for m, c in classroom.of_student(user.uid)]
    if not mine:  # most students: no more reads
        return {"classes": [], "work": [], "sessions": []}
    return {"classes": [_brief(m, c, lang) for m, c in mine], "work": class_work.list_for(user.uid, lang),
            "sessions": ai_tasks.list_for(user.uid, lang)}


class JoinBody(BaseModel):
    code: str = Field(min_length=6, max_length=20)


@router.post("/classes/{cid}/join", status_code=201)
@limiter.limit("10/minute")
def join_class(cid: str, body: JoinBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    c = classroom.join(user.uid, body.code, cid)
    return _brief(classroom.member(cid, user.uid), c, _me(user.uid)[1])


@router.delete("/classes/{cid}")
@limiter.limit("10/minute")
def leave_class(cid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    classroom.remove_member(cid, user.uid)
    return {"detail": "left"}


@router.get("/classes/{cid}")
@limiter.limit("60/minute")
def one_class(cid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    m, c = _mine(user.uid, cid)
    lang = _me(user.uid)[1]
    out = {**_brief(m, c, lang), "work": class_work.list_for(user.uid, lang, cid), "sessions": ai_tasks.list_for(user.uid, lang, cid),
           "messages": class_messages.of_class(cid, m), "support": partner_orders.support_of(cid)}
    class_messages.seen(m)
    return out


class TextBody(BaseModel):
    text: str = Field(min_length=1, max_length=1500)


@router.get("/classes/{cid}/chat")
@limiter.limit("60/minute")
def read_chat(cid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return class_messages.read(user.uid, _mine(user.uid, cid)[1]["teacher"], user.uid)


@router.post("/classes/{cid}/chat", status_code=201)
@limiter.limit("15/minute")
def write_chat(cid: str, body: TextBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return class_messages.write(user.uid, _mine(user.uid, cid)[1]["teacher"], user.uid, body.text)


# ----------------------------------------------------------------------------- homework and exams
class AnswersBody(BaseModel):
    answers: dict[str, str] = Field(max_length=class_work.MAX_QUESTIONS)


@router.get("/work/{wid}")
@limiter.limit("60/minute")
def get_work(wid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return class_work.view(user.uid, wid, _me(user.uid)[1])


@router.post("/work/{wid}/start")
@limiter.limit("20/minute")
def start_work(wid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return class_work.start(user.uid, wid, _me(user.uid)[1])


@router.put("/work/{wid}/answers")
@limiter.limit("60/minute")
def save_answers(wid: str, body: AnswersBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    class_work.save_answers(user.uid, wid, body.answers)
    return {"detail": "saved"}


@router.post("/work/{wid}/photos", status_code=201)
@limiter.limit("20/minute")
async def add_photo(wid: str, request: Request, photo: UploadFile = File(...), user: CurrentUser = Depends(get_current_user)):
    data = await photo.read(papers.MAX_PHOTO_BYTES + 1)
    return {"photos": await run_in_threadpool(class_work.add_photo, user.uid, wid, data)}


@router.delete("/work/{wid}/photos")
@limiter.limit("20/minute")
def remove_photos(wid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    class_work.drop_photos(user.uid, wid)
    return {"photos": 0}


@router.get("/work/{wid}/photos/{n}")
@limiter.limit("120/minute")
def my_photo(wid: str, n: int, request: Request, user: CurrentUser = Depends(get_current_user)):
    class_work.for_student(user.uid, wid)
    return FileResponse(class_work.photo_of(store.get(class_work._s(wid, user.uid)), n), media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=600"})


@router.post("/work/{wid}/submit")
@limiter.limit("10/minute")
def submit_work(wid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return class_work.submit(user.uid, wid, _me(user.uid)[1])


@router.post("/work/{wid}/explain")
@limiter.limit("20/minute")
def explain_question(wid: str, body: ExplainBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return class_work.explain(user.uid, wid, body.key, body.lang)


@router.post("/work/{wid}/similar")
@limiter.limit("10/minute")
def similar_question(wid: str, body: SimilarBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return similar.make(user.uid, f"work-{wid}", class_work.as_paper(user.uid, wid), body.key, _me(user.uid)[0])


# ----------------------------------------------------------------------------- AI sessions + reports
@router.post("/ai-sessions/{tid}/start")
@limiter.limit("6/minute")
def start_session(tid: str, request: Request, live: bool = False, user: CurrentUser = Depends(get_current_user)):
    today, lang = _me(user.uid)
    return ai_tasks.begin(user.uid, tid, today, lang, live=live)


@router.get("/students/{student}/reports")
@limiter.limit("60/minute")
def shared_reports(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    """What teachers shared. A parent opens the ones shared with parents; teachers have their own list."""
    sid = user.uid if student == "me" else student
    link = access.require(user.uid, sid, "results")
    if link and link["role"] != "parent":
        raise NotFoundError("Student not found")
    lang = _me(user.uid)[1]
    rows = class_reports.of_student(sid, share="share_student" if link is None else "share_parents")
    return [{**{k: r[k] for k in ("id", "name", "teacher_name", "class_name", "subject_slug", "data", "comment", "at")},
             "subject_name": academic._subject_label(r["subject_slug"], None, lang)} for r in rows[:40]]
