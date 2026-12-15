from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StudyPlanTask(BaseModel):
    """One thing to do on one day: watch a lecture OR do its homework."""
    id: str
    day: date
    subject_slug: str
    subject_name: str
    enrollment_id: str | None = None
    lecture_id: str | None = None
    lecture_title: str | None = None
    topic_id: str | None = None  # training / recheck: the topic (lecture_title then holds its name)
    kind: Literal["watch", "homework", "training", "recheck"] | None = None  # None only on plans made before v2
    estimated_minutes: int
    is_done: bool = False
    late: bool = False          # scheduled after its homework deadline (could not fit earlier)
    reason: Literal["overdue", "due_soon", "exam", "late", "weak", "recheck"] | None = None  # why it is placed here (for a badge)
    note: str | None = None


class DayNote(BaseModel):
    ar: str = ""
    en: str = ""


class PlanWarning(BaseModel):
    code: str  # overload | late_homework | exam_risk
    ar: str
    en: str


class UnscheduledItem(BaseModel):
    """Work that did not fit this week; it stays pending and is planned next week."""
    enrollment_id: str
    lecture_id: str
    subject_slug: str
    subject_name: str
    lecture_title: str
    kind: Literal["watch", "homework"]
    estimated_minutes: int
    due: date | None = None


class WeeklyStudyPlan(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    id: str
    uid: str
    week_start: date
    week_end: date
    generated_at: datetime
    model_used: str
    generated_by: str = "code"        # "ai+code" when the AI wrote the explanations
    tasks: list[StudyPlanTask]
    summary_ar: str
    summary_en: str
    day_notes: dict[str, DayNote] = Field(default_factory=dict)       # keyed by YYYY-MM-DD
    warnings: list[PlanWarning] = Field(default_factory=list)
    unscheduled: list[UnscheduledItem] = Field(default_factory=list)
    overload_minutes: int = 0
    known_topics: list[str] = Field(default_factory=list)  # weak topics when the plan was made
    reserved_minutes: dict[str, int] = Field(default_factory=dict)    # room kept for lectures not uploaded yet


class StudyPlanRegenerateRequest(BaseModel):
    force: bool = False
    training: bool = False  # the app can show training / re-check tasks (versions before 1.1 can't)
    extra_notes: str | None = Field(None, max_length=500)
