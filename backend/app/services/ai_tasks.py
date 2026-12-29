"""
AI sessions a teacher sets up: which students, which topic, what they should be able to do, and when.

  explain    a full lesson from zero, then questions that follow the student's level
  practice   the rule in short, then the same kind of questions
  test       new questions, no help, the result at the end

From its start time each student runs the session in the app (services/training.py does the teaching, questioning
and grading). Every answer goes into their academic record, and the teacher gets a report per student and for the group.

  ai_tasks/{id}                 teacher, class_id, topic, objective, type, target, starts_at, due_at
  ai_runs/{task}:{student}      {training, before, after, score, status}
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

import structlog

from app.core.exceptions import MasarkError, NotFoundError
from app.services import (
    academic, classroom, curriculum, egyptian_books, explain_style, lesson_library, notification_service, subject_catalog, training,
)
from app.services import firestore_service as db
from app.services.docstore import new_id, now_utc, store

log = structlog.get_logger()

TYPES = {"explain": "training", "practice": "training", "test": "recheck"}
MAX_TASKS = 300


def _t(tid: str) -> str:
    return f"ai_tasks/{tid}"


def _r(tid: str, student: str) -> str:
    return f"ai_runs/{tid}:{student}"


def _topic_state(student: str, topic_id: str) -> dict:
    s = store.get(f"users/{student}/topic_states/{topic_id}") or {}
    return {"status": s.get("status"), "estimate": s.get("estimate")}


# ----------------------------------------------------------------------------- the teacher
def get(teacher: str, tid: str) -> dict:
    t = store.get(_t(tid)) if "/" not in tid else None
    if not t or t["teacher"] != teacher:
        raise NotFoundError("Not found")
    return t


def of_class(cid: str) -> list[dict]:
    return sorted(store.list("ai_tasks", where=("class_id", cid)), key=lambda t: t["starts_at"], reverse=True)


def create(teacher: str, cls: dict, data: dict) -> dict:
    if len(of_class(cls["id"])) >= MAX_TASKS:
        raise MasarkError("This class has too many sessions. Delete some of them.", status_code=422)
    topic = classroom.checked_topics(teacher, [data["topic_id"]])
    if cls["subject_slug"] not in (data["topic_id"].split(".")[0], (data["topic_id"].split(".") + [""])[1]):
        raise MasarkError("Choose a topic of this subject.", status_code=422)
    starts = data.get("starts_at") or now_utc()
    if data.get("due_at") and data["due_at"] <= max(starts, now_utc()):
        raise MasarkError("The end has to be after the start.", status_code=422)
    tid, waits = new_id(), starts > now_utc()
    store.set(_t(tid), {"teacher": teacher, "class_id": cls["id"], "subject_slug": cls["subject_slug"], "topic_id": data["topic_id"],
                        "custom_topics": topic["custom_topics"], "about": curriculum.about(teacher, data["topic_id"]) if topic["custom_topics"] else "",
                        "page": (data.get("page") or "").strip()[:egyptian_books.MAX_NOTES],
                        "level": (cls.get("grade") or "secondary:year_3").replace(":", " "), "type": data["type"], "objective": data.get("objective") or "",
                        "target": classroom.clean_target(cls, data.get("target")), "starts_at": starts, "due_at": data.get("due_at"),
                        "announced": not waits, "watch": waits or bool(data.get("due_at")), "created_at": now_utc(),
                        **({k: data[k] for k in ("school", "school_name", "school_action")} if data.get("school_action") else {})})
    if not waits:
        classroom.later(announce, tid)
    if data["type"] == "explain":
        lesson_library.later(_write_lessons, tid)
    return get(teacher, tid)


def lesson_path(t: dict, style: str) -> str:
    """The shared lesson of the topic, unless the teacher said something that makes this one different."""
    if t.get("objective") or t.get("page") or not curriculum.get(t["topic_id"]):
        return lesson_library.task_path(t["id"], style)
    return lesson_library.shared_path(t["topic_id"], style, t.get("level") or "secondary year_3")


def _write_lessons(tid: str) -> None:
    """Before the first student opens the session, in every style its students chose."""
    t = store.get(_t(tid))
    if not t:
        return
    slug, unit = t["subject_slug"], curriculum.get(t["topic_id"])
    styles = Counter(explain_style.choice(db.get_user(m["student"]), slug) for m in classroom.members(t["class_id"]) if classroom.targeted(t["target"], m))
    for style, _n in styles.most_common():
        path = lesson_path(t, style)
        lesson_library.ensure(path, {
            "subject": academic._subject_label(slug, None, "en"), "slug": slug, "level": t["level"], "topic": topic_name(t, "en"), "topic_id": t["topic_id"],
            "unit": unit["unit_en"] if unit else "", "lang": style, **{k: t.get(k) or "" for k in ("objective", "page")},
            "about": t.get("about") or curriculum.about(t["teacher"], t["topic_id"])},
            {"task": tid} if path == lesson_library.task_path(tid, style) else None)


def delete(teacher: str, tid: str) -> None:
    """What students already did stays in their records."""
    get(teacher, tid)
    for r in store.list("ai_runs", where=("task", tid)):
        store.delete(f"ai_runs/{r['id']}")
    lesson_library.forget_task(tid)
    store.delete(_t(tid))


def topic_name(t: dict, lang: str) -> str:
    return curriculum.label(t["topic_id"], lang, t.get("custom_topics"))


def announce(tid: str) -> None:
    t = store.get(_t(tid))
    if not t:
        return
    for m in classroom.members(t["class_id"]):
        if classroom.targeted(t["target"], m):
            if t.get("school_action"):
                notification_service.tell(m["student"], (f"{t['school_name']} جهزتلك جلسة", topic_name(t, "ar")),
                                          (f"{t['school_name']} set up a session for you", topic_name(t, "en")), kind="ai_task")
            else:
                notification_service.tell(m["student"], ("مدرسك جهزلك جلسة", topic_name(t, "ar")),
                                          ("Your teacher set up a session", topic_name(t, "en")), kind="ai_task")


def brief(t: dict, lang: str) -> dict:
    return {**{k: t.get(k) for k in ("id", "type", "objective", "topic_id", "target", "starts_at", "due_at", "subject_slug", "class_id")},
            "topic_name": topic_name(t, lang), "school": t.get("school_name") or "", "color": subject_catalog.color_for(t["subject_slug"]),
            "state": "waiting" if t["starts_at"] > now_utc() else "closed" if t.get("due_at") and t["due_at"] < now_utc() else "open"}


def report(teacher: str, tid: str, lang: str) -> dict:
    """What each student did and whether it helped, and the group as a whole."""
    t = get(teacher, tid)
    runs = {r["student"]: r for r in store.list("ai_runs", where=("task", tid))}
    rows, lost = [], Counter()
    for m in classroom.members(t["class_id"]):
        if not classroom.targeted(t["target"], m):
            continue
        r = runs.get(m["student"])
        s = store.get(f"users/{m['student']}/training/{r['training']}") if r else None
        answers = [{"question": q["q"], "answer": a["answer"], "verdict": a["verdict"], "feedback": a["feedback"], "mistake": a["mistake"]}
                   for q, a in zip((s or {}).get("questions") or [], (s or {}).get("results") or [])]
        lost.update(a["mistake"] for a in answers if a["mistake"])
        rows.append({"student": m["student"], "name": m["name"], "status": r["status"] if r else "none",
                     "answered": len(answers), "total": training._total(s) if s else 0, "score": (r or {}).get("score"),
                     "before": (r or {}).get("before"), "after": (r or {}).get("after"), "answers": answers})
    done = [r for r in rows if r["status"] == "done"]
    moved = [r for r in done if (r["before"] or {}).get("estimate") is not None and (r["after"] or {}).get("estimate") is not None]
    return {**brief(t, lang), "students": rows, "summary": {
        "students": len(rows), "started": sum(r["status"] != "none" for r in rows), "done": len(done),
        "average": round(sum(r["score"] for r in done) / len(done), 3) if done else None,
        "compared": len(moved), "improved": sum(r["after"]["estimate"] > r["before"]["estimate"] + 0.02 for r in moved),
        "before": round(sum(r["before"]["estimate"] for r in moved) / len(moved), 3) if moved else None,
        "after": round(sum(r["after"]["estimate"] for r in moved) / len(moved), 3) if moved else None,
        "mistakes": [{"mistake": k, "count": n} for k, n in lost.most_common(4)],
        "still_weak": [r["student"] for r in done if (r["after"] or {}).get("status") in academic.OPEN or (r["score"] or 0) < training.PASS]}}


def listing(cid: str, lang: str) -> list[dict]:
    out = []
    members = classroom.members(cid)
    for t in of_class(cid):
        runs = store.list("ai_runs", where=("task", t["id"]))
        out.append({**brief(t, lang), "students": sum(classroom.targeted(t["target"], m) for m in members),
                    "done": sum(r["status"] == "done" for r in runs)})
    return out


# ----------------------------------------------------------------------------- the student
def list_for(student: str, lang: str, only_class: str | None = None) -> list[dict]:
    runs = {r["task"]: r for r in store.list("ai_runs", where=("student", student))}
    out = []
    for m in classroom.memberships(student):
        if only_class and m["class_id"] != only_class:
            continue
        for t in of_class(m["class_id"]):
            if classroom.targeted(t["target"], m):
                r = runs.get(t["id"])
                b = brief(t, lang)
                b.pop("target")
                out.append({**b, "status": r["status"] if r else "none", "score": (r or {}).get("score")})
    return out


def begin(student: str, tid: str, today: date, lang: str, live: bool = False) -> dict:
    """Starts the session, or carries on / shows the finished one."""
    t = store.get(_t(tid)) if "/" not in tid else None
    m = classroom.member(t["class_id"], student) if t else None
    if not m or not classroom.targeted(t["target"], m):
        raise NotFoundError("Not found")
    run = store.get(_r(tid, student))
    if run:
        return training.view(training._revive(student, training.load(student, run["training"])), lang)
    state = brief(t, lang)["state"]
    if state != "open":
        raise MasarkError("This has not started yet." if state == "waiting" else "The time is over.", status_code=409)
    classroom.give_topics(student, t.get("custom_topics"))
    if t.get("about") and t["topic_id"].startswith("x."):
        curriculum.add_custom(student, t["subject_slug"], topic_name(t, lang), t["about"])
    before = _topic_state(student, t["topic_id"])
    unit = curriculum.get(t["topic_id"])
    topic = {"topic_id": t["topic_id"], "name": topic_name(t, lang), "unit": unit["unit_en"] if unit else None, "is_lecture": False,
             "subject_slug": t["subject_slug"], "subject_name": academic._subject_label(t["subject_slug"], None, lang),
             "enrollment_id": m.get("enrollment_id"), "lecture_id": None, "status": before["status"] or "ok"}
    view = training.start(student, t["topic_id"], TYPES[t["type"]], today, lang,
                          task={"id": tid, "type": t["type"], "objective": t["objective"], "topic": topic, "about": t.get("about") or "",
                                "page": t.get("page") or "", "level": t.get("level") or "secondary year_3",
                                "lesson": lambda style: lesson_path(t, style)}, live=live)
    store.set(_r(tid, student), {"task": tid, "student": student, "training": view["id"], "status": "open", "before": before,
                                 "started_at": now_utc()})
    return view


def finished(student: str, session: dict) -> None:
    """Called by the training when its last question was answered."""
    t = store.get(_t(session["task"]))
    if not t:
        return
    store.set(_r(session["task"], student), {"status": "done", "score": session["score"], "after": _topic_state(student, session["topic_id"]),
                                             "finished_at": now_utc()}, merge=True)
    m = [x for x in classroom.members(t["class_id"]) if classroom.targeted(t["target"], x)]
    if sum(r["status"] == "done" for r in store.list("ai_runs", where=("task", t["id"]))) == len(m):
        classroom.later(notification_service.tell, t["teacher"], ("الجلسة خلصت", f"{topic_name(t, 'ar')}: التقرير جاهز"),
                        ("Session finished", f"{topic_name(t, 'en')}: the report is ready"), "ai_task")


def tick() -> None:
    """Announce the sessions that start now, and remind who has less than a day left."""
    now = now_utc()
    for t in store.list("ai_tasks", where=("watch", True)):
        if not t.get("announced") and t["starts_at"] <= now:
            store.set(_t(t["id"]), {"announced": True, "watch": bool(t.get("due_at"))}, merge=True)
            announce(t["id"])
        elif t.get("announced") and (not t.get("due_at") or t["due_at"] - timedelta(hours=24) <= now):
            store.set(_t(t["id"]), {"watch": False}, merge=True)
            if t.get("due_at") and now < t["due_at"] and t["starts_at"] < now - timedelta(hours=12):
                done = {r["student"] for r in store.list("ai_runs", where=("task", t["id"])) if r["status"] == "done"}
                for m in classroom.members(t["class_id"]):
                    if classroom.targeted(t["target"], m) and m["student"] not in done:
                        notification_service.tell(m["student"], ("جلستك بتقفل خلال يوم", topic_name(t, "ar")),
                                                  ("Your session closes within a day", topic_name(t, "en")), "ai_task", level="urgent")


def erase(uid: str) -> None:
    for r in store.list("ai_runs", where=("student", uid)):
        store.delete(f"ai_runs/{r['id']}")
    for t in store.list("ai_tasks", where=("teacher", uid)):
        delete(uid, t["id"])
