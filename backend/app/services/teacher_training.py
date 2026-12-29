"""
AI training for teachers, arranged by their school: one subject, a topic (or several, or a focus in the school's own words), an objective,
the teachers, a time, and one of two paths (teacher_paths/):

  skill   they know the lesson and learn to teach it well: first recording, six skills, a model lesson, small sections, last recording
  learn   they do not know the lessons yet: map of the curriculum, then study, test, plan and a simulated class for each lesson, then approval

From its start each teacher opens it on the dashboard and goes from stage to stage; they can ask the AI anything on the way. The school
sees where everybody is, the marks before and after, and later whether the results of that teacher's students in the topic moved.

Where to train is suggested from the results (`needs`): topics where a teacher's students struggle clearly more than
the other students of the school in the same topic. Many things decide students' results, so this is a place to offer
help, and it is worded that way.

  school_trainings/{id}              school, by, title, path, subject_slug, topic_id, topics, focus, objective, teachers, starts_at, due_at
  school_training_runs/{tid}:{uid}   lang, stage, d (what they did in each stage), chat, score, status, started_at, finished_at
  school_training_texts/{tid}:...    what the AI wrote for this training, once for all its teachers
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

import structlog

from app.core.exceptions import AIServiceError, MasarkError, NotFoundError
from app.services import (
    academic, books, classroom, curriculum, groq_service, lesson_library, mathtext, notification_service, schools, speech, subject_catalog, teacher_paths,
)
from app.services.docstore import new_id, now_utc, store
from app.services.teacher_paths import learn_path, skill_path

log = structlog.get_logger()

MAX_QUESTIONS = 25   # a teacher's own questions in one training
GAP = 0.15           # a teacher's students below the rest of the school, before it is suggested
MIN_STUDENTS = 3


def _t(tid: str) -> str:
    return f"school_trainings/{tid}"


def _r(tid: str, uid: str) -> str:
    return f"school_training_runs/{tid}:{uid}"


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def _day(v) -> date:
    return (v if isinstance(v, datetime) else datetime.fromisoformat(str(v))).date()


def _sub(slug: str, lang: str) -> str:
    return academic._subject_label(slug, None, lang)


def topic_text(t: dict, lang: str) -> str:
    if t.get("topic_id"):
        return curriculum.label(t["topic_id"], lang)
    if len(t.get("topics") or []) > 1:
        return (f"{len(t['topics'])} دروس" if len(t["topics"]) <= 10 else f"{len(t['topics'])} درس") if lang == "ar" else f"{len(t['topics'])} lessons"
    return t.get("focus") or _sub(t["subject_slug"], lang)


# ----------------------------------------------------------------------------- the school
def create(m: dict, data: dict) -> dict:
    only = schools.subjects_of(m)
    subject = data["subject_slug"]
    if m["role"] == "teacher" or (only is not None and subject not in only) or not subject_catalog.get(subject):
        raise MasarkError("Your role in the school does not allow this.", status_code=403)
    topic, path = data.get("topic_id"), data.get("path") or "skill"
    known = [t["id"] for t in curriculum.all_for(subject, "all")]
    topics = [x for x in known if x in (data.get("topics") or [])] if path == "learn" else []  # in the order of the curriculum
    if len(topics) > learn_path.MOST:
        raise MasarkError(f"Choose up to {learn_path.MOST} lessons.", status_code=422)
    topic = topic or (topics[0] if len(topics) == 1 else None)
    if topic and topic not in known:
        raise MasarkError("Choose a topic of this subject.", status_code=422)
    focus = " ".join((data.get("focus") or "").split())[:200]
    if not topic and not topics and not focus:
        raise MasarkError("Choose a topic, or write what the training is about.", status_code=422)
    staff = {p["uid"] for p in schools.staff(m["school"])}
    teachers = [u for u in dict.fromkeys(data.get("teachers") or []) if u in staff]
    if not teachers:
        raise MasarkError("Choose at least one teacher of the school.", status_code=422)
    starts = data.get("starts_at") or now_utc()
    if data.get("due_at") and data["due_at"] <= max(starts, now_utc()):
        raise MasarkError("The end has to be after the start.", status_code=422)
    tid = "trn_" + new_id()[:12]
    store.set(_t(tid), {"school": m["school"], "by": m["uid"], "title": " ".join((data.get("title") or "").split())[:120],
                        "subject_slug": subject, "topic_id": topic, "topics": topics or ([topic] if topic else []), "path": path, "focus": focus, "objective": (data.get("objective") or "").strip()[:500],
                        "teachers": teachers, "starts_at": starts, "due_at": data.get("due_at"), "announced": starts <= now_utc(),
                        "from_text": data.get("from_text") or "", "created_at": now_utc()})
    for x in topics or [topic]:
        books.want(x)
    t = store.get(_t(tid))
    if t["announced"]:
        _announce(t)
    return t


def _announce(t: dict) -> None:
    name = schools.name_of(t["school"])
    for u in t["teachers"]:
        notification_service.tell(u, (f"{name} جهزتلك تدريب", topic_text(t, "ar")), (f"{name} arranged a training for you", topic_text(t, "en")), "training")


def tick() -> None:
    now = now_utc()
    for t in store.list("school_trainings", where=("announced", False)):
        if t["starts_at"] <= now:
            store.set(_t(t["id"]), {"announced": True}, merge=True)
            _announce(t)


def _of_school(m: dict, tid: str) -> dict:
    t = store.get(_t(tid)) if "/" not in tid else None
    only = schools.subjects_of(m)
    if not t or t["school"] != m["school"] or m["role"] == "teacher" or (only is not None and t["subject_slug"] not in only):
        raise NotFoundError("Not found")
    return t


def state(t: dict) -> str:
    return "waiting" if t["starts_at"] > now_utc() else "closed" if t.get("due_at") and t["due_at"] < now_utc() else "open"


def brief(t: dict, lang: str) -> dict:
    runs = store.list("school_training_runs", where=("training", t["id"]))
    return {**{k: t.get(k) for k in ("id", "title", "subject_slug", "topic_id", "focus", "objective", "starts_at", "due_at", "created_at")}, "path": t.get("path") or "skill",
            "topic": topic_text(t, lang), "subject_name": _sub(t["subject_slug"], lang), "state": state(t),
            "teachers": len(t["teachers"]), "done": sum(r["status"] == "done" for r in runs)}


def listing(m: dict, lang: str) -> list[dict]:
    only = schools.subjects_of(m)
    rows = [t for t in store.list("school_trainings", where=("school", m["school"])) if only is None or t["subject_slug"] in only]
    return [brief(t, lang) for t in sorted(rows, key=lambda t: t["created_at"], reverse=True)[:200]]


def delete(m: dict, tid: str) -> None:
    t = _of_school(m, tid)
    for r in store.list("school_training_runs", where=("training", tid)):
        store.delete(f"school_training_runs/{r['id']}")
    for x in store.list("school_training_texts", where=("training", tid)):
        store.delete(f"school_training_texts/{x['id']}")
    lesson_library.forget_task(tid)
    store.delete(_t(t["id"]))


def _students_scores(sid: str, uid: str, t: dict, start: date, end: date) -> list[float]:
    """Results of this teacher's students in the topic (or the subject) of the training, in these days."""
    out = []
    for c in store.list("classes", where=("teacher", uid)):
        if c.get("school") != sid or c["subject_slug"] != t["subject_slug"]:
            continue
        for mem in classroom.members(c["id"]):
            for a in store.list(f"users/{mem['student']}/assessments", where=("subject_slug", t["subject_slug"])):
                if a.get("score") is None or a["kind"] in academic.HELPED or not start <= _day(a["at"]) <= end:
                    continue
                topics = set(t.get("topics") or ([t["topic_id"]] if t.get("topic_id") else []))
                if not topics:
                    out.append(a["score"])
                    continue
                out += [i["score"] for i in a.get("items") or [] if topics & set(i.get("topic_ids") or [])]
    return out


def _shown(t: dict, r: dict) -> dict:
    """What the school sees of one teacher's way: where they are, the marks, and why; not every word they wrote."""
    d, stage = r.get("d") or {}, r.get("stage")
    if not stage:
        return {"stage": None, "steps": 0, "step": 0}
    if t.get("path") == "learn":
        n, per = len(learn_path.topics(t)), 4
        ls = [d["lessons"].get(str(i)) or {} for i in range(n)]
        done = 1 if d.get("map") else 0
        done += sum(bool(x.get("questions") or x.get("test_best")) + bool(x.get("test_best")) + bool((x.get("design") or {}).get("passed")) + bool(x.get("class_best")) for x in ls)
        return {"stage": stage, "step": done, "steps": 1 + n * per, "result": d.get("result"),
                "lessons": [{"name": learn_path.name(t, i, r["lang"]), "test": x.get("test_best") or None, "tries": x.get("test_tries", 0), "design": (x.get("design") or {}).get("score"),
                             "teaching": (x.get("class_best") or {}).get("teaching"), "engagement": (x.get("class_best") or {}).get("engagement")} for i, x in enumerate(ls)]}
    keep = ("marks", "why", "score", "measured", "strengths", "problems")
    first, last = ({k: d[s][k] for k in keep} if d.get(s) else None for s in ("baseline", "final"))
    return {"stage": stage, "step": len(skill_path.STAGES) if last else skill_path.STAGES.index(stage), "steps": len(skill_path.STAGES), "first": first, "last": last,
            "skills": {k: v["best"] for k, v in (d.get("skills") or {}).items()}}


def report(m: dict, tid: str, lang: str) -> dict:
    t = _of_school(m, tid)
    runs = {r["uid"]: r for r in store.list("school_training_runs", where=("training", tid))}
    names = {p["uid"]: p["name"] for p in schools.staff(m["school"])}
    today, start = now_utc().date(), _day(t["starts_at"])
    rows = []
    for u in t["teachers"]:
        r = runs.get(u) or {}
        done_on = _day(r["finished_at"]) if r.get("finished_at") else None
        before = _students_scores(m["school"], u, t, start - timedelta(days=60), start - timedelta(days=1))
        after = _students_scores(m["school"], u, t, done_on + timedelta(days=1), today) if done_on else []
        rows.append({"uid": u, "name": names.get(u) or classroom.teacher_name(u), "status": r.get("status", "none"), "score": r.get("score"),
                     "asked": sum(x["role"] == "teacher" for x in r.get("chat") or []),
                     **_shown(t, r),
                     "students_before": _mean(before), "students_after": _mean(after), "results_after": len(after)})
    done = [r for r in rows if r["status"] == "done"]
    moved = [r for r in done if r["students_before"] is not None and r["students_after"] is not None]
    return {**brief(t, lang), "rows": rows, "summary": {
        "teachers": len(rows), "started": sum(r["status"] != "none" for r in rows), "done": len(done),
        "average": _mean([r["score"] for r in done if r["score"] is not None]), "questions": sum(r["asked"] for r in rows),
        "compared": len(moved), "improved": sum(r["students_after"] > r["students_before"] + 0.02 for r in moved)}}


def needs(m: dict, lang: str, days: int = 90) -> dict:
    """Topics where a teacher's students are clearly below the other students of the school in the same topic."""
    from app.services import school_insights
    if m["role"] == "teacher":
        raise MasarkError("Your role in the school does not allow this.", status_code=403)
    since = now_utc().date() - timedelta(days=days)
    scores: dict[str, dict[str, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))  # topic -> teacher -> student -> scores
    subject_of = {}
    for cls, rows in school_insights.collect(m["school"], schools.subjects_of(m)):
        for row in rows:
            for a in school_insights.real(row):
                if _day(a["at"]) < since:
                    continue
                for i in a.get("items") or []:
                    for tp in i.get("topic_ids") or []:
                        if not tp.startswith("lec."):
                            scores[tp][cls["teacher"]][row["student"]].append(i["score"])
                            subject_of[tp] = cls["subject_slug"]
    names = {p["uid"]: p["name"] for p in schools.staff(m["school"])}
    out = []
    for tp, by_teacher in scores.items():
        for u, studs in by_teacher.items():
            others = [x for v, s in by_teacher.items() if v != u for xs in s.values() for x in xs]
            others_n = sum(len(s) for v, s in by_teacher.items() if v != u)
            if len(studs) < MIN_STUDENTS or others_n < MIN_STUDENTS:
                continue
            mine = _mean([x for xs in studs.values() for x in xs])
            rest = _mean(others)
            if mine is not None and rest is not None and rest - mine >= GAP:
                out.append({"uid": u, "name": names.get(u) or classroom.teacher_name(u), "topic_id": tp, "topic": curriculum.label(tp, lang),
                            "subject_slug": subject_of[tp], "subject": _sub(subject_of[tp], lang), "theirs": mine, "others": rest,
                            "students": len(studs), "gap": round(rest - mine, 3)})
    return {"days": days, "suggestions": sorted(out, key=lambda x: -x["gap"])[:25]}


# ----------------------------------------------------------------------------- the teacher
def mine(uid: str, lang: str) -> list[dict]:
    m = schools.membership(uid)
    if not m:
        return []
    runs = {r["training"]: r for r in store.list("school_training_runs", where=("uid", uid))}
    out = []
    for t in store.list("school_trainings", where=("school", m["school"])):
        if uid in t["teachers"]:
            r = runs.get(t["id"]) or {}
            b = brief(t, lang)
            out.append({**{k: b[k] for k in ("id", "title", "topic", "subject_name", "objective", "starts_at", "due_at", "state")},
                        "status": r.get("status", "none"), "score": r.get("score")})
    return sorted(out, key=lambda x: (x["status"] == "done", x["starts_at"]), reverse=False)


def _for(uid: str, tid: str) -> dict:
    t = store.get(_t(tid)) if "/" not in tid else None
    m = schools.membership(uid)
    if not t or not m or m["school"] != t["school"] or uid not in t["teachers"]:
        raise NotFoundError("Not found")
    return t


def _about(t: dict) -> str:
    """What every prompt has to know."""
    what = topic_text(t, "en") if t.get("path") != "learn" or len(t.get("topics") or []) < 2 else "several lessons of the curriculum"
    return (f"Subject: {_sub(t['subject_slug'], 'en')}, Egyptian {books.grade_of(t.get('topic_id') or '') or 'preparatory and secondary school'}. Topic: {what}."
            + (f" THE RULES, checked by an expert, nothing may go against them:\n{curriculum.about('', t['topic_id'])}\n" if t.get("topic_id") and t["subject_slug"] == "arabic" else "")
            + (f"\n{books.for_topics(t.get('topics') or [t.get('topic_id')], 3000, rules=False)}\nThis book is the main reference: what it teaches, in its order and with its terms, is what counts.\n" if any(books.get(x or "") for x in t.get("topics") or [t.get("topic_id")]) else "")
            + (f" What the school wants from this training (data): {t['objective']}" if t.get("objective") else ""))


def _path_of(t: dict):
    return learn_path if t.get("path") == "learn" else skill_path


def _view(t: dict, r: dict) -> dict:
    path = _path_of(t)
    return {**{k: v for k, v in brief(t, r["lang"]).items() if k not in ("teachers", "done")}, "lang": r["lang"], "status": r["status"], "score": r.get("score"),
            "school": schools.name_of(t["school"]), "stage": r["stage"], "ready": path.ready(t, r), **path.view(t, r),
            "chat": r.get("chat") or [], "can_ask": sum(x["role"] == "teacher" for x in r.get("chat") or []) < MAX_QUESTIONS}


def open_(uid: str, tid: str, lang: str) -> dict:
    t = _for(uid, tid)
    r = store.get(_r(tid, uid))
    if r and (r.get("stage") or r["status"] == "done"):  # a finished training of the first kind has no stages: only its result is left
        return _view(t, r) if r.get("stage") else {**brief(t, lang), "status": "done", "score": r.get("score"), "stage": None}
    st = state(t)
    if st != "open":
        raise MasarkError("This training has not started yet." if st == "waiting" else "This training is closed.", status_code=409)
    store.set(_r(tid, uid), {"training": tid, "school": t["school"], "uid": uid, "lang": lang, "chat": [], "status": "open", "score": None,
                             "started_at": now_utc(), **_path_of(t).begin()})
    return _view(t, store.get(_r(tid, uid)))


def _run(uid: str, tid: str) -> tuple[dict, dict]:
    t = _for(uid, tid)
    r = store.get(_r(tid, uid))
    if not r or not r.get("stage"):
        raise MasarkError("Open the training first.", status_code=409)
    return t, r


def step(uid: str, tid: str, do: str, data: dict) -> dict:
    """One thing the teacher does in the stage they are in. `prepare`: the AI writes what this stage needs."""
    t, r = _run(uid, tid)
    if r["status"] == "done":
        raise MasarkError("You finished this training.", status_code=409)
    if state(t) == "closed":
        raise MasarkError("This training is closed.", status_code=409)
    path = _path_of(t)
    was = r["stage"]
    changes = (path.prepare(t, r, _about(t)) if do == "prepare" else path.act(t, r, do, data, _about(t))) or {}
    if changes:
        now = store.get(_r(tid, uid)) or {}
        if now.get("moved") != r.get("moved"):  # the same button twice, or a second window
            raise MasarkError("This step was already done.", status_code=409)
        if changes.get("status") == "done":
            changes["finished_at"] = now_utc()
        store.set(_r(tid, uid), {**changes, "moved": new_id()}, merge=True)
        if changes.get("status") == "done" and store.get(f"school_staff/{t['school']}:{t['by']}"):
            name = classroom.teacher_name(uid)
            notification_service.tell(t["by"], (f"{name} خلص التدريب", topic_text(t, "ar")), (f"{name} finished the training", topic_text(t, "en")), "training")
        if changes.get("stage", was) != was:
            log.info("training.stage", path=t.get("path") or "skill", stage=changes["stage"])
    return _view(t, store.get(_r(tid, uid)))


def listen(uid: str, tid: str, data: bytes, filename: str) -> dict:
    """A recording -> its words. The teacher reads them, corrects what the machine misheard, and sends them."""
    t, r = _run(uid, tid)
    words = f"{_sub(t['subject_slug'], 'en')}: {topic_text(t, 'en')}"
    return {"text": speech.transcribe(data, filename, language="ar" if r["lang"] == "ar" else "en", hint=words)}


def draw(uid: str, tid: str, text: str) -> dict:
    """The animation of a piece of this training."""
    from app.services import explain_style
    from app.services.animation import library
    t, r = _run(uid, tid)
    style = explain_style.for_subject(r["lang"], t["subject_slug"])
    return {"animation": library.visual(uid, text, subject=t["subject_slug"], style=style, today=now_utc().date(), shared=_ours(_view(t, r), text.strip()), extra="teaching", deep=True)}


def _ours(view: dict, text: str) -> bool:
    """Is this text the AI's own material, the same for every teacher? Then its animation is made once."""
    parts = [s["say"] for s in view.get("example") or []] + [p["text"] for p in (view.get("study") or {}).get("parts") or []] + [k["strong"] for k in view.get("skills") or []]
    return any(p.strip() == text for p in parts)


def ask(uid: str, tid: str, question: str) -> dict:
    t, r = _run(uid, tid)
    if sum(x["role"] == "teacher" for x in r["chat"]) >= MAX_QUESTIONS:
        raise MasarkError("You asked the most questions for this training.", status_code=429)
    question = " ".join(question.split())[:1200]
    if r["stage"] == "test":
        raise MasarkError("Finish the test first.", status_code=409)
    history = [{"role": "user" if x["role"] == "teacher" else "assistant", "content": x["text"]} for x in r["chat"][-10:]]
    system = (f"You are a friendly expert who trains a teacher. {_about(t)} They are in the stage '{r['stage']}' of their training"
              + (f", at the lesson {learn_path.name(t, r['d']['at'], 'en')}" if t.get("path") == "learn" else "") + ". "
              f"Answer the teacher's question briefly and practically, with a small example. Only well-established facts; say so when unsure. {teacher_paths.rule(r['lang'])}")
    try:
        text, _ = groq_service.complete(question, history=history, system=system, models=[groq_service.settings.GROQ_MODEL], max_tokens=900)
    except AIServiceError as exc:
        raise MasarkError("The AI is busy right now. Try again in a minute.", status_code=503) from exc
    chat = [*r["chat"], {"role": "teacher", "text": question, "at": now_utc()}, {"role": "ai", "text": mathtext.clean(text, 4000), "at": now_utc()}]
    store.set(_r(tid, uid), {"chat": chat}, merge=True)
    return _view(t, store.get(_r(tid, uid)))


def forget(sid: str, uid: str) -> None:
    for r in store.list("school_training_runs", where=("uid", uid)):
        if r["school"] == sid:
            store.delete(f"school_training_runs/{r['id']}")
    for t in store.list("school_trainings", where=("school", sid)):
        if uid in t["teachers"]:
            store.set(_t(t["id"]), {"teachers": [x for x in t["teachers"] if x != uid]}, merge=True)
