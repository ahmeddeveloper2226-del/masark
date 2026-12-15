"""
Pure scheduling logic (no Firestore, no network) so it is easy to test:

  * which lecture days are still "empty" (pending slots) for a subject
  * when a lecture's homework is due ("before the next lecture")
  * when a lecture counts as completed
  * what the student still has to do today

Weekdays are 0=Monday .. 6=Sunday everywhere.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.models.lecture import LectureOut, TodayOut, TodayTask, TopicRef
from app.models.subject import LectureType, PendingSlot
from app.services import curriculum

SLOT_LOOKBACK_DAYS = 14  # an empty slot older than this is forgotten (not nagged forever)


def to_date(value) -> date | None:
    """Accepts date, datetime, or 'YYYY-MM-DD[...]' strings (what Firestore holds)."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def today_in_tz(tz_name: str | None, now: datetime | None = None) -> date:
    try:
        tz = ZoneInfo(tz_name or "Africa/Cairo")
    except Exception:  # noqa: BLE001 - unknown tz / missing tzdata
        tz = timezone(timedelta(hours=2))
    return (now or datetime.now(timezone.utc)).astimezone(tz).date()


def scheduled_weekdays(subject: dict) -> set[int]:
    return set(subject.get("upload_days") or []) | set(subject.get("offline_days") or [])


def next_scheduled_date_after(subject: dict, d: date) -> date | None:
    days = scheduled_weekdays(subject)
    if not days:
        return None
    for i in range(1, 8):
        cand = d + timedelta(days=i)
        if cand.weekday() in days:
            return cand
    return None


def lecture_type(raw: dict) -> LectureType:
    return LectureType.OFFLINE if raw.get("type") == "offline" else LectureType.ONLINE


def lecture_completed(raw: dict) -> bool:
    if lecture_type(raw) is LectureType.OFFLINE:
        return bool(raw.get("homework_done"))
    return bool(raw.get("watch_done")) and bool(raw.get("homework_done"))


def homework_status(raw: dict) -> str:
    """`homework_done` stays the one source of truth; the rest only says more about it."""
    if raw.get("homework_done"):
        return "checked" if raw.get("homework_score") is not None else "done"
    return raw.get("homework_status") if raw.get("homework_status") in ("doing", "stuck") else "todo"


def homework_due(subject: dict, lecture: dict, subject_lectures: list[dict]) -> date | None:
    """The date of the NEXT lecture after this one: the next scheduled weekday of the
    subject or the next lecture that already exists, whichever comes first. None when
    the subject has no schedule and no later lecture (nothing to be late for)."""
    d = to_date(lecture.get("lecture_date"))
    if d is None:
        return None
    candidates: list[date] = []
    nxt = next_scheduled_date_after(subject, d)
    if nxt:
        candidates.append(nxt)
    for other in subject_lectures:
        if other.get("id") == lecture.get("id"):
            continue
        od = to_date(other.get("lecture_date"))
        if od and od > d:
            candidates.append(od)
    return min(candidates) if candidates else None


def pending_slots(
    enrollment_id: str, subject: dict, lectures: list[dict], today: date,
    lookback_days: int = SLOT_LOOKBACK_DAYS,
) -> list[PendingSlot]:
    """Scheduled days (online upload days / offline days) up to today that still have
    no lecture of that type and were not dismissed."""
    start = to_date(subject.get("start_date"))
    first = max(start, today - timedelta(days=lookback_days)) if start else today - timedelta(days=lookback_days)
    have = {(to_date(l.get("lecture_date")), lecture_type(l).value) for l in lectures}
    dismissed = set(subject.get("dismissed_slots") or [])
    out: list[PendingSlot] = []
    d = first
    while d <= today:
        for kind, days in (("online", subject.get("upload_days") or []), ("offline", subject.get("offline_days") or [])):
            if d.weekday() in days and (d, kind) not in have and f"{d.isoformat()}:{kind}" not in dismissed:
                out.append(PendingSlot(
                    enrollment_id=enrollment_id,
                    subject_name=subject.get("subject_name", ""),
                    subject_slug=subject.get("subject_slug", ""),
                    color_accent=subject.get("color_accent", "#14B8A2"),
                    date=d, type=LectureType(kind), is_today=(d == today),
                ))
        d += timedelta(days=1)
    return out


def default_title(raw: dict, language: str = "ar") -> str:
    n = raw.get("number") or 0
    kind = lecture_type(raw)
    if language == "en":
        return f"{'Offline lecture' if kind is LectureType.OFFLINE else 'Lecture'} {n}"
    return f"{'محاضرة حضورية' if kind is LectureType.OFFLINE else 'محاضرة'} {n}"


def display_title(raw: dict, language: str = "ar") -> str:
    """Always the lecture's number, plus the lesson name when the student gave one:
    "Lecture 3 · Ohm's law" / "محاضرة 3 · قانون أوم". (The stored `title` is the lesson name.)"""
    base = default_title(raw, language)
    lesson = str(raw.get("title") or "").strip()
    return f"{base} · {lesson}" if lesson else base


def to_lecture_out(
    raw: dict, subject: dict, subject_lectures: list[dict], today: date,
    *, has_notes: bool = False, has_explain: bool = False, language: str = "ar",
) -> LectureOut:
    kind = lecture_type(raw)
    due = homework_due(subject, raw, subject_lectures)
    done = lecture_completed(raw)
    return LectureOut(
        id=raw["id"],
        enrollment_id=subject["id"],
        subject_slug=subject.get("subject_slug", ""),
        type=kind,
        number=raw.get("number", 0),
        title=display_title(raw, language),
        lesson_name=(str(raw.get("title") or "").strip() or None),
        lecture_date=to_date(raw.get("lecture_date")),
        url=raw.get("url"),
        duration_min=raw.get("duration_min"),
        homework_min=raw.get("homework_min"),
        watch_done=None if kind is LectureType.OFFLINE else bool(raw.get("watch_done")),
        homework_done=bool(raw.get("homework_done")),
        homework_status=homework_status(raw),
        homework_score=raw.get("homework_score"),
        homework_due=due,
        is_completed=done,
        is_overdue=(not done) and bool(due) and due < today,
        completed_at=raw.get("completed_at"),
        has_notes=has_notes,
        has_explain=has_explain,
        topics=[TopicRef(id=t, name=curriculum.label(t, language, raw.get("custom_topics")))
                for t in raw.get("topic_ids") or []],
    )


def build_today(
    today: date, subjects: list[dict], lectures_by_subject: dict[str, list[dict]],
    language: str = "ar",
) -> TodayOut:
    """Everything the student still owes as of `today` (lectures dated in the future
    have no tasks yet). Overdue items come first, then by due date."""
    tasks: list[TodayTask] = []
    slots = 0
    for subj in subjects:
        lecs = lectures_by_subject.get(subj["id"], [])
        slots += len(pending_slots(subj["id"], subj, lecs, today))
        for raw in lecs:
            d = to_date(raw.get("lecture_date"))
            if d is None or d > today:
                continue
            due = homework_due(subj, raw, lecs)
            base = dict(
                enrollment_id=subj["id"], lecture_id=raw["id"],
                subject_name=subj.get("subject_name", ""), subject_slug=subj.get("subject_slug", ""),
                color_accent=subj.get("color_accent", "#14B8A2"),
                lecture_title=display_title(raw, language),
        lesson_name=(str(raw.get("title") or "").strip() or None),
                lecture_number=raw.get("number", 0), due=due,
                overdue=bool(due) and due < today,
            )
            if lecture_type(raw) is LectureType.ONLINE and not raw.get("watch_done"):
                tasks.append(TodayTask(kind="watch", **base))
            if not raw.get("homework_done"):
                tasks.append(TodayTask(kind="homework", **base))
    tasks.sort(key=lambda t: (not t.overdue, t.due or date.max, t.subject_name, t.lecture_number, t.kind != "watch"))
    return TodayOut(
        date=today, tasks=tasks, pending_slots=slots,
        watch_left=sum(1 for t in tasks if t.kind == "watch"),
        homework_left=sum(1 for t in tasks if t.kind == "homework"),
        overdue=sum(1 for t in tasks if t.overdue),
    )
