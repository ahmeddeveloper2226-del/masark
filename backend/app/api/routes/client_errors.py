"""POST /client-errors: the app and the dashboard say that something failed (services/error_reports.py).
Open to everyone, also before signing in, and answers the same whatever happens."""
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.core.rate_limit import limiter
from app.services import error_reports

router = APIRouter(tags=["ops"])


class ErrorBody(BaseModel):
    source: Literal["app", "dashboard"] = "app"
    where: str = Field("", max_length=300)
    kind: str = Field(min_length=1, max_length=300)
    stack: str = Field("", max_length=6000)
    version: str = Field("", max_length=20)
    platform: str = Field("", max_length=60)


@router.post("/client-errors", status_code=202)
@limiter.limit("10/minute")
def client_error(request: Request, body: ErrorBody):
    error_reports.note(**body.model_dump())
    return {"detail": "thanks"}
