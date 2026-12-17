"""
Reports a teacher writes about one student and shares.

The numbers are a snapshot of class_insights.student_report on that day; the teacher adds their own words and decides
who reads it: the student, their linked parents (parents who may see results), or only the teacher.

  class_reports/{id}    teacher, student, class_id, data, comment, share_student, share_parents, at
"""
from __future__ import annotations

from datetime import date

from app.core.exceptions import MasarkError, NotFoundError
from app.services import class_insights, classroom, moderation, notification_service
from app.services.docstore import new_id, now_utc, store

MAX_PER_STUDENT = 60


def create(teacher: str, cid: str, student: str, *, comment: str, share_student: bool, share_parents: bool, today: date, lang: str) -> dict:
    cls, m = classroom.get_class(teacher, cid), classroom.member(cid, student)
    if not m:
        raise NotFoundError("Student not found")
    if len(of_student(student, teacher=teacher)) >= MAX_PER_STUDENT:
        raise MasarkError("There are too many saved reports. Delete some of them.", status_code=422)
    moderation.check_text(comment)
    rid = new_id()
    store.set(f"class_reports/{rid}", {
        "teacher": teacher, "teacher_name": classroom.teacher_name(teacher), "student": student, "name": m["name"], "class_id": cid,
        "class_name": cls["name"], "subject_slug": cls["subject_slug"], "data": class_insights.student_report(cls, m, today, lang),
        "comment": comment.strip()[:2000], "share_student": share_student, "share_parents": share_parents, "at": now_utc()})
    if share_student:
        name = classroom.teacher_name(teacher)
        classroom.later(notification_service.tell, student, ("تقرير جديد من مدرسك", name), ("A new report from your teacher", name), "report")
    if share_parents:
        from app.services import family
        classroom.later(family.teacher_report, student, rid, classroom.teacher_name(teacher))
    return store.get(f"class_reports/{rid}")


def of_student(student: str, *, teacher: str | None = None, share: str | None = None, only: set[str] | None = None) -> list[dict]:
    """`teacher`: the ones this teacher wrote. `share`: "share_student" | "share_parents", the ones that reader may open."""
    rows = [r for r in store.list("class_reports", where=("student", student))
            if (teacher is None or r["teacher"] == teacher) and (share is None or r.get(share))
            and (only is None or r["subject_slug"] in only)]
    return sorted(rows, key=lambda r: r["at"], reverse=True)


def delete(teacher: str, rid: str) -> None:
    r = store.get(f"class_reports/{rid}") if "/" not in rid else None
    if not r or r["teacher"] != teacher:
        raise NotFoundError("Not found")
    store.delete(f"class_reports/{rid}")


def erase(uid: str) -> None:
    for r in store.list("class_reports", where=("student", uid)) + store.list("class_reports", where=("teacher", uid)):
        store.delete(f"class_reports/{r['id']}")
