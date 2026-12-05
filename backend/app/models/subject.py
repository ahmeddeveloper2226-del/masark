from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

# Weekday convention used EVERYWHERE in the API and in Firestore:
#   0 = Monday ... 6 = Sunday   (Python's date.weekday()).
# The apps may display weeks starting on Saturday, but they must send and
# receive these numbers. (v1 mixed Saturday=0 in the UI with Monday=0 in the
# backend, which shifted every "off day" by two days.)


class LectureType(str, Enum):
    ONLINE = "online"    # recorded/uploaded lecture: watch + homework
    OFFLINE = "offline"  # in-person lecture: homework only


def _clean_days(v: list[int]) -> list[int]:
    days = sorted({int(d) for d in v})
    if any(d < 0 or d > 6 for d in days):
        raise ValueError("weekdays must be 0 (Mon) .. 6 (Sun)")
    return days


class SubjectCreate(BaseModel):
    """Add a subject. Either pick one from GET /subjects/catalog (send its `subject_slug`; the name and
    colour are filled in), or add a custom one (send `subject_name` only; the slug is generated)."""
    subject_name: str | None = Field(None, min_length=1, max_length=60)
    subject_slug: str | None = Field(None, min_length=1, max_length=40, pattern=r"^[a-z0-9][a-z0-9-]*$")
    upload_days: list[int] = Field(default_factory=list, description="Weekdays a new online lecture is uploaded")
    offline_days: list[int] = Field(default_factory=list, description="Weekdays of recurring offline lectures")
    start_date: date | None = Field(None, description="Slots are generated from this date (default: today)")
    color_accent: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    exam_date: date | None = Field(None, description="Optional: makes the AI planner prioritise this subject as the exam nears")
    difficulty: int | None = Field(None, ge=1, le=5, description="Optional: how hard the student finds it (1 easy .. 5 hard)")
    existing_lectures: int = Field(0, ge=0, le=200, description="Lectures already given before the student joined")
    finished_lectures: int = Field(0, ge=0, le=200, description="How many of those are fully done (watched + homework)")

    @model_validator(mode="after")
    def _name_or_slug(self):
        if not (self.subject_name or "").strip() and not self.subject_slug:
            raise ValueError("send a subject_slug from the catalog, or a subject_name")
        if self.finished_lectures > self.existing_lectures:
            raise ValueError("finished_lectures cannot be more than existing_lectures")
        return self

    _v_upload = field_validator("upload_days")(_clean_days)
    _v_offline = field_validator("offline_days")(_clean_days)


class SubjectUpdate(BaseModel):
    subject_name: str | None = Field(None, min_length=1, max_length=60)
    upload_days: list[int] | None = None
    offline_days: list[int] | None = None
    color_accent: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
    exam_date: date | None = None   # send null to clear
    difficulty: int | None = Field(None, ge=1, le=5)  # send null to clear

    @field_validator("upload_days", "offline_days")
    @classmethod
    def _days(cls, v):
        return None if v is None else _clean_days(v)


class SubjectOut(BaseModel):
    id: str
    subject_name: str
    subject_slug: str
    upload_days: list[int] = Field(default_factory=list)
    offline_days: list[int] = Field(default_factory=list)
    start_date: date | None = None
    color_accent: str = "#14B8A2"
    exam_date: date | None = None
    difficulty: int | None = None
    total_lectures: int = 0
    completed_lectures: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SlotDismiss(BaseModel):
    date: date
    type: LectureType


class PendingSlot(BaseModel):
    """A scheduled lecture day that has no lecture yet ("has it been uploaded?")."""
    enrollment_id: str
    subject_name: str
    subject_slug: str
    color_accent: str
    date: date
    type: LectureType
    is_today: bool = False


class CatalogSubject(BaseModel):
    subject_slug: str
    name_ar: str
    name_en: str
    color_accent: str
    icon: str
    tool: str | None = None  # "calculator" | "skeleton" | "geomap": subjects with an extra interactive tab
