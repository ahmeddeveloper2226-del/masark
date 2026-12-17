"""
The door for a partner's SERVER (Sahahly). Not for people: there is no login, every request is signed.

  X-Partner: sahahly
  X-Timestamp: unix seconds, at most 5 minutes off
  X-Signature: v1=hex(HMAC-SHA256(secret, timestamp + "\\n" + METHOD + "\\n" + path?query + "\\n" + body))

  GET    /partner/v1/ping
  GET    /partner/v1/subjects                       subjects and topics, with their exam syllabus references
  POST   /partner/v1/links          {code, student_ref}      a student's code -> a link
  GET    /partner/v1/links/{link}                            active | ended
  DELETE /partner/v1/links/{link}
  POST   /partner/v1/classes        {code}                   a teacher's code -> a class
  PUT    /partner/v1/classes/{class}/roster {students: [{student_ref, name}]}
  GET    /partner/v1/classes/{class}/roster                  how far each one is, and their link once they agreed
  PUT    /partner/v1/results/{id}   ?dry_run=true            a corrected, reviewed paper (the same id again replaces it)
  DELETE /partner/v1/results/{id}

The guide for the partner's developers: docs/SAHAHLY_INTEGRATION.md. With no secret in backend/.env all of it is 404.
"""
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Header, Path, Request
from pydantic import BaseModel, Field, field_validator

from app.core.exceptions import MasarkError, NotFoundError
from app.core.rate_limit import limiter
from app.services import curriculum, partners, subject_catalog

router = APIRouter(prefix="/partner/v1", tags=["partner"])
MAX_BODY = 512 * 1024
ResultId = Path(pattern=r"^[A-Za-z0-9._-]{1,120}$")


async def partner(request: Request, x_partner: str = Header(""), x_timestamp: str = Header(""), x_signature: str = Header("")) -> str:
    name = x_partner.strip().lower()
    if not any(partners.enabled(p) for p in partners.PARTNERS):
        raise NotFoundError("Not found")
    body = await request.body()
    if len(body) > MAX_BODY:
        raise MasarkError("This request is too big.", status_code=413)
    path = request.scope.get("raw_path", request.url.path.encode()).decode("latin-1").split("?")[0] + (f"?{request.url.query}" if request.url.query else "")
    partners.verify(name, x_timestamp, x_signature, request.method, path, body)
    return name


class LinkBody(BaseModel):
    code: str = Field(min_length=10, max_length=24)
    student_ref: str = Field(min_length=1, max_length=120)


class ClassBody(BaseModel):
    code: str = Field(min_length=10, max_length=24)


class RosterRow(BaseModel):
    student_ref: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)


class RosterBody(BaseModel):
    students: list[RosterRow] = Field(max_length=partners.MAX_ROSTER)


class Question(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    number: str | None = Field(None, max_length=20)
    question: str | None = Field(None, max_length=4000)
    answer: str | None = Field(None, max_length=4000)
    marks: float = Field(ge=0, le=1000)
    max_marks: float = Field(gt=0, le=1000)
    feedback: str | None = Field(None, max_length=4000)
    topics: list[str] = Field(default_factory=list, max_length=10)
    mistake: str | None = Field(None, max_length=40)


class ResultBody(BaseModel):
    link: str = Field(min_length=8, max_length=60)
    kind: Literal["exam", "homework", "quiz", "mock", "assignment"]
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=2, max_length=80)
    date: date
    reviewed_by: Literal["teacher", "team"]
    updated_at: datetime
    total: float | None = Field(None, ge=0)
    questions: list[Question] = Field(min_length=1, max_length=partners.MAX_QUESTIONS)

    @field_validator("updated_at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return (v if v.tzinfo else v.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


@router.get("/ping")
@limiter.limit("60/minute")
def ping(request: Request, name: str = Depends(partner)):
    return {"partner": name, "api": "v1", "time": datetime.now(timezone.utc)}


@router.get("/subjects")
@limiter.limit("30/minute")
def subjects(request: Request, name: str = Depends(partner)):
    return [{"subject": c["slug"], "name": c["en"],
             "topics": [{"id": t["id"], "name": t["en"], "unit": t["unit_en"], "syllabus": t["codes"]} for t in curriculum.all_for(c["slug"])]}
            for c in subject_catalog.CATALOG]


@router.post("/links", status_code=201)
@limiter.limit("60/minute")
def open_link(body: LinkBody, request: Request, name: str = Depends(partner)):
    return partners.open_link(name, body.code, body.student_ref)


@router.get("/links/{link}")
@limiter.limit("600/minute")
def link_status(link: str, request: Request, name: str = Depends(partner)):
    return partners._link_out(partners.get_link(name, link))


@router.delete("/links/{link}")
@limiter.limit("120/minute")
def close_link(link: str, request: Request, name: str = Depends(partner)):
    partners.end_link(partners.get_link(name, link))
    return {"link": link, "status": "ended"}


@router.post("/classes", status_code=201)
@limiter.limit("60/minute")
def open_class(body: ClassBody, request: Request, name: str = Depends(partner)):
    return partners.open_class(name, body.code)


@router.put("/classes/{kid}/roster")
@limiter.limit("60/minute")
def put_roster(kid: str, body: RosterBody, request: Request, name: str = Depends(partner)):
    return partners.put_roster(name, kid, [s.model_dump() for s in body.students])


@router.get("/classes/{kid}/roster")
@limiter.limit("120/minute")
def get_roster(kid: str, request: Request, name: str = Depends(partner)):
    return partners.roster_out(name, kid)


@router.put("/results/{result_id}")
@limiter.limit("600/minute")
def put_result(body: ResultBody, request: Request, result_id: str = ResultId, dry_run: bool = False, name: str = Depends(partner)):
    data = body.model_dump()
    data["kind"] = "homework" if body.kind in ("homework", "assignment") else "exam"
    return partners.put_result(name, result_id, data, dry_run=dry_run)


@router.delete("/results/{result_id}")
@limiter.limit("120/minute")
def delete_result(request: Request, result_id: str = ResultId, name: str = Depends(partner)):
    partners.delete_result(name, result_id)
    return {"result": result_id, "state": "deleted"}
