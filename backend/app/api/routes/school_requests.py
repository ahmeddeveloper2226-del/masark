"""
A school asks to use Masark; the owner of Masark answers (services/school_requests.py).

  POST   /school-requests                    open to everybody: school, city, person, job, phone, note
  GET    /owner/schools                      {waiting, refused, schools}
  POST   /owner/schools                      {name, city}: a school the owner knows already
  POST   /owner/school-requests/{id}/approve | /refuse
  POST   /owner/schools/{sid}/code           a new code for an administrator; the one before stops working
  PUT    /owner/schools/{sid}/paused         {on}

To everybody but the owner, /owner does not exist (404).
"""
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, Field
from slowapi.util import get_remote_address

from app.core.exceptions import NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import school_requests

router = APIRouter(tags=["school requests"])


def _visitor(request: Request) -> str:
    """Through the tunnel every visitor has the same address; Cloudflare says who it really is."""
    return "visitor:" + (request.headers.get("cf-connecting-ip") or get_remote_address(request))


def owner(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if not school_requests.is_owner(user):
        raise NotFoundError("Not found")
    return user


class RequestBody(BaseModel):
    school: str = Field(min_length=3, max_length=80)
    city: str = Field(min_length=2, max_length=60)
    person: str = Field(min_length=2, max_length=80)
    job: str = Field(min_length=2, max_length=60)
    phone: str = Field(min_length=7, max_length=30)
    note: str = Field("", max_length=500)
    website: str = Field("", max_length=200)  # a field people never see: only a program fills it in


@router.post("/school-requests", status_code=201)
@limiter.limit("5/hour", key_func=_visitor)
def ask(body: RequestBody, request: Request, later: BackgroundTasks):
    if not body.website:
        r = school_requests.ask(body.model_dump())
        if r:
            later.add_task(school_requests.tell_owner, r)
    return {"detail": "received"}


@router.get("/owner/schools")
@limiter.limit("60/minute")
def listing(request: Request, user: CurrentUser = Depends(owner)):
    return school_requests.listing()


class SchoolBody(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    city: str = Field("", max_length=60)


@router.post("/owner/schools", status_code=201)
@limiter.limit("20/minute")
def add(body: SchoolBody, request: Request, user: CurrentUser = Depends(owner)):
    return school_requests.add(body.name, body.city)


@router.post("/owner/school-requests/{rid}/approve")
@limiter.limit("30/minute")
def approve(rid: str, request: Request, user: CurrentUser = Depends(owner)):
    return school_requests.approve(rid)


@router.post("/owner/school-requests/{rid}/refuse")
@limiter.limit("30/minute")
def refuse(rid: str, request: Request, user: CurrentUser = Depends(owner)):
    school_requests.refuse(rid)
    return {"detail": "refused"}


@router.post("/owner/schools/{sid}/code")
@limiter.limit("20/minute")
def new_code(sid: str, request: Request, user: CurrentUser = Depends(owner)):
    return school_requests.new_admin_code(sid)


class PauseBody(BaseModel):
    on: bool


@router.put("/owner/schools/{sid}/paused")
@limiter.limit("30/minute")
def pause(sid: str, body: PauseBody, request: Request, user: CurrentUser = Depends(owner)):
    return school_requests.pause(sid, body.on)
