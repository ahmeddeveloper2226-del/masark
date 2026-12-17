"""
The academic record: every graded answer a student ever gives, from any source, attached to topics.

  users/{uid}/assessments/{id}     one test / exam / homework / review / practice, with its graded items
  users/{uid}/topic_states/{tid}   one topic: the evidence about it and what that evidence says

Principles
  * Evidence, not opinions. Each item keeps its SOURCE and whether a human VERIFIED it; a teacher's mark
    counts more than an AI's guess, a self-rating counts least.
  * A topic's status is COMPUTED from its evidence (`compute_state`, pure code): the same evidence always
    gives the same status and the same history, so it can be explained, rebuilt and tested.
  * Results from outside (a teacher, an uploaded paper, Sahahly) enter through the same `record()`.
    `external` = {"system", "id"} makes re-sending a result update it instead of duplicating it.

Status of a topic
  ok         some evidence, no problem seen        strong     consistently right
  weak       below 60%                             recurring  keeps being missed, or came back after being resolved
  improving  was weak, getting better              resolved   was weak, now consistently right
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone

import structlog

from app.services import curriculum, subject_catalog
from app.services.docstore import now_utc, store
from app.services.schedule_service import display_title

log = structlog.get_logger()

KINDS = ("understanding_test", "review", "practice", "exam", "homework", "reassessment", "training")
# how much one answer from each source counts
SOURCE_WEIGHT = {
    "masark_test": 0.8,       # "Test yourself", graded by AI
    "masark_review": 0.8,     # spaced review, graded by AI
    "masark_practice": 0.6,   # weak-spot practice (the student has just seen the correction)
    "student_upload": 0.7,    # a corrected paper read by AI
    "self_rating": 0.3,
    "teacher": 1.0,
    "sahahly": 1.0,           # marked by AI, reviewed by people
}
MARKED_BY_OTHERS = ("teacher", "sahahly")
VERIFIED = ("ai", "student", "teacher")   # teacher = a human marker confirmed it: full weight
MISTAKES = ("concept", "calculation", "incomplete", "unit", "reading", "blank", "other")
VERDICT_SCORE = {"correct": 1.0, "partial": 0.5, "wrong": 0.0}

WEAK_BELOW = 0.6
STRONG_FROM = 0.75
DECAY = 0.5               # each newer test makes the older ones count half as much
HELPED = ("training", "practice")
MAX_EVIDENCE = 60         # newest kept per topic (assessments keep everything)
OPEN = ("recurring", "weak", "improving")  # statuses that still need work


def _a(uid: str, aid: str = "") -> str:
    return f"users/{uid}/assessments" + (f"/{aid}" if aid else "")


def _t(uid: str, tid: str = "") -> str:
    return f"users/{uid}/topic_states" + (f"/{tid}" if tid else "")


# ----------------------------------------------------------------------------- the rules (pure)
def compute_state(evidence: list[dict]) -> dict:
    """Replay the evidence test by test, oldest first -> estimate, status and the history of status changes.
    The status moves once per assessment, not per question, so the order of questions never matters.
    evidence item: {s: score 0..1, w: weight, at: ISO time, aid: assessment id}"""
    groups: dict[str, list[dict]] = {}
    for e in evidence:
        groups.setdefault(e.get("aid") or "", []).append(e)
    ordered = sorted(groups.items(), key=lambda g: (max(e["at"] for e in g[1]), g[0]))
    status: str | None = None
    history: list[dict] = []
    num = den = est = 0.0
    lowest = 1.0
    ever_weak = ever_resolved = False
    seen = wrong = wrong_tests = 0
    for _, items in ordered:
        at = max(e["at"] for e in items)
        num = num * DECAY + sum(float(e["s"]) * float(e["w"]) for e in items)
        den = den * DECAY + sum(float(e["w"]) for e in items)
        est = num / den if den else 0.0
        mean = sum(float(e["s"]) for e in items) / len(items)
        seen += len(items)
        missed = sum(1 for e in items if float(e["s"]) < 0.5)
        wrong += missed
        wrong_tests += 1 if missed else 0
        # a training shows the lesson and corrections right before: it can improve a topic, never prove it
        proof = any(e.get("kind") not in HELPED for e in items)
        consistent = est >= STRONG_FROM and seen >= 2 and mean >= 0.7 and proof
        if est < WEAK_BELOW:
            if ever_resolved or (wrong >= 3 and wrong_tests >= 2 and mean < 0.7):
                new = "recurring"
            elif ever_weak and mean >= 0.7 and est >= lowest + 0.1:
                new = "improving"
            else:
                new = "weak"
            ever_weak = True
        elif not ever_weak:
            kept = status == "strong" and not proof and est >= STRONG_FROM
            new = "strong" if consistent or kept else "ok"
        elif consistent or status == "resolved":
            new = "resolved"
            ever_resolved = True
            wrong = wrong_tests = 0  # a new problem is counted afresh
        else:
            new = "improving"
        lowest = min(lowest, est)
        if new != status:
            history.append({"status": new, "at": at, "estimate": round(est, 3)})
            status = new
    return {
        "estimate": round(est, 3) if den else None,
        "status": status or "ok",
        "count": seen,
        "assessments": len(ordered),
        "confidence": "high" if seen >= 6 else "medium" if seen >= 3 else "low",
        "lowest": round(lowest, 3) if seen else None,
        "last_at": max((e["at"] for e in evidence), default=None),
        "history": history,
    }


# ----------------------------------------------------------------------------- writing
def _iso(v) -> str:
    if isinstance(v, datetime):
        return (v if v.tzinfo else v.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day, 12, tzinfo=timezone.utc).isoformat()
    return str(v) if v else now_utc().isoformat()


def item_key(question: str) -> str:
    return hashlib.sha1(question.strip().lower().encode()).hexdigest()[:12]


def external_id(system: str, ext_id: str) -> str:
    return "ext-" + hashlib.sha1(f"{system}|{ext_id}".encode()).hexdigest()[:24]


def _clean_item(it: dict, meta: dict) -> dict:
    mx = float(it.get("max_marks") or 0)
    if mx > 0 and it.get("marks") is not None:
        score = float(it["marks"]) / mx
    elif it.get("score") is not None:
        score = float(it["score"])
    else:
        score = VERDICT_SCORE.get(str(it.get("verdict")), 0.5)
    score = max(0.0, min(1.0, score))
    topics = [t for t in dict.fromkeys(it.get("topic_ids") or []) if t and "/" not in t][:curriculum.MAX_TOPICS_PER_LECTURE]
    auto = not topics
    question = str(it.get("question") or "").replace("`", "")[:1000]  # ` only marks formulas for the app
    return {
        "key": str(it.get("key") or item_key(question)),
        "number": it.get("number"),
        "question": question,
        "answer": str(it.get("answer") or "")[:2000],
        "feedback": str(it.get("feedback") or "").replace("`", "")[:1000],
        "score": round(score, 3),
        "marks": it.get("marks"), "max_marks": it.get("max_marks"),
        "verdict": it.get("verdict") or ("correct" if score >= 0.85 else "partial" if score >= 0.4 else "wrong"),
        # no topic given: follow the lecture's topics, now and whenever they change (see retag_lecture)
        "topic_ids": topics or list(meta.get("topic_ids") or []),
        "auto_topic": auto,
        "subtopic": (str(it.get("subtopic"))[:120] if it.get("subtopic") else None),
        "mistake": it.get("mistake") if it.get("mistake") in MISTAKES else None,  # why marks were lost
        "spoken": bool(it.get("spoken")),  # answered by voice (checked as text)
        "verified": it.get("verified") or meta.get("verified") or "ai",
        "at": _iso(it.get("at") or meta.get("at")),
    }


def lecture_topics(lecture: dict) -> list[str]:
    """The lecture's topics, or the lecture itself as a stand-in topic until it is given one."""
    return list(lecture.get("topic_ids") or []) or [f"lec.{lecture['id']}"]


def lecture_ref(lecture: dict) -> dict:
    return {"title": lecture.get("title"), "number": lecture.get("number") or 0, "type": lecture.get("type") or "online"}


def lecture_meta(enrollment: dict, lecture: dict, *, kind: str, source: str, title: str | None = None) -> dict:
    """The common header of every assessment Masark itself makes about a lecture."""
    return {
        "kind": kind, "source": source,
        "title": title or "",
        "subject_slug": enrollment.get("subject_slug"),
        "subject_name": enrollment.get("subject_name") or enrollment.get("subject_slug"),
        "enrollment_id": enrollment.get("id"), "lecture_id": lecture["id"],
        "lecture": lecture_ref(lecture),
        "topic_ids": lecture_topics(lecture),
    }


def _header(meta: dict) -> dict:
    if meta.get("kind") not in KINDS:
        raise ValueError(f"unknown assessment kind {meta.get('kind')!r}")
    if meta.get("source") not in SOURCE_WEIGHT:
        raise ValueError(f"unknown source {meta.get('source')!r}")
    if not meta.get("subject_slug"):
        raise ValueError("an assessment needs a subject")
    if (meta.get("verified") or "ai") not in VERIFIED:
        raise ValueError("unknown verification")
    return {
        "kind": meta["kind"], "source": meta["source"], "verified": meta.get("verified") or "ai",
        "title": str(meta.get("title") or "")[:200],
        "subject_slug": meta["subject_slug"], "subject_name": meta.get("subject_name") or meta["subject_slug"],
        "enrollment_id": meta.get("enrollment_id"), "lecture_id": meta.get("lecture_id"),
        "lecture": meta.get("lecture"),
        "external": meta.get("external"), "at": _iso(meta.get("at")),
    }


def _totals(items: list[dict]) -> dict:
    marked = [i for i in items if i.get("max_marks") and i.get("marks") is not None]
    if items and len(marked) == len(items):  # a real paper: the marks decide
        got, mx = sum(float(i["marks"]) for i in marked), sum(float(i["max_marks"]) for i in marked)
        return {"count": len(items), "marks": got, "max_marks": mx, "score": round(got / mx, 3) if mx else None}
    return {"count": len(items), "marks": None, "max_marks": None,
            "score": round(sum(i["score"] for i in items) / len(items), 3) if items else None}


def record(uid: str, meta: dict, items: list[dict], aid: str | None = None) -> str:
    """Save a whole assessment. With the same `aid` / `external` id it replaces the earlier version."""
    head = _header(meta)
    ext = head["external"]
    aid = aid or (external_id(ext["system"], ext["id"]) if ext else None) or \
        hashlib.sha1(f"{uid}{head['at']}{head['title']}{now_utc().isoformat()}".encode()).hexdigest()[:20]
    old = store.get(_a(uid, aid))
    # a paper dated "today" is saved as noon: it must not count as newer than what was done after adding it
    head["at"] = min(head["at"], _iso((old or {}).get("created_at") or now_utc()))
    clean = list({i["key"]: i for i in (_clean_item(it, {**meta, "at": head["at"]}) for it in items)}.values())
    doc = {**head, "items": clean, **_totals(clean), "created_at": (old or {}).get("created_at") or now_utc(),
           "updated_at": now_utc()}
    store.set(_a(uid, aid), doc)
    _apply(uid, aid, doc, remove=(old or {}).get("items", []), add=clean)
    if doc["verified"] == "teacher" and doc["source"] in MARKED_BY_OTHERS and doc["kind"] in ("exam", "homework"):
        safely(_improved, uid, aid, doc)
    return aid


def _improved(uid: str, aid: str, doc: dict) -> None:
    """Is this paper above the student's own papers of the subject before it?"""
    from app.services import points
    earlier = [a["score"] for a in store.list(_a(uid), where=("subject_slug", doc["subject_slug"]))
               if a["id"] != aid and a["source"] in MARKED_BY_OTHERS and a.get("verified") == "teacher" and a["kind"] in ("exam", "homework")
               and a.get("score") is not None and a["at"] <= doc["at"]]
    points.paper_marked(uid, aid, doc["subject_slug"], doc["score"], earlier[-5:])


def add_item(uid: str, aid: str, meta: dict, item: dict) -> None:
    """Add one graded answer to a running assessment (a test or review answered question by question).
    The same question again replaces its earlier answer."""
    old = store.get(_a(uid, aid))
    at = now_utc().isoformat()
    head = _header({**meta, "at": (old or {}).get("at") or meta.get("at") or at})
    clean = _clean_item({"at": at, **item}, meta)
    before = (old or {}).get("items", [])
    items = [i for i in before if i["key"] != clean["key"]] + [clean]
    doc = {**head, "items": items, **_totals(items), "created_at": (old or {}).get("created_at") or now_utc(),
           "updated_at": now_utc()}
    store.set(_a(uid, aid), doc)
    _apply(uid, aid, doc, remove=[i for i in before if i["key"] == clean["key"]], add=[clean])


def remove(uid: str, aid: str) -> None:
    """Take a whole assessment back (the student deleted a paper they uploaded)."""
    old = store.get(_a(uid, aid))
    if old:
        store.delete(_a(uid, aid))
        _apply(uid, aid, old, remove=old.get("items", []), add=[])


def missed_items(uid: str, topic_id: str, limit: int = 5) -> list[dict]:
    """The student's latest wrong / half-right answers on one topic, newest first."""
    out = []
    for a in store.list(_a(uid), order_by="at", descending=True, limit=40):
        out += [i for i in reversed(a.get("items", [])) if topic_id in (i.get("topic_ids") or []) and i["score"] < 0.85
                and a.get("source") != "self_rating"]
        if len(out) >= limit:
            break
    return out[:limit]


def missed_by_topic(uid: str, days: int = 45) -> dict[str, tuple[int, datetime]]:
    """Topic -> (how many questions were missed lately, when the last of them came in). A topic can be fine on the whole
    and still hold mistakes nobody has looked at."""
    since, out = now_utc() - timedelta(days=days), {}
    for a in store.list(_a(uid), order_by="at", descending=True, limit=40):
        if a.get("source") == "self_rating" or a.get("kind") in HELPED or a["created_at"] < since:
            continue
        for i in a.get("items", []):
            if i["score"] < 0.85:
                for t in i.get("topic_ids") or []:
                    n, last = out.get(t, (0, a["created_at"]))
                    out[t] = (n + 1, max(last, a["created_at"]))
    return out


def _apply(uid: str, aid: str, doc: dict, remove: list[dict], add: list[dict]) -> None:
    """Bring the topic states in line with items that left / joined assessment `aid`."""
    changes: dict[str, dict] = {}
    for it in remove:
        for tid in it.get("topic_ids") or []:
            changes.setdefault(tid, {"drop": set(), "add": []})["drop"].add(f"{aid}:{it['key']}")
    for it in add:
        weight = 1.0 if it.get("verified") == "teacher" else SOURCE_WEIGHT[doc["source"]]
        for tid in it.get("topic_ids") or []:
            ch = changes.setdefault(tid, {"drop": set(), "add": []})
            ch["add"].append({"k": f"{aid}:{it['key']}", "aid": aid, "s": it["score"], "w": weight, "at": it["at"],
                              "src": doc["source"], "kind": doc["kind"], "v": it.get("verified")})
    for tid, ch in changes.items():
        state = store.get(_t(uid, tid)) or {}
        skip = ch["drop"] | {e["k"] for e in ch["add"]}
        ev = [e for e in state.get("evidence", []) if e["k"] not in skip] + ch["add"]
        ev = sorted(ev, key=lambda e: e["at"])[-MAX_EVIDENCE:]
        if not ev:
            store.delete(_t(uid, tid))
            continue
        is_lecture, now = tid.startswith("lec."), compute_state(ev)
        if not is_lecture:
            from app.services import points
            safely(points.topic_changed, uid, tid, doc["subject_slug"], state.get("history") or [], now["history"])
        store.set(_t(uid, tid), {
            "subject_slug": doc["subject_slug"], "subject_name": doc.get("subject_name"),
            "enrollment_id": doc.get("enrollment_id") or state.get("enrollment_id"),
            "lecture_id": doc.get("lecture_id") if is_lecture else None,
            "lecture": doc.get("lecture") if is_lecture else None,
            "evidence": ev, **now, "updated_at": now_utc(),
        })


def safely(fn, *args, **kw) -> None:
    """The record must never break the student's test: a failure is logged and the test goes on."""
    try:
        fn(*args, **kw)
    except Exception:  # noqa: BLE001
        log.error("academic.record_failed", fn=getattr(fn, "__name__", "?"), exc_info=True)


def retag_lecture(uid: str, lecture: dict) -> int:
    """The lecture got (other) topics: move the answers that follow it. Returns how many moved."""
    topics, ref, moved = lecture_topics(lecture), lecture_ref(lecture), 0
    for a in store.list(_a(uid), where=("lecture_id", lecture["id"])):
        before = a.get("items", [])
        after = [{**i, "topic_ids": topics} if i.get("auto_topic") else i for i in before]
        if after == before and a.get("lecture") == ref:
            continue
        moved += sum(1 for x, y in zip(before, after) if x != y)
        a["lecture"] = ref
        store.set(_a(uid, a["id"]), {"items": after, "lecture": ref}, merge=True)
        _apply(uid, a["id"], a, remove=before, add=after)
    return moved


def forget_lectures(uid: str, *, lecture_id: str | None = None, enrollment_id: str | None = None) -> None:
    """A lecture / subject was deleted: its stand-in topics go (nothing is left to study there). Results
    on real topics and the assessments themselves stay: they are the student's history."""
    if lecture_id:
        store.delete(_t(uid, f"lec.{lecture_id}"))
    if enrollment_id:
        for s in store.list(_t(uid), where=("enrollment_id", enrollment_id)):
            if s["id"].startswith("lec."):
                store.delete(_t(uid, s["id"]))


# ----------------------------------------------------------------------------- reading
def ensure_backfilled(uid: str) -> None:
    """Once per student: bring in the tests they took before the academic record existed."""
    flag = f"users/{uid}/academic_meta/backfill"
    if store.get(flag):
        return
    from app.services import firestore_service as db
    subjects = {s["id"]: s for s in db.list_enrollments(uid)}
    lectures = {l["id"]: l for l in db.list_all_lectures_for_user(uid, list(subjects.values()))}
    for q in db.list_lecture_quizzes(uid):
        subj, lec = subjects.get(q.get("enrollment_id")), lectures.get(q.get("lecture_id"))
        results = (q.get("quiz") or {}).get("results") or []
        if not subj or not lec or not results:
            continue
        aid = test_id(lec["id"], (q["quiz"] or {}).get("started_at"))
        if store.get(_a(uid, aid)):
            continue
        meta = lecture_meta(subj, lec, kind="understanding_test", source="masark_test")
        safely(record, uid, {**meta, "at": q.get("updated_at")},
               [{k: r.get(k) for k in ("question", "answer", "verdict", "feedback")} for r in results], aid)
    store.set(flag, {"v": 1, "at": now_utc()})


def test_id(lecture_id: str, started_at: str | None) -> str:
    return f"test-{lecture_id}-{started_at or 'first'}"


def _lecture_title(doc: dict, lang: str) -> str:
    return display_title(doc["lecture"], lang) if doc.get("lecture") else ""


def _subject_label(slug: str, name: str | None, lang: str) -> str:
    c = subject_catalog.get(slug)
    return c["ar" if lang == "ar" else "en"] if c else (name or slug)


def topics(uid: str, lang: str, only: set[str] | None = None) -> list[dict]:
    """Every topic with evidence (`only`: of these subjects): the ones that need work first."""
    custom = {c["id"]: c.get("name", "") for c in curriculum.custom_for(uid)}
    out = []
    for s in store.list(_t(uid)):
        if only is not None and s.get("subject_slug") not in only:
            continue
        unit = curriculum.get(s["id"])
        out.append({
            "topic_id": s["id"], "name": curriculum.label(s["id"], lang, custom, _lecture_title(s, lang)),
            "unit": unit["unit_ar" if lang == "ar" else "unit_en"] if unit else None,
            "is_lecture": s["id"].startswith("lec."), "lecture_id": s.get("lecture_id"),
            "enrollment_id": s.get("enrollment_id"),
            "subject_slug": s.get("subject_slug"),
            "subject_name": _subject_label(s.get("subject_slug") or "", s.get("subject_name"), lang),
            "color": subject_catalog.color_for(s.get("subject_slug") or ""),
            **{k: s.get(k) for k in ("status", "estimate", "count", "assessments", "confidence", "last_at", "history")},
            "sources": sorted({e.get("src") for e in s.get("evidence", []) if e.get("src")}),
            "teacher_verified": any(e.get("v") == "teacher" for e in s.get("evidence", [])),
        })
    order = {"recurring": 0, "weak": 1, "improving": 2, "ok": 3, "resolved": 4, "strong": 5}
    out.sort(key=lambda t: (order.get(t["status"], 9), t["estimate"] if t["estimate"] is not None else 1))
    return out


def _assessment_out(a: dict, lang: str, *, answers: bool) -> dict:
    items = [{k: i.get(k) for k in ("number", "question", "feedback", "verdict", "score", "marks", "max_marks",
                                    "topic_ids", "subtopic", "verified", "mistake", "spoken")} | ({"answer": i.get("answer")} if answers else {})
             for i in a.get("items", [])]
    return {
        "id": a["id"], **{k: a.get(k) for k in ("kind", "source", "verified", "subject_slug", "lecture_id",
                                                "at", "score", "marks", "max_marks", "count")},
        "title": a.get("title") or _lecture_title(a, lang),
        "subject_name": _subject_label(a.get("subject_slug") or "", a.get("subject_name"), lang), "items": items,
    }


def assessments(uid: str, lang: str, *, limit: int = 30, answers: bool = True, only: set[str] | None = None) -> list[dict]:
    rows = store.list(_a(uid), order_by="at", descending=True, limit=limit if only is None else 200)
    rows = [a for a in rows if only is None or a.get("subject_slug") in only][:limit]
    return [_assessment_out(a, lang, answers=answers) for a in rows]


def profile(uid: str, lang: str, *, answers: bool = True, only: set[str] | None = None) -> dict:
    """The continuous academic profile: where the student stands per subject, what needs work,
    what got fixed, and the latest results."""
    ensure_backfilled(uid)
    ts = topics(uid, lang, only)
    subjects: dict[str, dict] = {}
    for t in ts:
        s = subjects.setdefault(t["subject_slug"], {
            "subject_slug": t["subject_slug"], "subject_name": t["subject_name"], "color": t["color"],
            "topics": 0, "needs_work": 0, "resolved": 0, "_sum": 0.0})
        s["topics"] += 1
        s["needs_work"] += t["status"] in OPEN
        s["resolved"] += t["status"] == "resolved"
        s["_sum"] += t["estimate"] or 0
    for s in subjects.values():
        s["level"] = round(s.pop("_sum") / s["topics"], 3)
    return {
        "subjects": sorted(subjects.values(), key=lambda s: (-s["needs_work"], s["level"])),
        "needs_work": [t for t in ts if t["status"] in OPEN],
        "resolved": [t for t in ts if t["status"] == "resolved"],
        "topics": ts,
        "recent": assessments(uid, lang, limit=10, answers=answers, only=only),
    }


def timeline(uid: str, lang: str, limit: int = 40, *, lectures: bool = False, only: set[str] | None = None) -> list[dict]:
    """Results, status changes and (`lectures`) finished lectures, newest first. Derived from the saved
    data, so it always matches the record."""
    ensure_backfilled(uid)
    out = [{"type": "result", "at": a["at"], "title": a["title"], "kind": a["kind"], "source": a["source"],
            "subject_name": a["subject_name"], "score": a["score"], "id": a["id"]}
           for a in assessments(uid, lang, limit=limit, answers=False, only=only)]
    for t in topics(uid, lang, only):
        for h in t["history"] or []:
            if h["status"] in ("weak", "recurring", "improving", "resolved"):
                out.append({"type": "topic", "at": h["at"], "title": t["name"], "status": h["status"],
                            "subject_name": t["subject_name"], "estimate": h["estimate"], "id": t["topic_id"]})
    if lectures:
        from app.services import firestore_service as db
        subjects = {s["id"]: s for s in db.list_enrollments(uid) if only is None or s.get("subject_slug") in only}
        for lec in db.list_all_lectures_for_user(uid, list(subjects.values())):
            subj = subjects.get(lec.get("enrollment_id"))
            if subj and lec.get("completed_at"):
                out.append({"type": "lecture", "at": _iso(lec["completed_at"]), "title": display_title(lec, lang),
                            "subject_name": _subject_label(subj.get("subject_slug") or "", subj.get("subject_name"), lang),
                            "id": lec["id"]})
    out.sort(key=lambda e: e["at"], reverse=True)
    return out[:limit]
