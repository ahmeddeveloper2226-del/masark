"""
AI routes for the two assistants:
  - /ai/procrastination : "تراكم" coach. GROUNDED in the student's real data (subjects, unfinished
                          lectures, this week's plan) so it never invents a plan; remembers past turns.
  - /ai/subject-qa      : per-subject Q&A tutor
Both are rate-limited more strictly than normal CRUD routes since every
call costs a Groq API call.
"""

import re

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.exceptions import MasarkError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.models.ai import (
    ChatHistoryResponse, ProcrastinationSessionRequest, ProcrastinationSessionResponse,
    SubjectQARequest, SubjectQAResponse,
)
from app.services import books, coach_context, curriculum, explain_style, papers, photo_question, points, teaching
from app.services import firestore_service as db
from app.services.groq_service import procrastination_chat, subject_qa
from app.services.schedule_service import today_in_tz

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/procrastination", response_model=ChatHistoryResponse)
@limiter.limit("60/minute")
def procrastination_history(request: Request, user: CurrentUser = Depends(get_current_user)):
    """The saved coach chat (last 40 messages) plus quick-reply suggestions."""
    profile = db.get_user(user.uid) or {}
    messages = db.get_procrastination_history(user.uid, limit=40)
    return ChatHistoryResponse(
        messages=[{"role": m.get("role", "model"), "content": m.get("content", ""), "created_at": m.get("created_at")}
                  for m in messages],
        suggestions=coach_context.suggestions(profile.get("language", "ar"), has_plan=True),
    )


@router.delete("/procrastination")
@limiter.limit("10/minute")
def procrastination_reset(request: Request, user: CurrentUser = Depends(get_current_user)):
    db.clear_procrastination_history(user.uid)
    return {"detail": "reset"}


@router.post("/procrastination", response_model=ProcrastinationSessionResponse)
@limiter.limit("10/minute")
def procrastination_endpoint(
    payload: ProcrastinationSessionRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    history = db.get_procrastination_history(user.uid)
    context = coach_context.load_context(user.uid)
    reply, suggestions = procrastination_chat(history=history, message=payload.message, context=context)

    db.append_procrastination_message(user.uid, "user", payload.message)
    db.append_procrastination_message(user.uid, "model", reply)

    profile = db.get_user(user.uid) or {}
    return ProcrastinationSessionResponse(
        reply=reply, session_id=user.uid,
        suggested_actions=coach_context.suggestions(profile.get("language", "ar"), has_plan=True) or suggestions,
        action=coach_context.suggested_action(payload.message),
    )


@router.get("/subject-qa/{subject_slug}", response_model=ChatHistoryResponse)
@limiter.limit("60/minute")
def subject_qa_history(subject_slug: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    messages = db.get_subject_qa_history(user.uid, subject_slug, limit=40)
    return ChatHistoryResponse(
        messages=[{"role": m.get("role", "model"), "content": m.get("content", ""), "created_at": m.get("created_at")}
                  for m in messages],
    )


@router.delete("/subject-qa/{subject_slug}")
@limiter.limit("10/minute")
def subject_qa_reset(subject_slug: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    db.clear_subject_qa_history(user.uid, subject_slug)
    return {"detail": "reset"}


@router.post("/subject-qa", response_model=SubjectQAResponse)
@limiter.limit("15/minute")
def subject_qa_endpoint(
    payload: SubjectQARequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    return SubjectQAResponse(answer=_ask(user.uid, payload.subject_slug, payload.question), subject_slug=payload.subject_slug)


@router.post("/photo-question")
@limiter.limit("6/minute")
async def ask_with_photo(request: Request, photo: UploadFile = File(...), subject_slug: str = Form(..., max_length=60),
                         user: CurrentUser = Depends(get_current_user)):
    """-> {question, answer}: what was read from the photo, and the first push towards solving it."""
    data = await photo.read(papers.MAX_PHOTO_BYTES + 1)
    if len(data) > papers.MAX_PHOTO_BYTES:
        raise MasarkError("This photo is too big.", status_code=413)

    def work() -> dict:
        question = photo_question.read(user.uid, data, today_in_tz((db.get_user(user.uid) or {}).get("timezone")))
        return {"question": question, "answer": _ask(user.uid, subject_slug, question)}
    return await run_in_threadpool(work)


def _book(uid: str, slug: str, question: str, history: list[dict]) -> str:
    """What their school book says about the lesson they are asking about; if that is not clear, what the book of their year has."""
    grade = points.grade_key(db.get_user(uid) or {})
    before = " ".join(str(m.get("content") or "")[:300] for m in history[-4:] if m.get("role") == "user")
    found = curriculum.suggest(slug, question, 1, grade) or curriculum.suggest(slug, before, 1, grade)
    if found and books.get(found[0]):
        return books.context(found[0], 3000)
    has = books.scope(slug, grade)
    return f"THE LESSONS OF THEIR SCHOOL BOOK this year (data): stay inside them, with the terms of the book.\n{has}" if has else ""


def _ask(uid: str, slug: str, question: str) -> str:
    enrollments = {e["subject_slug"]: e for e in db.list_enrollments(uid)}
    subject_name = enrollments.get(slug, {}).get("subject_name", slug)

    history = db.get_subject_qa_history(uid, slug)
    style = explain_style.choice(db.get_user(uid))
    answer = subject_qa(subject_name=subject_name, history=history, question=question, style=style, book=_book(uid, slug, question, history))
    if re.search(r"[\u0621-\u064A]{3}", answer):  # an English answer stays English
        answer = teaching.retell(answer, subject=subject_name, lang=style)

    db.append_subject_qa_message(uid, slug, "user", question)
    db.append_subject_qa_message(uid, slug, "model", answer)
    return answer
