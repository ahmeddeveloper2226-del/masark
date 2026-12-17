"""
Learning features that build on the lectures:

  GET    /me/points                          my points, rank in my grade, tier progress
  PATCH  /me/leaderboard                     {"hidden": bool} show / hide me on leaderboards
  GET    /leaderboard?scope=grade|all|class&period=week|month|all&by=all|learning|progress|community&subject=&class_id=

  GET    /reviews/due                        spaced reviews due today
  POST   /subjects/{e}/lectures/{l}/review/questions   3 questions from my own explanation + notes
  POST   /subjects/{e}/lectures/{l}/review/grade       grade one answer (a miss -> weak spot)
  POST   /subjects/{e}/lectures/{l}/review/complete    {"score": 0..1} -> next review date

  GET    /weak-spots?enrollment_id=          open weak spots (+ count per subject)
  POST   /weak-spots/{id}/answer             practise one; right twice in a row = fixed
  DELETE /weak-spots/{id}                    "I know this now"

  GET    /catch-up                           am I behind? + my catch-up plan with live progress
  POST   /catch-up                           {"days": 7} build a new catch-up plan
  DELETE /catch-up
"""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.core.exceptions import AIServiceError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import academic, catch_up, classroom, explain_style, material, points, reviews, weak_spots
from app.services import firestore_service as db
from app.services.groq_service import lecture_quiz_grade, lecture_quiz_questions
from app.services.schedule_service import display_title, lecture_completed, today_in_tz

router = APIRouter(tags=["learning"])


def _ctx(uid: str) -> tuple[dict, date, str]:
    profile = db.get_user(uid) or {}
    return profile, today_in_tz(profile.get("timezone")), profile.get("language", "ar")


# ----------------------------------------------------------------------------- points
class HiddenBody(BaseModel):
    hidden: bool


@router.get("/me/points")
@limiter.limit("60/minute")
def my_points(request: Request, user: CurrentUser = Depends(get_current_user)):
    return points.summary(user.uid)


@router.patch("/me/leaderboard")
@limiter.limit("20/minute")
def set_leaderboard_visibility(body: HiddenBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    db.set_user_fields(user.uid, {"leaderboard_hidden": body.hidden})
    points.refresh_card(user.uid)
    return {"hidden": body.hidden}


@router.get("/leaderboard")
@limiter.limit("60/minute")
def get_leaderboard(
    request: Request,
    scope: Literal["grade", "all", "class"] = "grade",
    period: Literal["week", "month", "all"] = "week",
    by: Literal["all", "learning", "progress", "community"] = "all",
    subject: str | None = Query(default=None, max_length=40),
    class_id: str = Query(default="", max_length=40),
    user: CurrentUser = Depends(get_current_user),
):
    only = None
    if scope == "class":
        if not class_id or not classroom.member(class_id, user.uid):
            raise NotFoundError("Class not found")
        only = {m["student"] for m in classroom.members(class_id)}
    return points.leaderboard(user.uid, scope, period, by=by, subject=subject, only=only)


# ----------------------------------------------------------------------------- spaced review
class GradeBody(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    answer: str = Field(min_length=1, max_length=2000)


class CompleteBody(BaseModel):
    score: float = Field(ge=0, le=1)
    self_rated: bool = False  # the student rated themself (no questions): weak evidence, and marked so


class AnswerBody(BaseModel):
    answer: str = Field(min_length=1, max_length=2000)


def _lecture_ctx(uid: str, eid: str, lid: str) -> tuple[dict, dict]:
    enrollment = db.get_enrollment(uid, eid)
    lecture = db.get_lecture(uid, eid, lid)
    if not enrollment or not lecture:
        raise NotFoundError("Lecture not found")
    return enrollment, lecture


@router.get("/reviews/due")
@limiter.limit("60/minute")
def reviews_due(request: Request, user: CurrentUser = Depends(get_current_user)):
    _, today, lang = _ctx(user.uid)
    return reviews.due_reviews(user.uid, today, lang)


@router.post("/subjects/{enrollment_id}/lectures/{lecture_id}/review/questions")
@limiter.limit("10/minute")
def review_questions(enrollment_id: str, lecture_id: str, request: Request,
                     user: CurrentUser = Depends(get_current_user)):
    enrollment, lecture = _lecture_ctx(user.uid, enrollment_id, lecture_id)
    _, _, lang = _ctx(user.uid)
    history = material.of_lecture(user.uid, enrollment_id, lecture_id)
    if not any(m["role"] == "user" for m in history):
        return {"mode": "self", "questions": []}  # nothing written about it yet: honest self-rating
    try:
        qs = lecture_quiz_questions(
            subject_name=enrollment.get("subject_name") or enrollment.get("subject_slug", ""),
            lecture_title=display_title(lecture, lang), history=history, lang_hint=explain_style.choice(db.get_user(user.uid)))
    except (AIServiceError, ValueError):
        return {"mode": "self", "questions": [], "ai_unavailable": True}
    return {"mode": "quiz", "questions": qs[:3]}


@router.post("/subjects/{enrollment_id}/lectures/{lecture_id}/review/grade")
@limiter.limit("30/minute")
def review_grade(enrollment_id: str, lecture_id: str, body: GradeBody, request: Request,
                 user: CurrentUser = Depends(get_current_user)):
    enrollment, lecture = _lecture_ctx(user.uid, enrollment_id, lecture_id)
    _, _, lang = _ctx(user.uid)
    verdict, feedback = lecture_quiz_grade(
        subject_name=enrollment.get("subject_name") or enrollment.get("subject_slug", ""),
        lecture_title=display_title(lecture, lang), history=material.of_lecture(user.uid, enrollment_id, lecture_id),
        question=body.question, answer=body.answer, lang_hint=explain_style.choice(db.get_user(user.uid)))
    weak_spots.record(user.uid, enrollment=enrollment, lecture=lecture, question=body.question,
                      answer=body.answer, verdict=verdict, feedback=feedback)
    _, today, _ = _ctx(user.uid)
    academic.safely(academic.add_item, user.uid, f"review-{lecture_id}-{today.isoformat()}",
                    academic.lecture_meta(enrollment, lecture, kind="review", source="masark_review"),
                    {"question": body.question, "answer": body.answer, "verdict": verdict, "feedback": feedback})
    return {"verdict": verdict, "feedback": feedback}


@router.post("/subjects/{enrollment_id}/lectures/{lecture_id}/review/complete")
@limiter.limit("30/minute")
def review_complete(enrollment_id: str, lecture_id: str, body: CompleteBody, request: Request,
                    user: CurrentUser = Depends(get_current_user)):
    enrollment, lecture = _lecture_ctx(user.uid, enrollment_id, lecture_id)
    if not lecture_completed(lecture):
        raise NotFoundError("Only finished lectures are reviewed")
    _, today, _ = _ctx(user.uid)
    if body.self_rated:
        academic.safely(academic.record, user.uid,
                        academic.lecture_meta(enrollment, lecture, kind="review", source="self_rating"),
                        [{"question": "self-rating", "score": body.score, "verified": "student"}],
                        f"self-{lecture_id}-{today.isoformat()}")
    return reviews.complete_review(user.uid, enrollment_id, lecture_id, body.score, today)


# ----------------------------------------------------------------------------- weak spots
@router.get("/weak-spots")
@limiter.limit("60/minute")
def list_weak_spots(request: Request, enrollment_id: str | None = Query(default=None),
                    user: CurrentUser = Depends(get_current_user)):
    spots = weak_spots.list_open(user.uid, enrollment_id)
    subjects: dict[str, dict] = {}
    for s in weak_spots.list_open(user.uid):
        e = s.get("enrollment_id") or ""
        row = subjects.setdefault(e, {"enrollment_id": e, "subject_name": s.get("subject_name"),
                                      "subject_slug": s.get("subject_slug"),
                                      "color_accent": s.get("color_accent"), "count": 0})
        row["count"] += 1
    return {
        "subjects": sorted(subjects.values(), key=lambda r: -r["count"]),
        "spots": [{k: s.get(k) for k in ("id", "enrollment_id", "subject_name", "subject_slug", "color_accent",
                                         "lecture_id", "lecture_title", "work_kind", "question", "answer", "feedback",
                                         "verdict", "hits", "misses")} | {"needed": weak_spots.FIX_AFTER}
                  for s in spots],
    }


@router.post("/weak-spots/{spot_id}/answer")
@limiter.limit("30/minute")
def answer_weak_spot(spot_id: str, body: AnswerBody, request: Request,
                     user: CurrentUser = Depends(get_current_user)):
    spot = weak_spots.get(user.uid, spot_id)
    if not spot:
        raise NotFoundError("Not found")
    _, _, lang = _ctx(user.uid)
    eid, lid = spot.get("enrollment_id"), spot.get("lecture_id")
    history = material.of_lecture(user.uid, eid, lid) if eid and lid and db.get_lecture(user.uid, eid, lid) else []
    verdict, feedback = lecture_quiz_grade(
        subject_name=spot.get("subject_name") or "", lecture_title=spot.get("lecture_title") or "",
        history=history, question=spot.get("question") or "", answer=body.answer, lang_hint=explain_style.choice(db.get_user(user.uid)))
    lecture = db.get_lecture(user.uid, eid, lid) if eid and lid else None
    if lecture:
        _, today, _ = _ctx(user.uid)
        enrollment = {"id": eid, "subject_slug": spot.get("subject_slug"), "subject_name": spot.get("subject_name")}
        academic.safely(academic.add_item, user.uid, f"practice-{lid}-{today.isoformat()}",
                        academic.lecture_meta(enrollment, lecture, kind="practice", source="masark_practice"),
                        {"question": spot.get("question") or "", "answer": body.answer, "verdict": verdict,
                         "feedback": feedback})
    elif spot.get("topic_ids"):  # from a paper that belongs to no lecture
        today = _ctx(user.uid)[1]
        academic.safely(academic.add_item, user.uid, f"practice-{spot['source']}-{today.isoformat()}", {
            "kind": "practice", "source": "masark_practice", "title": spot.get("lecture_title") or "", "subject_slug": spot.get("subject_slug"),
            "subject_name": spot.get("subject_name"), "enrollment_id": eid, "topic_ids": spot["topic_ids"]},
            {"question": spot.get("question") or "", "answer": body.answer, "verdict": verdict, "feedback": feedback,
             "topic_ids": spot["topic_ids"]})
    return weak_spots.apply_answer(user.uid, spot_id, body.answer, verdict, feedback)


@router.delete("/weak-spots/{spot_id}")
@limiter.limit("30/minute")
def dismiss_weak_spot(spot_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    if not weak_spots.get(user.uid, spot_id):
        raise NotFoundError("Not found")
    weak_spots.dismiss(user.uid, spot_id)
    return {"detail": "dismissed"}


# ----------------------------------------------------------------------------- catch-up
class CatchUpBody(BaseModel):
    days: int = Field(7, ge=3, le=14)


@router.get("/catch-up")
@limiter.limit("60/minute")
def get_catch_up(request: Request, user: CurrentUser = Depends(get_current_user)):
    _, today, _ = _ctx(user.uid)
    return catch_up.view(user.uid, today)


@router.post("/catch-up")
@limiter.limit("10/minute")
def make_catch_up(body: CatchUpBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, today, _ = _ctx(user.uid)
    return catch_up.build(user.uid, today, body.days)


@router.delete("/catch-up")
@limiter.limit("10/minute")
def drop_catch_up(request: Request, user: CurrentUser = Depends(get_current_user)):
    catch_up.cancel(user.uid)
    return {"detail": "deleted"}
