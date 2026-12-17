"""
What a parent sees about a child, and what they are told about.

Everything is worked out from the student's own record at the moment it is asked for, inside the scopes the STUDENT
gave this parent (services/access.py). No AI: the same record always gives the same report, and it costs nothing.

  overview   how it goes now: one state with its reasons, what is unfinished, what comes next, whether training helped
  report     one week or month (any past one too), the whole child or one subject. The same report serves the student
             (about themselves) and a class teacher (their subject only); only the words of the advice differ
  tick       once a day, in the evening: what a parent should know since yesterday (missed work, a real change in
             results, a weakness that came back or got fixed, the weekly / monthly report). One push a day per child.
             On Friday the students who studied this week get their own report too

  users/{parent}/alerts/{id}   {student, kind, tone, text, at, seen, report}    deleted when the sharing ends
  links/{student}:{parent}     + checked_on, checked_at                         the last evening check
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone

import structlog

from app.core.exceptions import MasarkError
from app.services import access, academic, ai_tasks, catch_up, class_work, classroom, homework, notification_service, points
from app.services import firestore_service as db
from app.services.docstore import now_utc, store
from app.services.progress_service import _week_bounds
from app.services.reminders import _tz
from app.services.schedule_service import display_title, to_date, today_in_tz

log = structlog.get_logger()

KINDS = {"missed": "missed", "behind": "missed", "fell": "changes", "rose": "changes", "came_back": "changes",
         "fixed": "changes", "report": "reports", "teacher_report": "reports"}  # alert -> the setting that switches its push
SETTINGS = ("missed", "changes", "reports")
BIG_CHANGE = 0.2          # of a paper, against the average of the papers before it
FALLING = 0.15            # of a month's average
CHECK_FROM, CHECK_UNTIL = 18, 22   # the child's local time
REAL = ("exam", "homework")        # marked papers: a short test in the app is too small to alarm anybody
HANDED = ("submitted", "returned")


def _at(v) -> datetime:
    d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def _pct(v: float) -> str:
    return f"{round(v * 100)}%"


# ----------------------------------------------------------------------------- reading
def myself(uid: str) -> dict:
    """The "link" of a student to their own data."""
    return {"student": uid, "scopes": list(access.SCOPES), "role": "student"}


class Child:
    """One student as this viewer may see them. What was not shared is None, never an empty list."""

    def __init__(self, link: dict, lang: str, subject: str | None = None):
        self.uid, self.lang, self.viewer = link["student"], lang, link.get("role") or "parent"
        self.profile = db.get_user(self.uid) or {}
        self.tz = _tz(self.profile.get("timezone"))
        self.today = today_in_tz(self.profile.get("timezone"))
        self.name = points.public_name(self.profile)
        self.scopes = access.shared(link)
        self.progress, self.results = "progress" in self.scopes, "results" in self.scopes
        allowed = access.only(link, "results")  # a class teacher: the subjects of their classes
        only = ({subject} if allowed is None else {subject} & allowed) if subject else allowed
        mine = lambda x: only is None or x.get("subject_slug") in only  # noqa: E731
        self.lectures = self.subjects = self.homework = self.work = self.behind = None
        self.papers = self.topics = self.sessions = self.states = None
        if self.progress:
            self.subjects = {s["id"]: s for s in db.list_enrollments(self.uid) if mine(s)}
            self.lectures = [l for l in db.list_all_lectures_for_user(self.uid, list(self.subjects.values())) if l["enrollment_id"] in self.subjects]
            self.homework = homework.overview(self.uid, self.today, lang, scores=False, only=only)["open"]
            self.behind = None if only is not None else catch_up.status(self.uid, self.today)  # it is about everything together
            joined = {m["class_id"]: m["joined_at"] for m in classroom.memberships(self.uid)}
            given = [{**w, "type": w["kind"], "handed": w["state"] in HANDED, "waiting": w["state"] == "waiting"}
                     for w in class_work.list_for(self.uid, lang)]
            given += [{**t, "type": "session", "title": t["topic_name"], "handed": t["status"] == "done", "waiting": t["state"] == "waiting",
                       "subject_name": academic._subject_label(t["subject_slug"], None, lang)} for t in ai_tasks.list_for(self.uid, lang)]
            # what ended before they joined the class was never theirs to do
            self.work = [w for w in given if mine(w) and (w["handed"] or not w["due_at"] or w["due_at"] >= joined[w["class_id"]])]
        if self.results:
            academic.ensure_backfilled(self.uid)
            self.papers = [a for a in academic.assessments(self.uid, lang, limit=200, answers=False, only=only) if a["source"] != "self_rating"]
            self.topics = academic.topics(self.uid, lang, only)
            self.states = {s["id"]: s for s in store.list(f"users/{self.uid}/topic_states")}
            self.sessions = [s for s in store.list(f"users/{self.uid}/training", where=("status", "done")) if mine(s) and s["kind"] != "mock"]

    def day(self, v) -> date:
        return min(_at(v).astimezone(self.tz).date(), self.today)

    def subject_name(self, s: dict) -> str:
        return academic._subject_label(s.get("subject_slug") or "", s.get("subject_name"), self.lang)

    def scored(self) -> list[tuple[date, dict]]:
        """Results that measure something: not the training right after its own lesson."""
        return [(self.day(a["at"]), a) for a in self.papers or [] if a.get("score") is not None and a["kind"] not in academic.HELPED]

    def missing(self, start: date, end: date) -> list[dict]:
        """What teachers gave, with an end inside these days, that was not handed in."""
        now = now_utc()
        return [w for w in self.work or [] if not w["handed"] and w["due_at"] and w["due_at"] < now
                and start <= _at(w["due_at"]).astimezone(self.tz).date() <= end]


# ----------------------------------------------------------------------------- did the training help?
def interventions(c: Child) -> list[dict]:
    """Per topic the student trained on: the level before the first training, and what TESTS say since then.
    The training itself is never the proof: it is answered right after its own lesson."""
    if c.sessions is None:
        return []
    known, by_topic = {t["topic_id"]: t for t in c.topics or []}, {}
    for s in c.sessions:
        if s["kind"] == "training":
            by_topic.setdefault(s["topic_id"], []).append(s)
    out = []
    for tid, runs in by_topic.items():
        t, evidence = known.get(tid), (c.states.get(tid) or {}).get("evidence") or []
        if not t:
            continue
        first, last = min(_at(r["created_at"]) for r in runs), max(runs, key=lambda r: _at(r["finished_at"]))
        earlier = [e for e in evidence if _at(e["at"]) < first]
        before = academic.compute_state(earlier)["estimate"] if earlier else None
        tested = [e for e in evidence if _at(e["at"]) >= first and e.get("kind") not in academic.HELPED]
        now = academic.compute_state(earlier + tested)["estimate"]  # without the training's own answers
        if not tested:
            outcome = "waiting"
        elif t["status"] in ("resolved", "strong"):
            outcome = "fixed"
        elif before is not None and now is not None and now >= before + 0.1:
            outcome = "better"
        else:
            outcome = "same"
        due = to_date((store.get(f"users/{c.uid}/rechecks/{tid}") or {}).get("due")) if not tested else None
        out.append({"topic_id": tid, "name": t["name"], "subject_name": t["subject_name"], "subject_slug": t["subject_slug"],
                    "sessions": len(runs), "score": last.get("score"), "last_at": _at(last["finished_at"]).isoformat(),
                    "by_teacher": any(r.get("task") for r in runs), "before": before, "now": now if tested else None,
                    "outcome": outcome, "test_on": due.isoformat() if due else None})
    return sorted(out, key=lambda x: x["last_at"], reverse=True)


# ----------------------------------------------------------------------------- what is open, what comes next
def unfinished(c: Child) -> list[dict]:
    out = [{"type": w["type"], "title": w["title"], "subject_name": w["subject_name"], "due": _at(w["due_at"]).astimezone(c.tz).date().isoformat(),
            "from_teacher": True} for w in c.missing(c.today - timedelta(days=14), c.today)]
    out += [{"type": "homework", "title": h["lecture_title"], "subject_name": h["subject_name"], "due": h["due"], "from_teacher": False}
            for h in c.homework or [] if h["late"]]
    return sorted(out, key=lambda x: (not x["from_teacher"], x["due"]))


def upcoming(c: Child, days: int = 7) -> list[dict]:
    if not c.progress:
        return []
    until, out = c.today + timedelta(days=days), []
    for w in c.work:
        when = _at(w["starts_at"] if w["waiting"] else w["due_at"]).astimezone(c.tz).date() if (w["waiting"] or w["due_at"]) else None
        if not w["handed"] and when and c.today <= when <= until and (w["waiting"] or w["due_at"] > now_utc()):
            out.append({"type": w["type"], "title": w["title"], "subject_name": w["subject_name"], "day": when.isoformat(), "starts": w["waiting"]})
    planned = set()
    for lec in c.lectures:
        d, subj = to_date(lec.get("lecture_date")), c.subjects.get(lec["enrollment_id"])
        if d and subj and c.today <= d <= until:
            planned.add((lec["enrollment_id"], d))
            if not lec.get("completed_at"):
                out.append({"type": "lecture", "title": display_title(lec, c.lang), "subject_name": c.subject_name(subj), "day": d.isoformat(), "starts": True})
    for eid, s in c.subjects.items():
        for k in range(days + 1):
            d = c.today + timedelta(days=k)
            if d.weekday() in {*(s.get("upload_days") or []), *(s.get("offline_days") or [])} and (eid, d) not in planned:
                out.append({"type": "lecture", "title": "", "subject_name": c.subject_name(s), "day": d.isoformat(), "starts": True})
        exam = to_date(s.get("exam_date"))
        if exam and c.today <= exam <= c.today + timedelta(days=30):
            out.append({"type": "final", "title": "", "subject_name": c.subject_name(s), "day": exam.isoformat(), "starts": True})
    return sorted(out, key=lambda x: (x["day"], x["type"] == "lecture"))


# ----------------------------------------------------------------------------- now
def _month(c: Child) -> tuple[float | None, float | None]:
    """(the average of the last 4 weeks, its change against the 4 weeks before)."""
    scored = c.scored()
    last = [a["score"] for d, a in scored if d > c.today - timedelta(days=28)]
    before = [a["score"] for d, a in scored if c.today - timedelta(days=56) < d <= c.today - timedelta(days=28)]
    return _mean(last), round(_mean(last) - _mean(before), 3) if len(last) >= 2 and len(before) >= 2 else None


def _state(c: Child, late: list[dict], change: float | None) -> tuple[str, list[str]]:
    """good | watch | attention | new, always with its reasons in words."""
    en, bad, soft = c.lang == "en", [], []
    missed = [x for x in late if x["from_teacher"]]
    if c.behind and c.behind["behind"]:
        n, d = c.behind["overdue_items"], c.behind["oldest_days"]
        bad.append(f"Fell behind. Late tasks: {n}, the oldest since {d} days" if en else f"عليه تراكم. المهام المتأخرة: {n}، وأقدمها من {d} يوم")
    if missed:
        text = f"Not handed in to the teacher: {len(missed)}" if en else f"حاجات متسلمتش للمدرس: {len(missed)}"
        (bad if len(missed) >= 2 else soft).append(text)
    if change is not None and change <= -FALLING:
        bad.append(f"Results dropped by {_pct(-change)} this month" if en else f"النتايج نزلت {_pct(-change)} الشهر ده")
    back = [t["name"] for t in c.topics or [] if t["status"] == "recurring"]
    if back:
        soft.append(("Keeps coming back: " if en else "نقط ضعف بترجع: ") + ("، " if not en else ", ").join(back[:2]))
    if bad:
        return "attention", bad + soft
    if soft:
        return "watch", soft
    if not c.progress and not c.results:
        return "new", ["Only the weekly plan is shared with you" if en else "مشارك معاك خطة الأسبوع بس"]
    if not c.lectures and not c.papers:
        return "new", ["Nothing recorded yet" if en else "لسه مفيش حاجة متسجلة"]
    good = []
    if change is not None and change >= FALLING:
        good.append(f"Results went up by {_pct(change)} this month" if en else f"النتايج زادت {_pct(change)} الشهر ده")
    if c.progress:
        good.append("Nothing is late" if en else "مفيش حاجة متأخرة")
    return "good", good or (["No weakness keeps coming back"] if en else ["مفيش نقط ضعف بترجع"])


def card(c: Child) -> dict:
    """The child on the parent's first page."""
    late, (average, change) = unfinished(c), _month(c)
    state, reasons = _state(c, late, change)
    return {"uid": c.uid, "name": c.name, "grade": points.grade_key(c.profile), "photo_url": c.profile.get("photo_url"), "scopes": c.scopes,
            "state": state, "reasons": reasons, "average": average, "change": change, "unfinished": len(late) if c.progress else None,
            "weak": sum(t["status"] in ("weak", "recurring") for t in c.topics) if c.results else None}


def overview(c: Child) -> dict:
    late, scored, start = unfinished(c), c.scored(), _week_bounds(c.today)[0]
    weeks = []
    for k in range(7, -1, -1):
        w = start - timedelta(weeks=k)
        got = [a["score"] for d, a in scored if w <= d <= w + timedelta(days=6)]
        weeks.append({"week": w.isoformat(), "average": _mean(got), "results": len(got)})
    return {**card(c), "today": c.today.isoformat(), "late": late[:20], "upcoming": upcoming(c)[:20],
            "weeks": weeks if c.results else None, "training": interventions(c)[:20] if c.results else None}


# ----------------------------------------------------------------------------- a report
def period(kind: str, on: date) -> tuple[date, date]:
    if kind == "month":
        start = on.replace(day=1)
        return start, (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return _week_bounds(on)


def _status_on(topic: dict, day: date, c: Child) -> str | None:
    past = [h for h in topic["history"] or [] if c.day(h["at"]) <= day]
    return past[-1]["status"] if past else None


def report(c: Child, kind: str, on: date) -> dict:
    start, end = period(kind, min(on, c.today))
    before = period(kind, start - timedelta(days=1))
    inside = lambda d: start <= d <= end  # noqa: E731
    out: dict = {"student": c.uid, "name": c.name, "period": kind, "start": start.isoformat(), "end": end.isoformat(), "running": end >= c.today,
                 "scopes": c.scopes, "lectures": None, "handed": None, "missed": None, "late_homework": None, "results": None, "average": None,
                 "before": None, "new_weak": None, "fixed": None, "open": None, "training": None, "mistakes": None, "hardest": None, "history": None}
    busy: set[date] = set()
    if c.progress:
        done = [(c.day(x["completed_at"]), x) for x in c.lectures if x.get("completed_at")]
        busy |= {d for d, _ in done if inside(d)}
        out["lectures"] = sum(inside(d) for d, _ in done)
        out["handed"] = sum(1 for w in c.work if w["handed"] and w["due_at"] and inside(_at(w["due_at"]).astimezone(c.tz).date()))
        out["missed"] = [{k: w[k] for k in ("type", "title", "subject_name")} for w in c.missing(start, end)]
        out["late_homework"] = [{"title": h["lecture_title"], "subject_name": h["subject_name"]} for h in c.homework if h["late"] and inside(to_date(h["due"]))]
    if c.results:
        scored = c.scored()
        now, old = [a for d, a in scored if inside(d)], [a for d, a in scored if before[0] <= d <= before[1]]
        busy |= {c.day(a["at"]) for a in c.papers if inside(c.day(a["at"]))}
        out["average"], out["before"] = _mean([a["score"] for a in now]), _mean([a["score"] for a in old])
        out["results"] = [{k: a[k] for k in ("title", "kind", "source", "subject_name", "at", "score", "marks", "max_marks")} for a in now][:25]
        by: dict[str, dict] = {}
        for group, rows in (("now", now), ("old", old)):
            for a in rows:
                by.setdefault(a["subject_slug"], {"subject_slug": a["subject_slug"], "subject_name": a["subject_name"], "now": [], "old": []})[group].append(a["score"])
        out["mistakes"], out["hardest"] = _questions(c, now)
        out["history"] = _history(scored, kind, start)
        out["subjects"] = sorted(({**s, "now": _mean(s["now"]), "old": _mean(s["old"]), "results": len(s["now"])} for s in by.values() if s["now"]),
                                 key=lambda s: s["now"])
        brief = lambda t: {k: t[k] for k in ("topic_id", "name", "subject_name", "estimate")}  # noqa: E731
        was, then = ({t["topic_id"]: _status_on(t, d, c) for t in c.topics} for d in (start - timedelta(days=1), end))
        out["open"] = [{**brief(t), "status": then[t["topic_id"]]} for t in c.topics if then[t["topic_id"]] in academic.OPEN]
        out["new_weak"] = [{**brief(t), "status": then[t["topic_id"]]} for t in c.topics
                           if then[t["topic_id"]] in academic.OPEN and was[t["topic_id"]] not in academic.OPEN]
        out["fixed"] = [brief(t) for t in c.topics if then[t["topic_id"]] == "resolved" and was[t["topic_id"]] != "resolved"]
        ran = {s["topic_id"] for s in c.sessions if inside(c.day(s["finished_at"]))}
        out["sessions"] = sum(inside(c.day(s["finished_at"])) for s in c.sessions)
        out["training"] = [x for x in interventions(c) if x["topic_id"] in ran]
    out["days"] = len(busy)
    out["advice"] = _advice(c, out)
    return out


def _questions(c: Child, papers: list[dict]) -> tuple[list[dict], list[dict]]:
    """Question by question: why marks were lost, and the five questions that cost the most."""
    names, why, cost = {t["topic_id"]: t["name"] for t in c.topics or []}, {}, []
    for a in papers:
        for i in a["items"]:
            if i["score"] >= 0.85:
                continue
            if i.get("mistake"):
                why[i["mistake"]] = why.get(i["mistake"], 0) + 1
            most = float(i.get("max_marks") or 1)
            cost.append({"question": (i.get("question") or "")[:400], "subject_name": a["subject_name"], "lost": round(most * (1 - i["score"]), 2),
                         "out_of": i.get("max_marks"), "topic": next((names[t] for t in i.get("topic_ids") or [] if t in names), None), "at": a["at"]})
    return ([{"mistake": k, "count": n} for k, n in sorted(why.items(), key=lambda x: -x[1])[:4]],
            sorted(cost, key=lambda q: -q["lost"])[:5])


def _history(scored: list[tuple[date, dict]], kind: str, start: date) -> list[dict]:
    """The average of this period and the five before it."""
    out, at = [], start
    for _ in range(6):
        a, b = period(kind, at)
        got = [x["score"] for d, x in scored if a <= d <= b]
        out.append({"start": a.isoformat(), "average": _mean(got), "results": len(got)})
        at = a - timedelta(days=1)
    return out[::-1]


def _advice(c: Child, r: dict) -> list[str]:
    """What to do next, in the words of who reads it. At most three, the most useful first, never blame."""
    if c.viewer != "parent":
        return _next_steps(c, r)
    en, out = c.lang == "en", []
    if r["missed"]:
        t = r["missed"][0]["title"]
        out.append(f"Ask about “{t}”, which was not handed in. If more time is needed, the teacher can be messaged from the app." if en
                   else f"اسأله عن «{t}» اللي متسلمش. لو محتاج وقت، يقدر يكتب للمدرس من التطبيق.")
    if c.behind and c.behind["behind"] and r["running"]:
        out.append("Agree on a fixed hour every day for the late work. The catch-up plan in the app spreads it over days." if en
                   else "اتفقوا على ساعة ثابتة كل يوم للمتأخر. خطة التعويض في التطبيق بتوزعه على الأيام.")
    down = [s for s in r.get("subjects") or [] if s["old"] is not None and s["now"] <= s["old"] - FALLING]
    if down:
        out.append(f"{down[0]['subject_name']} went down. Ask calmly what was hard in it." if en
                   else f"النتايج نزلت في {down[0]['subject_name']}. اسأله بهدوء إيه اللي كان صعب فيها.")
    trained = {x["topic_id"]: x for x in r["training"] or []}
    hard = [t for t in r["open"] or [] if t["status"] == "recurring"]
    if hard:
        out.append(f"“{hard[0]['name']}” keeps coming back. If training did not fix it, the teacher should know." if en
                   else f"«{hard[0]['name']}» بترجع كل شوية. لو التدريب محلهاش، المدرس لازم يعرف.")
    idle = [t for t in r["open"] or [] if t["status"] == "weak" and t["topic_id"] not in trained]
    if idle:
        out.append(f"One short training on “{idle[0]['name']}” in the app is the best next step." if en
                   else f"أحسن خطوة جاية: تدريب قصير في التطبيق على «{idle[0]['name']}».")
    waiting = [x for x in trained.values() if x["outcome"] == "waiting"]
    if waiting:
        out.append(f"“{waiting[0]['name']}” was trained but not tested yet. The short test in the app shows if it is really fixed." if en
                   else f"اتدرب على «{waiting[0]['name']}» ولسه متاختبرش. الاختبار القصير في التطبيق هيبين اتحلت ولا لأ.")
    if not out and (r["lectures"] or r["results"]):
        out.append("Nothing worrying. A kind word from you makes a difference." if en else "مفيش حاجة تقلق. كلمة تشجيع منك هتفرق.")
    return out[:3]


def _next_steps(c: Child, r: dict) -> list[str]:
    en, me, out = c.lang == "en", c.viewer == "student", []
    trained = {x["topic_id"]: x for x in r["training"] or []}
    if r["missed"]:
        t = r["missed"][0]["title"]
        out.append((f"Start with “{t}”: it was not handed in." if en else f"ابدأ بـ«{t}»، لسه متسلمش.") if me else
                   (f"Not handed in: “{t}”" + (f" and {len(r['missed']) - 1} more" if len(r["missed"]) > 1 else "") if en
                    else f"متسلمش: «{t}»" + (f" و{len(r['missed']) - 1} كمان" if len(r["missed"]) > 1 else "")))
    waiting = [x for x in trained.values() if x["outcome"] == "waiting"]
    if waiting:
        n = waiting[0]["name"]
        out.append((f"You trained on “{n}”. The short test proves you have got it." if en else f"اتدربت على «{n}». الاختبار القصير هيأكد إنك فهمتها.") if me else
                   (f"“{n}” was trained but not tested: give a short test on it." if en else f"اتدرب على «{n}» ولسه متاختبرش: اديله اختبار قصير عليها."))
    for t in [t for t in r["open"] or [] if t["status"] in ("recurring", "weak")][:2]:
        again, n = t["status"] == "recurring", t["name"]
        if me:
            out.append((f"“{n}” keeps coming back: train on it, then ask your teacher about what is still not clear." if again else f"One training on “{n}” is your best next step.") if en
                       else (f"«{n}» بترجع كل شوية: اتدرب عليها، واسأل مدرسك في اللي لسه مش واضح." if again else f"أحسن خطوة جاية: تدريب على «{n}»."))
        else:
            out.append((f"“{n}” " + ("keeps coming back: explain it again another way." if again else "is weak: an AI session on it would help.")) if en
                       else f"«{n}» " + ("بترجع كل شوية: محتاجة تتشرح تاني بطريقة تانية." if again else "ضعيفة: جلسة ذكاء اصطناعي عليها هتساعد."))
    better = [s for s in r.get("subjects") or [] if s["old"] is not None and s["now"] >= s["old"] + 0.1]
    if better and me:
        s = better[0]
        out.insert(0, f"{s['subject_name']} went up from {_pct(s['old'])} to {_pct(s['now'])}. Keep going!" if en
                   else f"{s['subject_name']} طلعت من {_pct(s['old'])} لـ{_pct(s['now'])}. كمل كده!")
    if not out and me and (r["lectures"] or r["results"]):
        out.append("Nothing is left open. Review an old lecture to keep it fresh." if en else "مفيش حاجة مفتوحة. راجع محاضرة قديمة عشان تفضل ثابتة.")
    return out[:3]


# ----------------------------------------------------------------------------- alerts
def _alerts(parent: str, aid: str = "") -> str:
    return f"users/{parent}/alerts" + (f"/{aid}" if aid else "")


def settings(profile: dict | None) -> dict:
    on = (profile or {}).get("family_alerts") or {}
    return {k: bool(on.get(k, True)) for k in SETTINGS}


def add_alert(parent: str, student: str, key: str, kind: str, tone: str, text: str, report_of: dict | None = None) -> bool:
    """False when this parent was told already."""
    aid = hashlib.sha1(f"{student}|{key}".encode()).hexdigest()[:24]
    return store.create(_alerts(parent, aid), {"student": student, "kind": kind, "tone": tone, "text": text[:300], "seen": False,
                                               "report": report_of, "at": now_utc()})


def alerts(parent: str, limit: int = 40) -> list[dict]:
    return store.list(_alerts(parent), order_by="at", descending=True, limit=limit)


def seen(parent: str) -> None:
    for a in alerts(parent):
        if not a["seen"]:
            store.set(_alerts(parent, a["id"]), {"seen": True}, merge=True)


def _news(c: Child, since: datetime, now: datetime) -> list[tuple[str, str, str, str, dict | None]]:
    """(key, kind, tone, text, report) of what happened in (since, now]. The bad news first."""
    en, out = c.lang == "en", []
    new = lambda v: since < _at(v) <= now  # noqa: E731
    for w in c.missing(c.today - timedelta(days=8), c.today):
        if new(w["due_at"]):
            out.append((f"missed:{w['type']}:{w['id']}", "missed", "bad",
                        f"“{w['title']}” ({w['subject_name']}) was not handed in on time" if en else f"«{w['title']}» ({w['subject_name']}) متسلمش في ميعاده", None))
    if c.behind and c.behind["behind"]:
        n = c.behind["overdue_items"]
        out.append((f"behind:{_week_bounds(c.today)[0]}", "behind", "bad", f"Fell behind. Late tasks: {n}" if en else f"عليه تراكم. المهام المتأخرة: {n}", None))
    if c.results:
        created = {a["id"]: a.get("created_at") for a in store.list(f"users/{c.uid}/assessments", order_by="at", descending=True, limit=30)}
        papers = [a for a in c.papers if a["kind"] in REAL and a.get("score") is not None]  # newest first
        for k, a in enumerate(papers[:10]):
            if not created.get(a["id"]) or not new(created[a["id"]]):
                continue
            old = [x["score"] for x in papers[k + 1:] if x["subject_slug"] == a["subject_slug"]][:5]
            if len(old) < 2:
                continue
            usual, got = _mean(old), a["score"]
            if got <= usual - BIG_CHANGE:
                out.append((f"paper:{a['id']}", "fell", "bad", f"{a['subject_name']}: {_pct(got)} in “{a['title']}”, the usual is {_pct(usual)}" if en
                            else f"{a['subject_name']}: جاب {_pct(got)} في «{a['title']}»، والمعتاد {_pct(usual)}", None))
            elif got >= usual + BIG_CHANGE:
                out.append((f"paper:{a['id']}", "rose", "good", f"{a['subject_name']}: {_pct(got)} in “{a['title']}”, up from the usual {_pct(usual)}" if en
                            else f"{a['subject_name']}: جاب {_pct(got)} في «{a['title']}»، أعلى من المعتاد {_pct(usual)}", None))
        for t in c.topics:
            last = (t["history"] or [None])[-1]
            if last and last["status"] in ("recurring", "resolved") and new(last["at"]):
                back = last["status"] == "recurring"
                text = (f"A weakness came back: {t['name']} ({t['subject_name']})" if back else f"Fixed a weakness: {t['name']} ({t['subject_name']})") if en else \
                    (f"نقطة ضعف رجعت: {t['name']} ({t['subject_name']})" if back else f"صلح نقطة ضعف: {t['name']} ({t['subject_name']})")
                out.append((f"topic:{t['topic_id']}:{last['at']}", "came_back" if back else "fixed", "bad" if back else "good", text, None))
    if c.today.weekday() == 4:  # Friday closes the school week
        out.append(_report_news(c, "week", c.today))
    if c.today.day == 1:
        out.append(_report_news(c, "month", c.today - timedelta(days=1)))
    return sorted(out, key=lambda x: x[2] != "bad")


def _report_news(c: Child, kind: str, on: date) -> tuple[str, str, str, str, dict]:
    r, en = report(c, kind, on), c.lang == "en"
    facts = []
    if r["lectures"] is not None:
        facts.append(f"lectures finished: {r['lectures']}" if en else f"محاضرات خلصها: {r['lectures']}")
    if r["average"] is not None:
        facts.append(f"average {_pct(r['average'])}" if en else f"متوسط النتايج {_pct(r['average'])}")
    if r["missed"]:
        facts.append(f"not handed in: {len(r['missed'])}" if en else f"متسلمش للمدرس: {len(r['missed'])}")
    head = {"week": "The week's report" if en else "تقرير الأسبوع", "month": "The month's report" if en else "تقرير الشهر"}[kind]
    return (f"report:{kind}:{r['start']}", "report", "info", f"{head}: " + (", " if en else "، ").join(facts) if facts else head,
            {"period": kind, "on": r["start"]})


def check(link: dict, now: datetime) -> int:
    """The evening look at one child for one parent. Returns how many new alerts there are."""
    profile = db.get_user(link["student"]) or {}
    local = now.astimezone(_tz(profile.get("timezone")))
    day = local.date().isoformat()
    if not CHECK_FROM <= local.hour < CHECK_UNTIL or link.get("checked_on") == day:
        return 0
    parent, path = link["viewer"], f"links/{link['student']}:{link['viewer']}"
    store.set(path, {"checked_on": day, "checked_at": now}, merge=True)  # first: a crash loses one evening, it never repeats one
    me = db.get_user(parent) or {}
    if access.role_of(me) != "parent":
        return 0
    c = Child(link, me.get("language", "ar"))
    since = max(_at(link.get("checked_at") or link["created_at"]), now - timedelta(days=7))
    told = [(kind, text) for key, kind, tone, text, rep in _news(c, since, now) if add_alert(parent, c.uid, key, kind, tone, text, rep)]
    if not store.get(path):  # the student ended the sharing meanwhile
        forget(parent, c.uid)
        return 0
    push(parent, me, c.uid, c.name, told)
    return len(told)


def push(parent: str, me: dict, student: str, name: str, told: list[tuple[str, str]]) -> None:
    """One push for everything new about this child, of the kinds the parent wants."""
    on = settings(me)
    texts = [text for kind, text in told if on[KINDS[kind]]]
    if texts:
        body = texts[0] + (f" (+{len(texts) - 1})" if len(texts) > 1 else "")
        notification_service.tell(parent, (name, body), (name, body), "family", route=f"/family/{student}")


def tick(now: datetime | None = None) -> int:
    n = 0
    for link in store.list("links", where=("role", "parent")):
        try:
            n += check(link, now or now_utc())
        except Exception:  # noqa: BLE001 - one family's failure must not stop the rest
            log.warning("family.check_failed", exc_info=True)
    return n


def students_tick(now: datetime | None = None) -> int:
    """Friday evening: their own report, for the students who did something this week."""
    now, n = now or now_utc(), 0
    if now.astimezone(_tz(None)).weekday() != 4:
        return 0
    week = points.current_week()
    for row in store.list("leaderboard_weeks", where=("week", week)):
        uid = row.get("uid")
        try:
            profile = (db.get_user(uid) if uid else None) or {}
            local = now.astimezone(_tz(profile.get("timezone")))
            if not profile or local.weekday() != 4 or not CHECK_FROM <= local.hour < CHECK_UNTIL or store.get(f"users/{uid}/inbox/week-{week}"):
                continue
            c = Child(myself(uid), profile.get("language", "ar"))
            _, _, _, text, _ = _report_news(c, "week", c.today)
            notification_service.tell(uid, ("تقرير أسبوعك جاهز", text.split(": ", 1)[-1]), ("Your week's report is ready", text.split(": ", 1)[-1]),
                                      "report", route="/report", key=f"week-{week}")
            n += 1
        except Exception:  # noqa: BLE001
            log.warning("family.student_report_failed", exc_info=True)
    return n


def teacher_report(student: str, rid: str, teacher: str) -> None:
    """A teacher shared a report with the parents: they hear about it now, not in the evening."""
    for link in access.links_of_student(student):
        if link["role"] == "parent" and "results" in access.shared(link):
            me = db.get_user(link["viewer"]) or {}
            text = f"A new report from {teacher}" if me.get("language") == "en" else f"تقرير جديد من {teacher}"
            if add_alert(link["viewer"], student, f"teacher:{rid}", "teacher_report", "info", text):
                push(link["viewer"], me, student, points.public_name(db.get_user(student) or {}), [("teacher_report", text)])


def forget(parent: str, student: str) -> None:
    access.forget_alerts(parent, student)


def save_settings(parent: str, changes: dict) -> dict:
    me = db.get_user(parent) or {}
    if access.role_of(me) != "parent":
        raise MasarkError("Only parent accounts have these settings.", status_code=403)
    new = {**settings(me), **{k: bool(v) for k, v in changes.items() if k in SETTINGS and v is not None}}
    db.create_or_update_user(parent, {"family_alerts": new})
    return new
