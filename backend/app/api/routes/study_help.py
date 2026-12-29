"""
Phase 1, student intelligence.

  Homework
    GET    /students/{student}/homework           every homework with its status     (scope progress)
  Voice
    POST   /speech                                recording -> text (the recording is not kept)
  Marked papers. {student} = "me", or a student who lets this TEACHER see results
    POST   /papers                                photos + subject -> is read in the background
    GET    /students/{student}/papers             the papers
    GET    /students/{student}/papers/{id}        one paper, question by question
    GET    /students/{student}/papers/{id}/photos/{n}
    PUT    /students/{student}/papers/{id}        checked and corrected by a person -> into the record
    PATCH  /papers/{id}                           {lecture_id | null} connect it to a lecture, or to none
    POST   /papers/{id}/explain                   {key, lang} one question explained in detail
    POST   /papers/{id}/retry                     read it again after a failure
    DELETE /papers/{id}
  Training
    GET    /training                              what to work on: due re-checks, weak topics, sessions
    POST   /training                              {topic_id, kind: training | recheck}
    GET    /training/{id}                         also while its lesson is being written (lesson_state, questions_state)
    POST   /training/{id}/simpler                 {part}: the same part of the lesson in another, simpler way
    POST   /training/{id}/answer                  {index, answer, spoken}
    POST   /visuals                               {text, subject, lang, session}: an explanation -> the animation that shows its idea
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.exceptions import MasarkError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import access, exam_mode, explain_style, homework, papers, similar, speech, training
from app.services import firestore_service as db
from app.services.animation import library as animations
from app.services.schedule_service import today_in_tz

router = APIRouter(tags=["study help"])


def _me(uid: str) -> tuple[date, str]:
    profile = db.get_user(uid) or {}
    return today_in_tz(profile.get("timezone")), profile.get("language", "ar")


# ----------------------------------------------------------------------------- homework
@router.get("/students/{student}/homework")
@limiter.limit("60/minute")
def student_homework(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid = user.uid if student == "me" else student
    link = access.require(user.uid, sid, "progress")
    return homework.overview(sid, _me(sid)[0], _me(user.uid)[1], scores=link is None or "results" in access.shared(link),
                             only=access.only(link, "progress"))


# ----------------------------------------------------------------------------- voice
@router.post("/speech")
@limiter.limit("20/minute")
async def speech_to_text(request: Request, file: UploadFile = File(...), language: str = Form(default=""),
                         hint: str = Form(default="", max_length=200), user: CurrentUser = Depends(get_current_user)):
    data = await file.read(speech.MAX_BYTES + 1)
    return {"text": await run_in_threadpool(speech.transcribe, data, file.filename or "", language=language, hint=hint)}


# ----------------------------------------------------------------------------- papers
class PaperItem(BaseModel):
    key: str | None = Field(None, max_length=20)
    number: str | None = Field(None, max_length=12)
    question: str = Field(min_length=1, max_length=600)
    answer: str = Field("", max_length=1500)
    marks: float | None = Field(None, ge=0, le=1000)  # optional: a question without a mark counts nowhere
    max_marks: float | None = Field(None, gt=0, le=1000)
    topic_ids: list[str] = Field(default_factory=list, max_length=3)
    mistake: Literal["concept", "calculation", "incomplete", "unit", "reading", "blank", "other"] | None = None


class PaperBody(BaseModel):
    title: str | None = Field(None, max_length=120)
    items: list[PaperItem] = Field(min_length=1, max_length=papers.MAX_ITEMS)


def _paper_owner(user: CurrentUser, student: str, paper_id: str | None = None) -> tuple[str, str, set[str] | None]:
    """-> (student uid, "student" | "teacher", the subjects the viewer may see). Photos show a student's
    handwriting: never for parents. A class teacher sees only papers of the subject of the class."""
    if student in ("me", user.uid):
        return user.uid, "student", None
    link = access.require(user.uid, student, "results")
    if link["role"] != "teacher":
        raise NotFoundError("Student not found")
    only = access.only(link, "results")
    if paper_id and only is not None and papers.get(student, paper_id).get("subject_slug") not in only:
        raise NotFoundError("Paper not found")
    return student, "teacher", only


@router.post("/papers", status_code=201)
@limiter.limit("6/minute")
async def add_paper(request: Request, photos: list[UploadFile] = File(...), enrollment_id: str = Form(...),
                    kind: Literal["exam", "homework"] = Form("exam"), title: str = Form("", max_length=120),
                    lecture_id: str = Form(""), at: date | None = Form(None),
                    user: CurrentUser = Depends(get_current_user)):
    data = [await p.read(papers.MAX_PHOTO_BYTES + 1) for p in photos[:20]]

    def work() -> dict:
        today, lang = _me(user.uid)
        enrollment = db.get_enrollment(user.uid, enrollment_id)
        if not enrollment:
            raise NotFoundError("Subject not found")
        lecture = db.get_lecture(user.uid, enrollment_id, lecture_id) if lecture_id else None
        if lecture_id and not lecture:
            raise NotFoundError("Lecture not found")
        paper = papers.create(user.uid, kind=kind, title=title, enrollment={**enrollment, "id": enrollment_id},
                              lecture={**lecture, "id": lecture_id} if lecture else None, at=at or today, photos=data,
                              today=today)
        return papers.view(user.uid, paper, lang)
    return await run_in_threadpool(work)


@router.get("/students/{student}/papers")
@limiter.limit("60/minute")
def list_papers(student: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid, _, only = _paper_owner(user, student)
    return [p for p in papers.listing(sid, _me(user.uid)[1]) if only is None or p["subject_slug"] in only]


@router.get("/students/{student}/papers/{paper_id}")
@limiter.limit("60/minute")
def get_paper(student: str, paper_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid, _, _ = _paper_owner(user, student, paper_id)
    out = papers.view(sid, papers.get(sid, paper_id), _me(user.uid)[1])
    return {**out, "explain_lang": papers.explain_language(sid)}


@router.get("/students/{student}/papers/{paper_id}/photos/{n}")
@limiter.limit("120/minute")
def paper_photo(student: str, paper_id: str, n: int, request: Request, user: CurrentUser = Depends(get_current_user)):
    sid, _, _ = _paper_owner(user, student, paper_id)
    paper = papers.get(sid, paper_id)
    path = papers.photo(paper_id, n)
    if not 0 <= n < int(paper["pages"]) or not path.exists():
        raise NotFoundError("Photo not found")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.put("/students/{student}/papers/{paper_id}")
@limiter.limit("20/minute")
def confirm_paper(student: str, paper_id: str, body: PaperBody, request: Request,
                  user: CurrentUser = Depends(get_current_user)):
    sid, by, _ = _paper_owner(user, student, paper_id)
    paper = papers.confirm(sid, paper_id, items=[i.model_dump() for i in body.items], title=body.title, by=by)
    if by == "teacher":
        access.log(sid, user.uid, "confirmed:paper")
    return papers.view(sid, paper, _me(user.uid)[1])


class ConnectBody(BaseModel):
    lecture_id: str | None = Field(max_length=60)


@router.patch("/papers/{paper_id}")
@limiter.limit("30/minute")
def connect_paper(paper_id: str, body: ConnectBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    lecture = None
    if body.lecture_id:
        lecture = db.get_lecture(user.uid, papers.get(user.uid, paper_id)["enrollment_id"], body.lecture_id)
        if not lecture:
            raise NotFoundError("Lecture not found")
        lecture = {**lecture, "id": body.lecture_id}
    return papers.view(user.uid, papers.connect(user.uid, paper_id, lecture), _me(user.uid)[1])


class ExplainBody(BaseModel):
    key: str = Field(min_length=1, max_length=20)
    lang: Literal["ar", "ar_pure", "en"]


@router.post("/papers/{paper_id}/explain")
@limiter.limit("20/minute")
def explain_question(paper_id: str, body: ExplainBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return papers.explain(user.uid, paper_id, body.key, body.lang)


class SimilarBody(BaseModel):
    key: str = Field(min_length=1, max_length=20)


class TryBody(BaseModel):
    answer: str = Field("", max_length=2000)  # empty = "I don't know"
    spoken: bool = False


@router.post("/papers/{paper_id}/similar")
@limiter.limit("10/minute")
def similar_question(paper_id: str, body: SimilarBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    """One new question like this one, to try right after its explanation."""
    return similar.make(user.uid, f"paper-{paper_id}", papers.get(user.uid, paper_id), body.key, _me(user.uid)[0])


@router.post("/similar/{similar_id}/answer")
@limiter.limit("20/minute")
def answer_similar(similar_id: str, body: TryBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return similar.answer(user.uid, similar_id, body.answer, body.spoken)


@router.get("/exam-mode")
@limiter.limit("60/minute")
def exam_overview(request: Request, user: CurrentUser = Depends(get_current_user)):
    today, lang = _me(user.uid)
    return exam_mode.overview(user.uid, today, lang)


@router.post("/exam-mode/{enrollment_id}/mock", status_code=201)
@limiter.limit("4/minute")
def start_mock(enrollment_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    """Answered like any session: POST /training/{id}/answer."""
    today, lang = _me(user.uid)
    return exam_mode.start_mock(user.uid, enrollment_id, today, lang)


@router.post("/papers/{paper_id}/retry")
@limiter.limit("3/minute")
def retry_paper(paper_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return papers.view(user.uid, papers.retry(user.uid, paper_id, _me(user.uid)[0]), _me(user.uid)[1])


@router.delete("/papers/{paper_id}")
@limiter.limit("20/minute")
def delete_paper(paper_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    papers.delete(user.uid, paper_id)
    return {"detail": "deleted"}


# ----------------------------------------------------------------------------- training
class StartBody(BaseModel):
    topic_id: str = Field(min_length=3, max_length=120)
    kind: Literal["training", "recheck"] = "training"
    live: bool = False  # open at once and read the lesson while it is written (apps from 1.7)


class AnswerBody(BaseModel):
    index: int = Field(ge=0, le=20)
    answer: str = Field("", max_length=2000)  # empty = "I don't know"
    spoken: bool = False


@router.get("/training")
@limiter.limit("60/minute")
def training_agenda(request: Request, user: CurrentUser = Depends(get_current_user)):
    today, lang = _me(user.uid)
    return training.agenda(user.uid, today, lang)


@router.post("/training", status_code=201)
@limiter.limit("6/minute")
def start_training(body: StartBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    today, lang = _me(user.uid)
    if "/" in body.topic_id:
        raise MasarkError("Unknown topic.", status_code=422)
    return training.start(user.uid, body.topic_id, body.kind, today, lang, live=body.live)


@router.get("/training/{session_id}")
@limiter.limit("120/minute")
def get_training(session_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    return training.view(training._with_lesson(user.uid, training.load(user.uid, session_id)), _me(user.uid)[1])


class PartBody(BaseModel):
    part: int = Field(ge=0, le=20)


@router.post("/training/{session_id}/simpler")
@limiter.limit("10/minute")
def explain_simpler(session_id: str, body: PartBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    return training.simpler(user.uid, session_id, body.part)


@router.post("/training/{session_id}/answer")
@limiter.limit("20/minute")
def answer_training(session_id: str, body: AnswerBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    today, lang = _me(user.uid)
    return training.answer(user.uid, session_id, body.index, body.answer, body.spoken, today, lang)


# ----------------------------------------------------------------------------- animations
class VisualBody(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    subject: str = Field("", max_length=60)
    lang: Literal["ar", "ar_pure", "en"] | None = None  # the words of the explanation when they are not the student's usual ones
    session: str | None = Field(None, max_length=60)    # a part of the lesson of this session
    stage: int = 0                                      # 3: this app plays three dimensions (app/stage)


@router.post("/visuals")
@limiter.limit("30/minute")
def explain_visually(body: VisualBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    """-> {animation: a program (services/animation/stage.py; {v: 3} for app/stage) | null}"""
    profile = db.get_user(user.uid) or {}
    shared = bool(body.session) and training.is_shared(user.uid, body.session, body.text)
    return {"animation": animations.visual(user.uid, body.text, subject=body.subject, style=body.lang or explain_style.choice(profile, body.subject),
                                           today=today_in_tz(profile.get("timezone")), shared=shared, deep=body.stage >= 3)}
