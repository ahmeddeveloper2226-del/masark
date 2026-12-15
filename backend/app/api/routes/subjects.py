"""
Subjects (a subject + its weekly schedule) and the lectures inside them.

  GET    /subjects/catalog                      the built-in Egyptian-curriculum subjects (names, colours, icons)
  GET    /subjects                              my subjects
  POST   /subjects                              add a subject (name + upload days + offline days)
  PATCH  /subjects/{id}                         rename / change the weekly schedule / colour
  DELETE /subjects/{id}                         remove the subject with everything inside it
  GET    /subjects/{id}/lectures                its lectures (with homework due dates)
  POST   /subjects/{id}/lectures                add a lecture: fills a pending slot OR any date, online or offline
  POST   /subjects/{id}/slots/dismiss           "there was no lecture that day"

Weekdays are 0=Monday .. 6=Sunday.
"""
from fastapi import APIRouter, Depends, Request

from app.core.exceptions import ConflictError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.models.lecture import LectureCreate, LectureOut
from app.models.subject import CatalogSubject, SlotDismiss, SubjectCreate, SubjectOut, SubjectUpdate
from app.services import firestore_service as db
from app.services import academic, lecture_service
from app.services import subject_catalog
from app.services.schedule_service import to_lecture_out, today_in_tz

router = APIRouter(prefix="/subjects", tags=["subjects"])

_PUBLIC_FIELDS = set(SubjectOut.model_fields)


def _subject_out(e: dict) -> SubjectOut:
    return SubjectOut(**{k: v for k, v in e.items() if k in _PUBLIC_FIELDS})


def _require_subject(uid: str, enrollment_id: str) -> dict:
    subject = db.get_enrollment(uid, enrollment_id)
    if not subject:
        raise NotFoundError("Subject not found")
    return subject


@router.get("/catalog", response_model=list[CatalogSubject])
@limiter.limit("60/minute")
def get_catalog(request: Request):
    """Public, static: the apps show this as the "pick a subject" list."""
    return [CatalogSubject(subject_slug=c["slug"], name_ar=c["ar"], name_en=c["en"],
                           color_accent=c["color"], icon=c["icon"], tool=c["tool"])
            for c in subject_catalog.CATALOG]


@router.get("", response_model=list[SubjectOut])
@limiter.limit("60/minute")
def list_my_subjects(request: Request, user: CurrentUser = Depends(get_current_user)):
    return [_subject_out(e) for e in db.list_enrollments(user.uid)]


@router.post("", response_model=SubjectOut, status_code=201)
@limiter.limit("20/minute")
def add_subject(payload: SubjectCreate, request: Request, user: CurrentUser = Depends(get_current_user)):
    existing = db.list_enrollments(user.uid)
    taken = {e.get("subject_slug") for e in existing}
    profile = db.get_user(user.uid) or {}
    today = today_in_tz(profile.get("timezone"))
    entry = subject_catalog.get(payload.subject_slug)
    if payload.subject_slug:
        slug = payload.subject_slug
        if slug in taken:
            raise ConflictError("You already added this subject")  # chats are keyed by slug
    else:  # custom subject: the slug is generated
        slug = subject_catalog.unique_custom_slug(payload.subject_name or "", taken)
    name = (payload.subject_name or "").strip()
    if not name:
        name = entry["en" if profile.get("language") == "en" else "ar"] if entry else slug
    doc = {
        "uid": user.uid,
        "subject_name": name,
        "subject_slug": slug,
        "upload_days": payload.upload_days,
        "offline_days": payload.offline_days,
        "start_date": (payload.start_date or today).isoformat(),
        "color_accent": payload.color_accent or subject_catalog.color_for(slug),
        "exam_date": payload.exam_date.isoformat() if payload.exam_date else None,
        "difficulty": payload.difficulty,
        "total_lectures": 0,
        "completed_lectures": 0,
        "dismissed_slots": [],
        "schema_version": 2,
    }
    eid = db.create_enrollment(user.uid, doc)
    if payload.existing_lectures:
        # lectures the student already had: oldest `finished_lectures` are done, the rest are backlog
        lecture_service.seed_existing_lectures(
            user.uid, eid, doc, today, payload.existing_lectures, payload.finished_lectures)
    return _subject_out(db.get_enrollment(user.uid, eid))


@router.patch("/{enrollment_id}", response_model=SubjectOut)
@limiter.limit("30/minute")
def update_subject(
    enrollment_id: str, payload: SubjectUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    _require_subject(user.uid, enrollment_id)
    sent = payload.model_dump(exclude_unset=True)
    clearable = {"exam_date", "difficulty"}  # explicit null clears these; null elsewhere is ignored
    changes = {k: v for k, v in sent.items() if v is not None or k in clearable}
    if changes.get("exam_date") is not None:
        changes["exam_date"] = changes["exam_date"].isoformat()
    if changes:
        db.update_enrollment(user.uid, enrollment_id, changes)
    return _subject_out(db.get_enrollment(user.uid, enrollment_id))


@router.delete("/{enrollment_id}")
@limiter.limit("20/minute")
def remove_subject(enrollment_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _require_subject(user.uid, enrollment_id)
    db.delete_enrollment(user.uid, enrollment_id)
    academic.forget_lectures(user.uid, enrollment_id=enrollment_id)
    return {"detail": "removed"}


@router.get("/{enrollment_id}/lectures", response_model=list[LectureOut])
@limiter.limit("60/minute")
def list_subject_lectures(enrollment_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    subject = _require_subject(user.uid, enrollment_id)
    profile = db.get_user(user.uid) or {}
    today = today_in_tz(profile.get("timezone"))
    raws = db.list_lectures(user.uid, enrollment_id)
    return [to_lecture_out(r, subject, raws, today, language=profile.get("language", "ar")) for r in raws]


@router.post("/{enrollment_id}/lectures", response_model=LectureOut, status_code=201)
@limiter.limit("60/minute")
def add_lecture(
    enrollment_id: str, payload: LectureCreate, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    subject = _require_subject(user.uid, enrollment_id)
    profile = db.get_user(user.uid) or {}
    today = today_in_tz(profile.get("timezone"))
    existing = db.list_lectures(user.uid, enrollment_id)
    doc = {**lecture_service.new_lecture_doc(payload, today, existing),
           **lecture_service.topic_fields(user.uid, payload.topic_ids)}
    lecture_id = db.create_lecture(user.uid, enrollment_id, doc)
    lecture_service.recount_subject(user.uid, enrollment_id)
    raws = db.list_lectures(user.uid, enrollment_id)
    created = next(r for r in raws if r["id"] == lecture_id)
    return to_lecture_out(created, subject, raws, today, language=profile.get("language", "ar"))


@router.post("/{enrollment_id}/slots/dismiss")
@limiter.limit("60/minute")
def dismiss_slot(
    enrollment_id: str, payload: SlotDismiss, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    _require_subject(user.uid, enrollment_id)
    db.dismiss_slot(user.uid, enrollment_id, f"{payload.date.isoformat()}:{payload.type.value}")
    return {"detail": "dismissed"}
