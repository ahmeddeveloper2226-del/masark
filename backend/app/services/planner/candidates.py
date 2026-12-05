"""Turn the student's unfinished lectures into schedulable work items."""
from __future__ import annotations

from datetime import date

from app.models.subject import LectureType
from app.services.planner.capacity import DEFAULT_HOMEWORK_MIN, DEFAULT_WATCH_MIN, avg_minutes
from app.services.planner.types import SubjectCtx, WorkItem
from app.services.schedule_service import (
    default_title, homework_due, lecture_type, to_date,
)


def _round5(n: int) -> int:
    return max(5, int(round(n / 5.0)) * 5)


def build_items(
    subjects: list[dict], lectures_by_subject: dict[str, list[dict]], plan_end: date,
    skip: set[tuple[str, str]] | None = None,
) -> tuple[list[WorkItem], set[tuple[str, str]]]:
    """-> (items to schedule, watch keys already done). Lectures dated after the plan window are
    ignored; `skip` holds (lecture_id, kind) already done in an earlier version of the plan."""
    skip = skip or set()
    items: list[WorkItem] = []
    watched: set[tuple[str, str]] = set()
    for subj in subjects:
        lecs = lectures_by_subject.get(subj["id"], [])
        watch_avg = avg_minutes(lecs, "duration_min", DEFAULT_WATCH_MIN)
        hw_avg = avg_minutes(lecs, "homework_min", DEFAULT_HOMEWORK_MIN)
        for raw in lecs:
            d = to_date(raw.get("lecture_date"))
            if d is None or d > plan_end:
                continue
            online = lecture_type(raw) is LectureType.ONLINE
            watch_done = (not online) or bool(raw.get("watch_done")) or (raw["id"], "watch") in skip
            if online and watch_done:
                watched.add((raw["id"], "watch"))
            due = homework_due(subj, raw, lecs)
            base = dict(
                enrollment_id=subj["id"], lecture_id=raw["id"],
                subject_slug=subj["subject_slug"], subject_name=subj.get("subject_name") or subj["subject_slug"],
                lecture_title=raw.get("title") or default_title(raw), number=int(raw.get("number") or 0),
                available_from=d, due=due,
            )
            if online and not watch_done:
                items.append(WorkItem(kind="watch", minutes=_round5(raw.get("duration_min") or watch_avg), **base))
            if not raw.get("homework_done") and (raw["id"], "homework") not in skip:
                items.append(WorkItem(kind="homework", minutes=_round5(raw.get("homework_min") or hw_avg),
                                      needs_watch=online and not watch_done, **base))
    return items, watched


def build_subject_contexts(
    subjects: list[dict], items: list[WorkItem],
) -> dict[str, SubjectCtx]:
    ctx: dict[str, SubjectCtx] = {}
    for s in subjects:
        ctx[s["subject_slug"]] = SubjectCtx(
            slug=s["subject_slug"], name=s.get("subject_name") or s["subject_slug"],
            exam=to_date(s.get("exam_date")), difficulty=s.get("difficulty"),
        )
    for it in items:
        ctx[it.subject_slug].backlog_minutes += it.minutes
    biggest = max((c.backlog_minutes for c in ctx.values()), default=0)
    for c in ctx.values():
        c.backlog_rank = (c.backlog_minutes / biggest) if biggest else 0.0
    return ctx
