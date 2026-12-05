"""Stage 1: read the student's free-text note (plus subject stats) into structured, VALIDATED hints.
Anything the model returns is clamped/filtered here; a failure just means "no hints" (neutral)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable

import structlog

from app.core.exceptions import AIServiceError
from app.services.planner import prompts
from app.services.planner.types import SubjectCtx
from app.services.schedule_service import to_date

log = structlog.get_logger()

# llm(prompt, system=..., json_mode=..., max_tokens=..., reasoning_effort=...) -> (text, model_name)
LLM = Callable[..., tuple[str, str]]

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@dataclass
class Brief:
    weights: dict[str, float] = field(default_factory=dict)
    exam_dates: dict[str, date] = field(default_factory=dict)
    blocked_days: set[date] = field(default_factory=set)
    day_minutes: dict[date, int] = field(default_factory=dict)
    ignored: str = ""
    model: str | None = None


def parse_json(raw: str) -> dict:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text[:4].lower() == "json":
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in model output")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("model output is not a JSON object")
    return data


def validate_brief(data: dict, slugs: set[str], plan_from: date, week_end: date, today: date) -> Brief:
    """Keep only what is safe: known subjects, sane ranges, dates inside the window."""
    b = Brief(ignored=str(data.get("ignored") or "")[:200])

    weights = data.get("subject_weights")
    if isinstance(weights, dict):
        for slug, w in weights.items():
            try:
                w = float(w)
            except (TypeError, ValueError):
                continue
            if slug in slugs and w == w:  # not NaN
                b.weights[slug] = round(min(3.0, max(0.5, w)), 2)

    exams = data.get("exam_dates")
    if isinstance(exams, dict):
        for slug, d in exams.items():
            dd = to_date(d)
            # an exam must be in the future (or today) and not absurdly far away
            if slug in slugs and dd and today <= dd <= today + timedelta(days=120):
                b.exam_dates[slug] = dd

    blocked = data.get("blocked_days")
    if isinstance(blocked, list):
        for d in blocked:
            dd = to_date(d)
            if dd and plan_from <= dd <= week_end:
                b.blocked_days.add(dd)

    minutes = data.get("day_minutes")
    if isinstance(minutes, dict):
        for d, m in minutes.items():
            dd = to_date(d)
            try:
                m = int(m)
            except (TypeError, ValueError):
                continue
            if dd and plan_from <= dd <= week_end:
                b.day_minutes[dd] = min(960, max(0, m))
    return b


def build_brief(
    llm: LLM, *, note: str | None, subjects: dict[str, SubjectCtx], today: date,
    plan_from: date, week_end: date,
) -> Brief:
    """Returns an empty (neutral) Brief when there is no note or the AI fails: the plan is still built."""
    note = (note or "").strip()
    if not note:
        return Brief()
    days = [plan_from + timedelta(days=i) for i in range((week_end - plan_from).days + 1)]
    calendar = "\n".join(f"- {d.isoformat()} {WEEKDAYS[d.weekday()]}" for d in days)
    subj_lines = "\n".join(
        f"- {c.slug} | {c.name} | {c.backlog_minutes} min | exam: {c.exam.isoformat() if c.exam else 'unknown'}"
        f" | difficulty: {c.difficulty or 'unknown'}" for c in subjects.values()
    )
    prompt = prompts.BRIEF_USER.format(
        today=today.isoformat(), weekday=WEEKDAYS[today.weekday()], calendar=calendar,
        subjects=subj_lines, note=note.replace("NOTE>>>", ""),
    )
    try:
        raw, model = llm(prompt, system=prompts.BRIEF_SYSTEM, json_mode=True, max_tokens=2048, reasoning_effort="low")
        brief = validate_brief(parse_json(raw), set(subjects), plan_from, week_end, today)
        brief.model = model
        return brief
    except (AIServiceError, ValueError, json.JSONDecodeError):
        log.warning("planner.brief_failed", exc_info=True)
        return Brief()
