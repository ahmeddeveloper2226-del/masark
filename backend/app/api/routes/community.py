"""
The students' community (one per grade): summaries and explanations, photos, PDFs, comments,
"this helped me", the weekly vote for the best post in each subject and its hall of fame.

  GET    /community/subjects                     the catalog subjects (picker)
  GET    /community/spaces?subject=              the topics of a subject that have posts
  GET    /community/me                           what I gave the others
  GET    /community/posts?subject=&topic=&kind=&q=&files=&days=&only=open|picked&sort=new|top&mine=&offset=
  POST   /community/posts                        {subject_slug, topic_id, lesson, kind, text, attachment_ids}
  GET    /community/posts/{id}
  PATCH  /community/posts/{id}                   {lesson, text, topic_id}  author only
  DELETE /community/posts/{id}                   author only
  POST   /community/posts/{id}/helpful           toggle
  POST   /community/posts/{id}/vote              my one vote this week in that subject (toggle / move)
  POST   /community/posts/{id}/report            {reason}
  GET    /community/posts/{id}/comments
  POST   /community/posts/{id}/comments          {text}
  DELETE /community/posts/{id}/comments/{cid}
  POST   /community/posts/{id}/comments/{cid}/report
  POST   /community/posts/{id}/comments/{cid}/answer    the asker: this one solved it
  GET    /community/best?subject=                this week's race + last week's winners + hall of fame
  POST   /community/users/{uid}/block        hide a student's posts and comments (DELETE = unblock)
  POST   /community/files                        multipart "file": a photo or a PDF
  GET    /community/files/{id}                   the file (random 128-bit id)
"""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.exceptions import NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import access, community, file_store, moderation, points, subject_catalog
from app.services import firestore_service as db
from app.services.schedule_service import today_in_tz

router = APIRouter(prefix="/community", tags=["community"])


def _ctx(uid: str) -> tuple[dict, str, str, date]:
    profile = db.get_user(uid) or {}
    if access.role_of(profile) != "student":
        raise NotFoundError("The community is for students")
    return profile, points.grade_key(profile), profile.get("language", "ar"), today_in_tz(profile.get("timezone"))


class PostBody(BaseModel):
    subject_slug: str = Field(min_length=1, max_length=40)
    lesson: str = Field(min_length=1, max_length=160)
    kind: Literal["summary", "explanation", "note", "question"] = "summary"
    topic_id: str | None = Field(default=None, max_length=120)
    text: str = Field(default="", max_length=8000)
    attachment_ids: list[str] = Field(default_factory=list, max_length=community.MAX_ATTACHMENTS)


class EditBody(BaseModel):
    lesson: str | None = Field(default=None, max_length=160)
    text: str | None = Field(default=None, max_length=8000)
    topic_id: str | None = Field(default=None, max_length=120)


class TextBody(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ReportBody(BaseModel):
    reason: str = Field(default="", max_length=200)


@router.get("/subjects")
@limiter.limit("60/minute")
def subjects(request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, lang, _ = _ctx(user.uid)
    return {"grade": grade, "subjects": [
        {"slug": c["slug"], "name": c["ar" if lang == "ar" else "en"], "color": c["color"]}
        for c in subject_catalog.CATALOG]}


@router.get("/spaces")
@limiter.limit("60/minute")
def spaces(request: Request, subject: str = Query(max_length=40), user: CurrentUser = Depends(get_current_user)):
    _, grade, lang, _ = _ctx(user.uid)
    return community.spaces(user.uid, grade, lang, subject)


@router.get("/me")
@limiter.limit("60/minute")
def my_contributions(request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, _ = _ctx(user.uid)
    return community.contributions(user.uid, grade)


@router.get("/posts")
@limiter.limit("90/minute")
def list_posts(
    request: Request,
    subject: str | None = None,
    kind: str | None = None,
    q: str | None = Query(default=None, max_length=80),
    sort: Literal["new", "top"] = "new",
    mine: bool = False,
    offset: int = Query(default=0, ge=0, le=2000),
    topic: str | None = Query(default=None, max_length=120),
    files: Literal["image", "pdf"] | None = None,
    days: int | None = Query(default=None, ge=1, le=365),
    only: Literal["open", "picked"] | None = None,
    user: CurrentUser = Depends(get_current_user),
):
    _, grade, lang, today = _ctx(user.uid)
    return community.feed(user.uid, grade, lang, today, subject, kind, q, sort, mine, offset, topic=topic, files=files, days=days, only=only)


@router.post("/posts")
@limiter.limit("10/minute")
def create_post(body: PostBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    profile, grade, lang, today = _ctx(user.uid)
    return community.create_post(user.uid, profile, grade, lang, today, subject_slug=body.subject_slug,
                                 lesson=body.lesson, kind=body.kind, text=body.text,
                                 attachment_ids=body.attachment_ids, topic_id=body.topic_id)


@router.patch("/posts/{post_id}")
@limiter.limit("20/minute")
def edit_post(post_id: str, body: EditBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, lang, today = _ctx(user.uid)
    return community.edit_post(user.uid, grade, lang, today, post_id, lesson=body.lesson, text=body.text, topic_id=body.topic_id)


@router.get("/posts/{post_id}")
@limiter.limit("90/minute")
def get_post(post_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, lang, today = _ctx(user.uid)
    return community.get_post(user.uid, grade, lang, today, post_id)


@router.delete("/posts/{post_id}")
@limiter.limit("20/minute")
def delete_post(post_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, _ = _ctx(user.uid)
    community.delete_post(user.uid, grade, post_id)
    return {"detail": "deleted"}


@router.post("/posts/{post_id}/helpful")
@limiter.limit("60/minute")
def helpful(post_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, today = _ctx(user.uid)
    return community.toggle_helpful(user.uid, grade, post_id, today)


@router.post("/posts/{post_id}/vote")
@limiter.limit("30/minute")
def vote(post_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, today = _ctx(user.uid)
    return community.vote(user.uid, grade, post_id, today)


@router.post("/posts/{post_id}/report")
@limiter.limit("10/minute")
def report(post_id: str, body: ReportBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, _ = _ctx(user.uid)
    return community.report(user.uid, grade, post_id, body.reason)


@router.get("/posts/{post_id}/comments")
@limiter.limit("90/minute")
def comments(post_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, _ = _ctx(user.uid)
    return community.comments(user.uid, grade, post_id)


@router.post("/posts/{post_id}/comments")
@limiter.limit("20/minute")
def add_comment(post_id: str, body: TextBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    profile, grade, _, _ = _ctx(user.uid)
    return community.add_comment(user.uid, profile, grade, post_id, body.text)


@router.delete("/posts/{post_id}/comments/{comment_id}")
@limiter.limit("30/minute")
def delete_comment(post_id: str, comment_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, _ = _ctx(user.uid)
    return community.delete_comment(user.uid, grade, post_id, comment_id)


@router.post("/posts/{post_id}/comments/{comment_id}/report")
@limiter.limit("10/minute")
def report_comment(post_id: str, comment_id: str, body: ReportBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, _ = _ctx(user.uid)
    return community.report(user.uid, grade, post_id, body.reason, comment_id)


@router.post("/posts/{post_id}/comments/{comment_id}/answer")
@limiter.limit("20/minute")
def choose_answer(post_id: str, comment_id: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    _, grade, _, today = _ctx(user.uid)
    return community.choose_answer(user.uid, grade, post_id, comment_id, today)


@router.post("/users/{other_uid}/block")
@limiter.limit("20/minute")
def block_user(other_uid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    """Hide everything from (and to) this student. Also part of the App Store rules for user content."""
    moderation.block(user.uid, other_uid)
    return {"blocked": True}


@router.delete("/users/{other_uid}/block")
@limiter.limit("20/minute")
def unblock_user(other_uid: str, request: Request, user: CurrentUser = Depends(get_current_user)):
    moderation.unblock(user.uid, other_uid)
    return {"blocked": False}


@router.get("/best")
@limiter.limit("60/minute")
def best(request: Request, subject: str | None = None, user: CurrentUser = Depends(get_current_user)):
    _, grade, lang, today = _ctx(user.uid)
    return community.best_of_week(user.uid, grade, lang, today, subject)


@router.post("/files")
@limiter.limit("30/minute")
async def upload(request: Request, file: UploadFile = File(...), user: CurrentUser = Depends(get_current_user)):
    _, _, _, today = _ctx(user.uid)
    data = await file.read(file_store.MAX_PDF_BYTES + 1)
    return file_store.save(user.uid, data, file.filename or "", today.isoformat())


@router.get("/files/{file_id}")
@limiter.limit("240/minute")
def get_file(file_id: str, request: Request):
    """Public by its unguessable id, so the app can show images and open PDFs directly."""
    m = file_store.meta(file_id)
    if not m:
        raise NotFoundError("File not found")
    path = file_store.path_of(file_id, m)
    if not path.exists():
        raise NotFoundError("File not found")
    return FileResponse(path, media_type=m.get("mime"), filename=m.get("name"),
                        content_disposition_type="inline",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})
