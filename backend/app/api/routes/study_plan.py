"""
Weekly study plan (خطة الدراسة):

  GET    /study-plan/current          this week's plan, or null if none yet
  POST   /study-plan/generate         build this week's plan (force=true rebuilds, keeping what you ticked)
  PATCH  /study-plan/tasks/{task_id}  tick / untick one task (?is_done=true|false); also ticks the lecture

How it is built: see app/services/planner/service.py (code schedules, AI understands + explains).
Plans live at users/{uid}/study_plans/{weekStartISO}. Weeks start on Saturday (like progress_service).
Task ids are "<weekStartISO>_<n>", so the PATCH route can find the plan document without a lookup.
"""
from datetime import date

from fastapi import APIRouter, Depends, Request

from app.core.exceptions import NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.models.study_plan import StudyPlanRegenerateRequest, WeeklyStudyPlan
from app.services import firestore_service as db
from app.services import academic, lecture_service, reviews, training
from app.services.planner import adaptive
from app.services.planner.service import build_plan
from app.services.progress_service import _week_bounds
from app.services.schedule_service import today_in_tz

router = APIRouter(prefix="/study-plan", tags=["study-plan"])


@router.get("/current", response_model=WeeklyStudyPlan | None)
@limiter.limit("60/minute")
def get_current_plan(request: Request, user: CurrentUser = Depends(get_current_user)):
    profile = db.get_user(user.uid) or {}
    week_start, _ = _week_bounds(today_in_tz(profile.get("timezone")))
    return db.get_study_plan(user.uid, week_start.isoformat())  # None -> JSON null


@router.get("/changes")
@limiter.limit("60/minute")
def plan_changes(request: Request, user: CurrentUser = Depends(get_current_user)):
    """How many weak topics were found since this week's plan was made: the app offers to update it.
    Separate from /current so opening the plan stays fast."""
    profile = db.get_user(user.uid) or {}
    today = today_in_tz(profile.get("timezone"))
    plan = db.get_study_plan(user.uid, _week_bounds(today)[0].isoformat())
    if not plan:
        return {"new_weaknesses": 0}
    return {"new_weaknesses": adaptive.new_weaknesses(_agenda(user.uid, today, profile), plan, today)}


def _agenda(uid: str, today: date, profile: dict) -> dict:
    """The plan must work even when the academic record can't be read."""
    out: dict = {}
    academic.safely(lambda: out.update(training.agenda(uid, today, profile.get("language", "ar"))))
    return out


@router.post("/generate", response_model=WeeklyStudyPlan)
@limiter.limit("5/minute")
def generate_plan(
    request: Request,
    payload: StudyPlanRegenerateRequest | None = None,
    user: CurrentUser = Depends(get_current_user),
):
    payload = payload or StudyPlanRegenerateRequest()
    profile = db.get_user(user.uid) or {}
    today = today_in_tz(profile.get("timezone"))
    week_start, week_end = _week_bounds(today)
    week_iso = week_start.isoformat()

    existing = db.get_study_plan(user.uid, week_iso)
    if existing and not payload.force:
        return existing

    subjects = db.list_enrollments(user.uid)
    by_subject: dict[str, list[dict]] = {s["id"]: [] for s in subjects}
    for lec in db.list_all_lectures_for_user(user.uid, subjects):
        by_subject[lec["enrollment_id"]].append(lec)

    plan = build_plan(
        uid=user.uid, profile=profile, today=today, week_start=week_start, week_end=week_end,
        subjects=subjects, lectures_by_subject=by_subject, existing=existing,
        extra_notes=payload.extra_notes, agenda=_agenda(user.uid, today, profile) if payload.training else None,
    )
    db.save_study_plan(user.uid, week_iso, plan)
    return plan


@router.patch("/tasks/{task_id}")
@limiter.limit("120/minute")
def toggle_task(
    task_id: str, is_done: bool, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    week_start_iso = task_id.split("_", 1)[0]
    try:
        date.fromisoformat(week_start_iso)
    except ValueError:
        raise NotFoundError("Task not found")
    plan = db.get_study_plan(user.uid, week_start_iso)
    task = next((t for t in (plan or {}).get("tasks", []) if t["id"] == task_id), None)
    if not task:
        raise NotFoundError("Task not found")
    db.update_study_plan_task(user.uid, week_start_iso, task_id, is_done)

    # one source of truth: the lecture's own watch/homework flag follows the plan tick
    eid, lid, kind = task.get("enrollment_id"), task.get("lecture_id"), task.get("kind")
    if eid and lid and kind in ("watch", "homework"):
        lecture = db.get_lecture(user.uid, eid, lid)
        if lecture:
            field = "watch_done" if kind == "watch" else "homework_done"
            if lecture.get(field) is not None and bool(lecture.get(field)) != is_done:
                update = lecture_service.apply_update(lecture, {field: is_done})
                db.update_lecture(user.uid, eid, lid, update)
                lecture_service.recount_subject(user.uid, eid)
                profile = db.get_user(user.uid) or {}
                reviews.after_update(user.uid, eid, lecture, update, today_in_tz(profile.get("timezone")))
    return {"id": task_id, "is_done": is_done}
