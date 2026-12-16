from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from app.models.lecture import (
    LectureOut, MonthBucket, OverallProgress, SubjectProgress, WeekBucket,
)
from app.services import firestore_service as db
from app.services import subject_catalog
from app.services.schedule_service import to_date, to_lecture_out

_AR_MONTHS = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]
_EN_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

def _status(percent: float) -> str:
    return "on_track" if percent >= 50 else "behind"


def compute_overall_progress(uid: str, only: set[str] | None = None) -> OverallProgress:
    """Uses the per-subject counters kept up to date by lecture_service.recount_subject."""
    enrollments = [e for e in db.list_enrollments(uid) if only is None or e.get("subject_slug") in only]
    subjects: list[SubjectProgress] = []
    total = completed = 0
    for enr in enrollments:
        t = enr.get("total_lectures", 0)
        c = enr.get("completed_lectures", 0)
        percent = round(100 * c / t, 1) if t else 0.0
        subjects.append(SubjectProgress(
            subject_slug=enr["subject_slug"], subject_name=enr["subject_name"],
            color_accent=enr.get("color_accent") or subject_catalog.color_for(enr["subject_slug"]),
            total=t, completed=c, remaining=max(t - c, 0), percent=percent, status=_status(percent),
        ))
        total += t
        completed += c
    overall = round(100 * completed / total, 1) if total else 0.0
    return OverallProgress(
        total=total, completed=completed, remaining=max(total - completed, 0),
        percent=overall, status=_status(overall), subjects=subjects,
    )


def _week_bounds(d: date) -> tuple[date, date]:
    """Saturday-start week, matching the Egyptian school-week convention."""
    offset = (d.weekday() + 2) % 7  # Mon=0..Sun=6 -> Sat=0..Fri=6
    start = d - timedelta(days=offset)
    return start, start + timedelta(days=6)


def build_home_calendar(uid: str, today: date, language: str = "ar") -> list[MonthBucket]:
    """Every lecture of every subject grouped month -> week -> subject by lecture_date."""
    enrollment_list = db.list_enrollments(uid)
    enrollments = {e["id"]: e for e in enrollment_list}
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_lectures = pool.submit(db.list_all_lectures_for_user, uid, enrollment_list)
        f_notes = pool.submit(db.list_lecture_ids_with_notes, uid)
        f_explain = pool.submit(db.list_lecture_ids_with_explain, uid)
        lectures_raw, with_notes, with_explain = f_lectures.result(), f_notes.result(), f_explain.result()

    raw_by_subject: dict[str, list[dict]] = defaultdict(list)
    for raw in lectures_raw:
        raw_by_subject[raw["enrollment_id"]].append(raw)

    by_month: dict[str, list[LectureOut]] = defaultdict(list)
    for eid, raws in raw_by_subject.items():
        subj = enrollments[eid]
        for raw in raws:
            key = f"{eid}__{raw['id']}"
            lec = to_lecture_out(raw, subj, raws, today, has_notes=key in with_notes,
                                 has_explain=key in with_explain, language=language)
            d = lec.lecture_date or today
            by_month[f"{d.year:04d}-{d.month:02d}"].append(lec)

    months: list[MonthBucket] = []
    for month_key in sorted(by_month):
        year, month = map(int, month_key.split("-"))
        lecs = by_month[month_key]
        weeks_map: dict[date, WeekBucket] = {}
        for lec in lecs:
            start, end = _week_bounds(lec.lecture_date or today)
            bucket = weeks_map.setdefault(start, WeekBucket(week_index=0, start_date=start, end_date=end))
            bucket.subjects.setdefault(lec.subject_slug, []).append(lec)
        ordered = sorted(weeks_map.values(), key=lambda w: w.start_date)
        for idx, w in enumerate(ordered, start=1):
            w.week_index = idx
            for items in w.subjects.values():
                items.sort(key=lambda l: (l.lecture_date or today, l.number))
        months.append(MonthBucket(
            month_key=month_key,
            label_ar=f"{_AR_MONTHS[month - 1]} {year}",
            label_en=f"{_EN_MONTHS[month - 1]} {year}",
            weeks=ordered,
            total_lectures=len(lecs),
            completed_lectures=sum(1 for l in lecs if l.is_completed),
        ))
    return months
