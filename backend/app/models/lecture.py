from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.subject import LectureType


class LectureCreate(BaseModel):
    """Add a lecture. Used both when the student fills a pending slot and when
    they add one manually with any date."""
    type: LectureType = LectureType.ONLINE
    lecture_date: date | None = Field(None, description="Default: today")
    title: str | None = Field(None, max_length=120)  # optional (esp. offline)
    number: int | None = Field(None, ge=1, le=999, description="Default: next number in the subject")
    url: str | None = Field(None, max_length=500)
    duration_min: int | None = Field(None, ge=1, le=600, description="Length of the recorded lecture")
    homework_min: int | None = Field(None, ge=1, le=600, description="Estimated homework time")
    topic_ids: list[str] = Field(default_factory=list, max_length=5, description="Topics from /curriculum/{subject}")

    @field_validator("title", "url")
    @classmethod
    def _strip(cls, v):
        v = (v or "").strip()
        return v or None


class LectureUpdate(BaseModel):
    title: str | None = Field(None, max_length=120)
    number: int | None = Field(None, ge=1, le=999)
    lecture_date: date | None = None
    url: str | None = Field(None, max_length=500)
    duration_min: int | None = Field(None, ge=1, le=600)
    homework_min: int | None = Field(None, ge=1, le=600)
    watch_done: bool | None = None
    homework_done: bool | None = None
    homework_status: Literal["todo", "doing", "stuck", "done"] | None = None
    topic_ids: list[str] | None = Field(None, max_length=5)


class TopicRef(BaseModel):
    id: str
    name: str


class LectureOut(BaseModel):
    id: str
    enrollment_id: str
    subject_slug: str = ""
    type: LectureType = LectureType.ONLINE
    number: int = 0
    title: str = ""  # display: "Lecture 3 · <lesson name>"
    lesson_name: str | None = None  # what the student typed (None = just the number)
    lecture_date: date | None = None
    url: str | None = None
    duration_min: int | None = None
    homework_min: int | None = None
    watch_done: bool | None = None       # None for offline lectures (nothing to watch)
    homework_done: bool = False
    homework_status: str = "todo"        # todo | doing | stuck (needs help) | done | checked (marked, see the score)
    homework_score: float | None = None  # 0..1, from the marked homework paper
    homework_due: date | None = None     # the next lecture's date ("before the next lecture")
    is_completed: bool = False           # every task of this lecture is done
    is_overdue: bool = False             # homework past its due date
    completed_at: datetime | None = None
    has_notes: bool = False
    has_explain: bool = False
    topics: list[TopicRef] = Field(default_factory=list)


class WeekBucket(BaseModel):
    week_index: int
    start_date: date
    end_date: date
    subjects: dict[str, list[LectureOut]] = Field(default_factory=dict)


class MonthBucket(BaseModel):
    month_key: str
    label_ar: str
    label_en: str
    weeks: list[WeekBucket]
    total_lectures: int
    completed_lectures: int


class SubjectProgress(BaseModel):
    subject_slug: str
    subject_name: str
    color_accent: str
    total: int
    completed: int
    remaining: int
    percent: float
    status: str  # "on_track" (>=50%) | "behind"


class OverallProgress(BaseModel):
    total: int
    completed: int
    remaining: int
    percent: float
    status: str
    subjects: list[SubjectProgress]


class TodayTask(BaseModel):
    """One thing the student still has to do (a watch or a homework item)."""
    enrollment_id: str
    lecture_id: str
    subject_name: str
    subject_slug: str
    color_accent: str
    lecture_title: str
    lecture_number: int
    kind: str  # "watch" | "homework"
    due: date | None = None
    overdue: bool = False


class TodayOut(BaseModel):
    date: date
    tasks: list[TodayTask]
    pending_slots: int
    watch_left: int
    homework_left: int
    overdue: int
