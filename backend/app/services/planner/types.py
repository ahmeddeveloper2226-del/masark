from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class WorkItem:
    """One schedulable unit: watching a lecture, or doing its homework."""
    enrollment_id: str
    lecture_id: str
    subject_slug: str
    subject_name: str
    lecture_title: str
    number: int
    kind: str                      # "watch" | "homework"
    minutes: int
    available_from: date           # the lecture date: nothing can be done before it exists
    due: date | None               # next lecture's date ("before the next lecture")
    needs_watch: bool = False      # homework of an online lecture that is not watched yet

    @property
    def key(self) -> tuple[str, str]:
        return (self.lecture_id, self.kind)


@dataclass
class SubjectCtx:
    slug: str
    name: str
    weight: float = 1.0            # 0.5 .. 3.0 (1 = normal)
    exam: date | None = None
    difficulty: int | None = None
    backlog_minutes: int = 0
    backlog_rank: float = 0.0      # 0..1, share of the biggest backlog


@dataclass
class PlanInputs:
    plan_from: date
    week_end: date
    budgets: dict[date, int]       # study minutes available per day (0 = off day)
    items: list[WorkItem]
    subjects: dict[str, SubjectCtx]
    locked_minutes: dict[date, int] = field(default_factory=dict)    # already-done plan tasks
    reserved: dict[date, int] = field(default_factory=dict)          # room for lectures not uploaded yet
    watched_ready: set[tuple[str, str]] = field(default_factory=set)  # (lecture_id,"watch") done earlier


@dataclass
class Placement:
    item: WorkItem
    day: date
    late: bool = False


@dataclass
class EngineResult:
    placements: list[Placement]
    unscheduled: list[WorkItem]
    used: dict[date, int]
