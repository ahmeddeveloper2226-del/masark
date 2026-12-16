"""All of a student's homework in one list, with a status for each.

  todo     not started          doing    started           stuck    needs help
  done     finished             checked  finished and marked (homework_score, from a marked paper)
`late` is separate: any unfinished homework past its date (the next lecture).
"""
from __future__ import annotations

from datetime import date

from app.services import firestore_service as db
from app.services import subject_catalog
from app.services.schedule_service import display_title, homework_due, homework_status, to_date

OPEN = ("stuck", "doing", "todo")
MAX_DONE = 15


def overview(uid: str, today: date, lang: str, *, scores: bool = True, only: set[str] | None = None) -> dict:
    """`scores=False` for a viewer who may see progress but not results."""
    subjects = {s["id"]: s for s in db.list_enrollments(uid) if only is None or s.get("subject_slug") in only}
    by_subject: dict[str, list[dict]] = {}
    for lec in db.list_all_lectures_for_user(uid, list(subjects.values())):
        by_subject.setdefault(lec["enrollment_id"], []).append(lec)
    items = []
    for eid, lecs in by_subject.items():
        subj = subjects.get(eid)
        if not subj:
            continue
        known = subject_catalog.get(subj.get("subject_slug") or "")
        for raw in lecs:
            d = to_date(raw.get("lecture_date"))
            if d is None or d > today:
                continue
            status, due = homework_status(raw), homework_due(subj, raw, lecs)
            if status == "checked" and not scores:
                status = "done"
            items.append({
                "enrollment_id": eid, "lecture_id": raw["id"], "lecture_title": display_title(raw, lang),
                "subject_slug": subj.get("subject_slug"),
                "subject_name": known["ar" if lang == "ar" else "en"] if known else subj.get("subject_name"),
                "color": subj.get("color_accent") or "#14B8A2",
                "status": status, "late": status in OPEN and due is not None and due < today,
                "due": due.isoformat() if due else None, "lecture_date": d.isoformat(),
                "score": raw.get("homework_score") if scores else None,
            })
    left = sorted((i for i in items if i["status"] in OPEN),
                  key=lambda i: (not i["late"], OPEN.index(i["status"]), i["due"] or "9999"))
    done = sorted((i for i in items if i["status"] not in OPEN), key=lambda i: i["lecture_date"], reverse=True)
    return {
        "counts": {"late": sum(i["late"] for i in left), "done": len(done),
                   **{s: sum(1 for i in left if i["status"] == s) for s in OPEN}},
        "open": left, "done": done[:MAX_DONE],
    }
