"""Lecture status + the home-tab data (calendar, progress, today)."""
from datetime import date

from fastapi import APIRouter, Depends, Request

from app.core.exceptions import NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.models.lecture import (
    LectureOut, LectureUpdate, MonthBucket, OverallProgress, TodayOut,
)
from app.models.subject import PendingSlot
from app.services import firestore_service as db
from app.services import academic, lecture_service, plan_sync, points, reviews
from app.services.progress_service import build_home_calendar, compute_overall_progress
from app.services.schedule_service import build_today, pending_slots, to_lecture_out, today_in_tz

router = APIRouter(tags=["lectures"])


def _profile_today(uid: str) -> tuple[dict, date]:
    profile = db.get_user(uid) or {}
    return profile, today_in_tz(profile.get("timezone"))


@router.get("/home/calendar", response_model=list[MonthBucket])
@limiter.limit("60/minute")
def get_home_calendar(request: Request, user: CurrentUser = Depends(get_current_user)):
    profile, today = _profile_today(user.uid)
    return build_home_calendar(user.uid, today, language=profile.get("language", "ar"))


@router.get("/home/progress", response_model=OverallProgress)
@limiter.limit("60/minute")
def get_overall_progress(request: Request, user: CurrentUser = Depends(get_current_user)):
    return compute_overall_progress(user.uid)


def _all_by_subject(uid: str) -> tuple[list[dict], dict[str, list[dict]]]:
    subjects = db.list_enrollments(uid)
    by_subject: dict[str, list[dict]] = {s["id"]: [] for s in subjects}
    for lec in db.list_all_lectures_for_user(uid, subjects):
        by_subject[lec["enrollment_id"]].append(lec)
    return subjects, by_subject


@router.get("/home/today", response_model=TodayOut)
@limiter.limit("60/minute")
def get_today(request: Request, user: CurrentUser = Depends(get_current_user)):
    """What the student still has to do: unwatched lectures, undone homework (overdue first)
    and how many scheduled lectures have not been added yet."""
    profile, today = _profile_today(user.uid)
    subjects, by_subject = _all_by_subject(user.uid)
    return build_today(today, subjects, by_subject, language=profile.get("language", "ar"))


@router.get("/slots/pending", response_model=list[PendingSlot])
@limiter.limit("60/minute")
def get_pending_slots(request: Request, user: CurrentUser = Depends(get_current_user)):
    """Scheduled lecture days with no lecture yet ("has it been uploaded?"), newest first."""
    _, today = _profile_today(user.uid)
    subjects, by_subject = _all_by_subject(user.uid)
    out: list[PendingSlot] = []
    for s in subjects:
        out.extend(pending_slots(s["id"], s, by_subject[s["id"]], today))
    out.sort(key=lambda p: (p.date, p.subject_name), reverse=True)
    return out


@router.patch("/subjects/{enrollment_id}/lectures/{lecture_id}", response_model=LectureOut)
@limiter.limit("120/minute")
def update_lecture(
    enrollment_id: str, lecture_id: str, payload: LectureUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    subject = db.get_enrollment(user.uid, enrollment_id)
    if not subject:
        raise NotFoundError("Subject not found")
    current = db.get_lecture(user.uid, enrollment_id, lecture_id)
    if not current:
        raise NotFoundError("Lecture not found")
    changes = payload.model_dump(exclude_unset=True)
    if "title" in changes and not (changes["title"] or "").strip():
        changes["title"] = None  # clearing the title falls back to "Lecture N"
    if "topic_ids" in changes:
        changes.update(lecture_service.topic_fields(user.uid, changes["topic_ids"]))
    update = lecture_service.apply_update(current, changes)
    if update:
        db.update_lecture(user.uid, enrollment_id, lecture_id, update)
    lecture_service.recount_subject(user.uid, enrollment_id)
    profile, today = _profile_today(user.uid)
    reviews.after_update(user.uid, enrollment_id, current, update, today)  # points + spaced review
    if "topic_ids" in changes or "title" in changes:
        # earlier answers about this lecture follow it to its (new) topics
        academic.safely(academic.retag_lecture, user.uid, {**current, **update})
    # ticking a lecture also ticks the matching task of this week's AI plan
    for field, kind in (("watch_done", "watch"), ("homework_done", "homework")):
        if field in update and (field in changes or "homework_status" in changes):
            plan_sync.mark_plan_tasks(user.uid, profile.get("timezone"), enrollment_id, lecture_id,
                                      kind, bool(update[field]), today)
    raws = db.list_lectures(user.uid, enrollment_id)
    fresh = next(r for r in raws if r["id"] == lecture_id)
    return to_lecture_out(fresh, subject, raws, today, language=profile.get("language", "ar"))


@router.delete("/subjects/{enrollment_id}/lectures/{lecture_id}")
@limiter.limit("60/minute")
def delete_lecture(
    enrollment_id: str, lecture_id: str, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    if not db.get_enrollment(user.uid, enrollment_id):
        raise NotFoundError("Subject not found")
    if not db.get_lecture(user.uid, enrollment_id, lecture_id):
        raise NotFoundError("Lecture not found")
    db.delete_lecture(user.uid, enrollment_id, lecture_id)
    academic.forget_lectures(user.uid, lecture_id=lecture_id)
    lecture_service.recount_subject(user.uid, enrollment_id)
    points.revoke(user.uid, f"lecture:{lecture_id}")
    return {"detail": "deleted"}
