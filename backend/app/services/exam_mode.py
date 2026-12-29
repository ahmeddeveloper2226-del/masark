"""Exam mode: the last two weeks before an exam belong to the student's own mistakes.

  1 mistakes   the questions they got wrong, until each is answered right (weak_spots)
  2 topics     the topics behind them, one training each
  3 mock       a short exam without help over what they studied, the weak topics first; corrected at the end

Nothing is locked: `next` only says what helps most now. The mock exam is a session like a training (training.py,
kind "mock"), with questions on several topics.
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from app.core.exceptions import AIServiceError, MasarkError, NotFoundError
from app.services import academic, books, checker, curriculum, egyptian_books, explain_style, groq_service, mathtext, subject_catalog, training, weak_spots
from app.services import firestore_service as db
from app.services.docstore import new_id, now_utc, store
from app.services.schedule_service import to_date

DAYS = 14
QUESTIONS, MINUTES = 8, 40
MOCKS_PER_DAY = 2


def _mocks(uid: str) -> list[dict]:
    return [s for s in store.list(training._s(uid), order_by="created_at", descending=True, limit=60) if s["kind"] == "mock"]


def _next(days: int, left: int, topics: list, tested: bool) -> str:
    """What helps most now. The day itself and the evening before: nothing new any more."""
    if left:
        return "mistakes"
    if days <= 1:
        return "rest"
    return "topics" if topics else "rest" if tested else "mock"


def overview(uid: str, today: date, lang: str) -> list[dict]:
    """The subjects whose exam is near, the nearest first."""
    soon = [(d, e) for e in db.list_enrollments(uid) if (d := to_date(e.get("exam_date"))) and 0 <= (d - today).days <= DAYS]
    if not soon:
        return []
    weak, spots, mocks = training.agenda(uid, today, lang)["weak"], weak_spots.everything(uid), _mocks(uid)
    out = []
    for d, e in sorted(soon, key=lambda x: (x[0], x[1]["id"])):
        slug, mine = e.get("subject_slug"), [s for s in spots if s.get("enrollment_id") == e["id"]]
        left = sum(1 for s in mine if not s.get("resolved"))
        fixed = sum(1 for s in mine if s.get("resolved") and not s.get("dismissed"))
        topics = [t for t in weak if t["subject_slug"] == slug][:6]
        own = [s for s in mocks if s.get("enrollment_id") == e["id"]]
        done = [s for s in own if s["status"] == "done"]
        tested = bool(done) and (today - (to_date(done[0]["day"]) or today)).days < 2
        out.append({
            "enrollment_id": e["id"], "subject_slug": slug, "subject_name": academic._subject_label(slug or "", e.get("subject_name"), lang),
            "color": e.get("color_accent") or subject_catalog.color_for(slug or ""), "exam_date": d.isoformat(), "days_left": (d - today).days,
            "mistakes": {"left": left, "fixed": fixed}, "topics": topics,
            "mock": {"open": any(s["status"] == "open" for s in own), "minutes": MINUTES, "questions": QUESTIONS,
                     "results": [{"score": s["score"], "day": s["day"]} for s in done[:5]]},
            "next": _next((d - today).days, left, topics, tested),
        })
    return out


def _topics(uid: str, enrollment: dict) -> list[dict]:
    """What the mock is about: weak topics twice, everything else with evidence, then the lectures studied last."""
    slug = enrollment.get("subject_slug")
    known = [t for t in academic.topics(uid, "en") if t["subject_slug"] == slug and not t["is_lecture"]]
    chosen = [{"id": t["topic_id"], "name": t["name"], "weak": t["status"] in academic.OPEN} for t in known[:8]]
    have = {t["id"] for t in chosen}
    for lec in sorted(db.list_lectures(uid, enrollment["id"]), key=lambda x: str(x.get("lecture_date") or ""), reverse=True):
        for tid in lec.get("topic_ids") or []:
            if tid not in have and len(chosen) < 8:
                have.add(tid)
                chosen.append({"id": tid, "name": curriculum.label(tid, "en", None, lec.get("title") or ""), "weak": False})
    return chosen


def start_mock(uid: str, enrollment_id: str, today: date, lang: str) -> dict:
    e = db.get_enrollment(uid, enrollment_id)
    if not e:
        raise NotFoundError("Subject not found")
    recent = [s for s in _mocks(uid) if s.get("enrollment_id") == enrollment_id]
    for s in recent:
        if s["status"] == "open" and (to_date(s["day"]) or today) >= today - timedelta(days=3):
            return training.view(s, lang)  # carry on where they stopped
    if sum(1 for s in recent if s["day"] == today.isoformat()) >= MOCKS_PER_DAY:
        raise MasarkError("Two mock exams in one day are enough. Continue tomorrow.", status_code=429)
    topics = _topics(uid, {**e, "id": enrollment_id})
    if not topics:
        raise MasarkError("Nothing to test yet: choose the topics of your lectures first.", status_code=409)
    slug, name = e.get("subject_slug") or "", e.get("subject_name") or e.get("subject_slug")
    questions = _write(uid, name, slug, topics, [q["q"] for s in recent for q in s["questions"]][:24])
    sid = new_id()
    store.set(training._s(uid, sid), {
        "kind": "mock", "status": "open", "day": today.isoformat(), "topic_id": f"exam.{enrollment_id}",
        "topic_name": "امتحان تجريبي" if lang == "ar" else "Mock exam", "subject_slug": slug, "subject_name": name,
        "enrollment_id": enrollment_id, "lecture_id": None, "before": "ok", "lesson": "", "questions": questions, "bank": [],
        "total": len(questions), "results": [], "task": None, "created_at": now_utc()})
    return training.view(store.get(training._s(uid, sid)), lang)


def _write(uid: str, subject: str, slug: str, topics: list[dict], asked: list[str]) -> list[dict]:
    """In two halves: one answer of eight solved questions gets cut off."""
    profile = db.get_user(uid) or {}
    lang = explain_style.choice(profile, slug)
    missed = [m for t in topics[:4] for m in academic.missed_items(uid, t["id"], 2)][:6]
    ids, want = {t["id"] for t in topics}, QUESTIONS // 2
    names = "\n".join(f"{t['id']}: {t['name']}{' (weak: more questions)' if t['weak'] else ''}" for t in topics)
    book = books.for_topics([t["id"] for t in topics], 4800)
    out: list[dict] = []
    for half in ("This is the first half of the exam.", "This is the second half: other topics and other ideas than the first half."):
        prompt = f"""
Write {want} questions of a short mock exam for one Egyptian school student. Subject: {subject}. School year:
{profile.get('academic_level') or 'secondary'} {profile.get('academic_year') or ''}. Their real exam is in a few days.

TOPICS (id: name)
{names}

WHAT THEY GOT WRONG LATELY (data): test the same ideas with other numbers, never these questions again
{chr(10).join('- ' + m['question'][:260] for m in missed) or '- (nothing saved)'}

{egyptian_books.guide(slug)}

{book}

RULES
- {half}
- Like the real exam of this level: mostly exam difficulty, the first one easier. Each can be answered in writing in 1-5 lines, no choices,
  no drawing. Every number that is needed is given, with its unit. Nice numbers.
- "solution": solve it completely first and check the result in a second way.
- "answer": the model answer as the student should write it: every line of working on a line of its own, each formula between backticks, and
  the result with its unit at the end. Never only the result.
- Only what this level teaches, only well-established facts.
- Never one of these: {json.dumps([a[:140] for a in [*asked, *(q['q'] for q in out)]], ensure_ascii=False)}
- Language: {explain_style.talk(lang)} {explain_style.MATH}
Return ONE JSON object: {{"questions": [{{"topic": "id", "solution": "...", "q": "...", "answer": "..."}}]}}
""".strip()
        for _ in range(2):
            text, _m = groq_service.complete(prompt, models=groq_service.planner_models(), json_mode=True, max_tokens=7000,
                                             reasoning_effort="medium")
            new = _read(text, ids, topics[0]["id"], lang, slug, {q["q"] for q in out})
            new = checker.check(new, subject=subject, slug=slug, lang=lang, book=book[:3000])[0] if new else new
            if new:
                out += new[:want]
                break
    if len(out) < 3:
        raise AIServiceError("The mock exam could not be written. Try again shortly.")
    return out


def _read(text: str, ids: set[str], default: str, lang: str, slug: str, have: set[str]) -> list[dict]:
    try:
        rows = groq_service._parse_json(text).get("questions") or []
    except ValueError:
        return []
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        q, a = (explain_style.polish(mathtext.clean(r.get(k), n), lang, slug) for k, n in (("q", 800), ("answer", 2000)))
        if q and a and q not in have:
            a = checker.with_steps(a, str(r.get("solution") or ""), lang, slug)
            out.append({"q": q, "answer": a, "hint": "", "level": 3, "topic_id": r["topic"] if r.get("topic") in ids else default})
    return out
