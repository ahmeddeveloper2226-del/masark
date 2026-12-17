"""
The people's side of a partner (Sahahly): the student who connects, and the teacher who connects a class.

  GET    /connections                               the partners that are on: am I connected, who asks me
  POST   /connections/{partner}/code                a one-time code (48 hours) to give to the partner
  DELETE /connections/{partner}?delete_results=     end it; keep or delete what already arrived
  POST   /connections/invites/{id}                  {accept}: my teacher's class asked me

  GET    /teacher/classes/{cid}/partners/{partner}              the connection and who is who
  POST   /teacher/classes/{cid}/partners/{partner}/code
  PUT    /teacher/classes/{cid}/partners/{partner}/rows/{row}   {student | null}
  DELETE /teacher/classes/{cid}/partners/{partner}

  GET    /teacher/classes/{cid}/orders                          what can be ordered from Sahahly now, and my orders
  POST   /teacher/classes/{cid}/orders                          {service: materials | assistants, ...}
  DELETE /teacher/orders/{id}                                   cancel it, or end the assistants service
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.routes.teacher import Teacher, teacher
from app.core.exceptions import MasarkError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import access, classroom, partner_orders, partners
from app.services import firestore_service as db

router = APIRouter(tags=["connections"])
Partner = Literal["sahahly"]


def _student(uid: str) -> dict:
    me = db.get_user(uid) or {}
    if access.role_of(me) != "student":
        raise MasarkError("Only student accounts connect here.", status_code=403)
    return me


@router.get("/connections")
@limiter.limit("60/minute")
def connections(request: Request, user: CurrentUser = Depends(get_current_user)):
    return partners.mine(user.uid, _student(user.uid).get("language", "ar"))


@router.post("/connections/{partner}/code", status_code=201)
@limiter.limit("10/minute")
def code(partner: Partner, request: Request, user: CurrentUser = Depends(get_current_user)):
    _student(user.uid)
    return partners.student_code(user.uid, partner)


@router.delete("/connections/{partner}")
@limiter.limit("10/minute")
def disconnect(partner: Partner, request: Request, delete_results: bool = False, user: CurrentUser = Depends(get_current_user)):
    _student(user.uid)
    partners.disconnect(user.uid, partner, delete_results)
    return {"detail": "ended"}


class AnswerBody(BaseModel):
    accept: bool


@router.post("/connections/invites/{invite}")
@limiter.limit("20/minute")
def answer(invite: str, body: AnswerBody, request: Request, user: CurrentUser = Depends(get_current_user)):
    me = _student(user.uid)
    partners.answer(user.uid, invite, body.accept)
    return partners.mine(user.uid, me.get("language", "ar"))


class MatchBody(BaseModel):
    student: str | None = Field(default=None, max_length=160)


@router.get("/teacher/classes/{cid}/partners/{partner}")
@limiter.limit("60/minute")
def class_view(cid: str, partner: Partner, request: Request, user: Teacher = Depends(teacher)):
    return partners.class_view(user.uid, cid, partner)


@router.post("/teacher/classes/{cid}/partners/{partner}/code", status_code=201)
@limiter.limit("10/minute")
def class_code(cid: str, partner: Partner, request: Request, user: Teacher = Depends(teacher)):
    return partners.class_code(user.uid, cid, partner)


@router.put("/teacher/classes/{cid}/partners/{partner}/rows/{row}")
@limiter.limit("120/minute")
def match(cid: str, partner: Partner, row: str, body: MatchBody, request: Request, user: Teacher = Depends(teacher)):
    partners.match(user.uid, cid, partner, row, body.student)
    return partners.class_view(user.uid, cid, partner)


@router.delete("/teacher/classes/{cid}/partners/{partner}")
@limiter.limit("10/minute")
def end_class(cid: str, partner: Partner, request: Request, user: Teacher = Depends(teacher)):
    partners.end_class(user.uid, cid, partner)
    return {"detail": "ended"}


# ----------------------------------------------------------------------------- ordering
class OrderBody(BaseModel):
    service: Literal["materials", "assistants"]
    kind: Literal["homework", "exam", "classified"] = "homework"
    topics: list[str] = Field(default_factory=list, max_length=10)
    questions: int | None = Field(None, ge=1, le=60)
    difficulty: Literal["mixed", "easy", "medium", "hard"] = "mixed"
    needed_by: date | None = None
    tasks: list[Literal["follow_up", "questions", "marking", "parents", "operations"]] = Field(default_factory=list)
    phone: str = Field("", max_length=30)
    hours: str = Field("", max_length=300)
    start: date | None = None
    notes: str = Field("", max_length=1500)


@router.get("/teacher/classes/{cid}/orders")
@limiter.limit("60/minute")
def orders(cid: str, request: Request, user: Teacher = Depends(teacher)):
    return partner_orders.overview(user.uid, cid, "sahahly")


@router.post("/teacher/classes/{cid}/orders", status_code=201)
@limiter.limit("10/minute")
def order(cid: str, body: OrderBody, request: Request, user: Teacher = Depends(teacher)):
    partner_orders.create(user.uid, "sahahly", classroom.get_class(user.uid, cid), body.service, body.model_dump())
    return partner_orders.overview(user.uid, cid, "sahahly")


@router.delete("/teacher/orders/{oid}")
@limiter.limit("10/minute")
def cancel_order(oid: str, request: Request, user: Teacher = Depends(teacher)):
    partner_orders.cancel(user.uid, oid)
    return {"detail": "closed"}
