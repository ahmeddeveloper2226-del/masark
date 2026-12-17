"""
What a school sees about itself: classes, subjects, teachers, topics and the students who need help, for a week, a month
or a term, and how that changed over time. Only from the classes that belong to the school, and of each class only its
subject, like its teacher. Pure code over the academic record: every number can be explained.

A teacher's numbers are their students' numbers. Many things decide those, so they are shown as a place to offer help,
never as a mark of the teacher (the dashboard says so).
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from app.services import academic, class_insights, class_work, classroom, curriculum, schools
from app.services.docstore import now_utc
from app.services.progress_service import _week_bounds

KINDS = ("week", "month", "term")
MOVED = 0.1          # of the average, up or down
MIN_RESULTS = 2      # before somebody's average says anything
KEEP = 300
_cache: dict[tuple, tuple[float, object]] = {}


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def _day(v) -> date:
    return (v if isinstance(v, datetime) else datetime.fromisoformat(str(v))).date()


def period(kind: str, on: date) -> tuple[date, date]:
    if kind == "week":
        return _week_bounds(on)
    end = (on.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    start = on.replace(day=1)
    if kind == "term":  # the month and the two before it
        start = (start - timedelta(days=1)).replace(day=1)
        start = (start - timedelta(days=1)).replace(day=1)
    return start, end


def back(kind: str, start: date) -> tuple[date, date]:
    return period(kind, start - timedelta(days=1))


def collect(sid: str, only: set[str] | None) -> list[tuple[dict, list[dict]]]:
    """(class, what each of its students did in its subject), for a few minutes."""
    key = ("rows", sid, tuple(sorted(only)) if only is not None else None)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < KEEP:
        return hit[1]  # type: ignore[return-value]
    pairs = [(c, m) for c in schools.classes(sid, only) for m in classroom.members(c["id"])]
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(lambda p: class_insights.gather(*p), pairs))
    out = [(c, [r for (cc, _), r in zip(pairs, rows) if cc["id"] == c["id"]]) for c in schools.classes(sid, only)]
    if len(_cache) > 100:
        _cache.clear()
    _cache[key] = (time.monotonic(), out)
    return out


def forget(sid: str) -> None:
    for k in [k for k in _cache if k[1] == sid]:
        _cache.pop(k, None)


def real(row: dict) -> list[dict]:
    """Marked results; a training in the app is not a result."""
    return [a for a in row["results"] if a.get("score") is not None and a["kind"] not in academic.HELPED]


def _handed(cls: dict, members: list[dict], inside) -> tuple[int, int]:
    given = handed = 0
    for w in class_work.of_class(cls["id"]):
        if w["status"] == "sent" and w.get("due_at") and w["due_at"] < now_utc() and inside(_day(w["due_at"])):
            done = {s["student"] for s in class_work.submissions(w) if s["status"] != "open"}
            for m in members:
                if classroom.targeted(w.get("target"), m) and w["due_at"] >= m["joined_at"]:
                    given += 1
                    handed += m["student"] in done
    return given, handed


def overview(m: dict, kind: str, on: date, today: date, lang: str) -> dict:
    """m: the person's membership (schools.me). Teachers are compared only for administrators and heads."""
    only = schools.subjects_of(m)
    if only == set():
        raise schools.MasarkError("Your role in the school does not allow this.", status_code=403)
    sid = m["school"]
    start, end = period(kind, min(on, today))
    was = back(kind, start)
    inside, earlier = (lambda d: start <= d <= end), (lambda d: was[0] <= d <= was[1])
    data = collect(sid, only)
    names = {p["uid"]: p["name"] for p in schools.staff(sid)}
    sub = lambda s: academic._subject_label(s, None, lang)  # noqa: E731
    cls_rows, students, help_rows = [], set(), []
    by_subject: dict[str, dict] = defaultdict(lambda: {"now": [], "old": [], "classes": 0, "students": set()})
    by_teacher: dict[str, dict] = defaultdict(lambda: {"now": [], "old": [], "classes": 0, "students": set(), "subjects": set()})
    topics: dict[str, dict] = defaultdict(lambda: {"scores": defaultdict(list), "classes": set(), "mistakes": Counter(), "subject": ""})
    mistakes: dict[str, Counter] = defaultdict(Counter)
    all_now, all_old = [], []
    for cls, rows in data:
        members = classroom.members(cls["id"])
        now_c, old_c, weak_students = [], [], 0
        for row in rows:
            res = real(row)
            now = [a["score"] for a in res if inside(_day(a["at"]))]
            old = [a["score"] for a in res if earlier(_day(a["at"]))]
            now_c += now
            old_c += old
            students.add(row["student"])
            open_topics = sum(t["status"] in ("weak", "recurring") for t in row["topics"] if not t["id"].startswith("lec."))
            reasons = []
            if len(now) >= MIN_RESULTS and _mean(now) < academic.WEAK_BELOW:
                reasons.append("low")
            if len(now) >= MIN_RESULTS and len(old) >= MIN_RESULTS and _mean(now) - _mean(old) <= -MOVED:
                reasons.append("falling")
            if not now and old:
                reasons.append("quiet")
            if open_topics >= 3:
                reasons.append("weak_topics")
            if reasons:
                weak_students += "low" in reasons or "weak_topics" in reasons
                help_rows.append({"student": row["student"], "name": row["name"], "class_id": cls["id"], "class": cls["name"], "subject": sub(cls["subject_slug"]),
                                  "average": _mean(now), "before": _mean(old), "weak_topics": open_topics, "reasons": reasons})
            for a in res:
                if not inside(_day(a["at"])):
                    continue
                for i in a.get("items") or []:
                    for t in i.get("topic_ids") or []:
                        if t.startswith("lec."):
                            continue
                        tp = topics[t]
                        tp["scores"][row["student"]].append(i["score"])
                        tp["classes"].add(cls["id"])
                        tp["subject"] = cls["subject_slug"]
                        if i.get("mistake") and i["mistake"] not in ("blank", "other"):
                            tp["mistakes"][i["mistake"]] += 1
                    if i.get("mistake") and i["mistake"] not in ("blank", "other"):
                        mistakes[cls["subject_slug"]][i["mistake"]] += 1
        given, handed = _handed(cls, members, inside)
        all_now += now_c
        all_old += old_c
        s, t = by_subject[cls["subject_slug"]], by_teacher[cls["teacher"]]
        for agg in (s, t):
            agg["now"] += now_c
            agg["old"] += old_c
            agg["classes"] += 1
            agg["students"] |= {r["student"] for r in rows}
        t["subjects"].add(cls["subject_slug"])
        avg, before = _mean(now_c), _mean(old_c)
        cls_rows.append({"id": cls["id"], "name": cls["name"], "teacher": names.get(cls["teacher"]) or classroom.teacher_name(cls["teacher"]),
                         "subject": sub(cls["subject_slug"]), "subject_slug": cls["subject_slug"], "grade": cls.get("grade"), "students": len(rows),
                         "active": sum(any(inside(_day(a["at"])) for a in real(r)) for r in rows), "results": len(now_c),
                         "average": avg, "before": before, "change": round(avg - before, 3) if avg is not None and before is not None else None,
                         "given": given, "handed": handed, "weak_students": weak_students})
    label = lambda t: curriculum.label(t, lang)  # noqa: E731
    topic_rows = []
    for t, v in topics.items():
        means = [_mean(xs) for xs in v["scores"].values()]
        avg = _mean([x for xs in v["scores"].values() for x in xs])
        if avg is None or len(means) < 2:
            continue
        topic_rows.append({"topic_id": t, "name": label(t), "subject": sub(v["subject"]), "subject_slug": v["subject"], "average": avg,
                           "students": len(means), "weak": sum(x < academic.WEAK_BELOW for x in means), "classes": len(v["classes"]),
                           "mistake": v["mistakes"].most_common(1)[0][0] if v["mistakes"] else None})
    seen, unique = set(), []  # a student in two classes of one subject is one student
    for h in help_rows:
        if (h["student"], h["subject"]) not in seen:
            seen.add((h["student"], h["subject"]))
            unique.append(h)
    help_rows = unique
    weak_topics = sorted([r for r in topic_rows if r["average"] < academic.STRONG_FROM], key=lambda r: (r["average"], -r["weak"]))[:15]
    for c in cls_rows:  # needs attention: low, falling, or many students who struggle
        c["attention"] = bool((c["average"] is not None and c["average"] < academic.WEAK_BELOW) or (c["change"] or 0) <= -MOVED
                              or (c["students"] and c["weak_students"] / c["students"] >= 0.3))
    pack = lambda k, v, **extra: {**extra, "classes": v["classes"], "students": len(v["students"]), "results": len(v["now"]),  # noqa: E731
                                  "average": _mean(v["now"]), "before": _mean(v["old"]),
                                  "change": round(_mean(v["now"]) - _mean(v["old"]), 3) if v["now"] and v["old"] else None}
    out = {
        "school": m["school_doc"]["name"], "role": m["role"], "period": kind, "start": start.isoformat(), "end": end.isoformat(), "running": end >= today,
        "totals": {"classes": len(cls_rows), "students": len(students), "teachers": len(by_teacher), "results": len(all_now),
                   "average": _mean(all_now), "before": _mean(all_old),
                   "given": sum(c["given"] for c in cls_rows), "handed": sum(c["handed"] for c in cls_rows),
                   "need_help": len({h["student"] for h in help_rows})},
        "classes": sorted(cls_rows, key=lambda c: (c["subject"], c["name"])),
        "subjects": sorted([pack(k, v, subject_slug=k, name=sub(k), mistakes=[{"mistake": a, "count": n} for a, n in mistakes[k].most_common(3)],
                                 hard=[r["name"] for r in weak_topics if r["subject_slug"] == k][:3]) for k, v in by_subject.items()],
                           key=lambda s: s["name"]),
        "teachers": sorted([pack(k, v, uid=k, name=names.get(k) or classroom.teacher_name(k), subjects=[sub(s) for s in sorted(v["subjects"])])
                            for k, v in by_teacher.items()], key=lambda t: t["name"]),
        "topics": weak_topics,
        "need_help": sorted(help_rows, key=lambda h: (-len(h["reasons"]), h["average"] if h["average"] is not None else 1))[:40],
        "trend": trend(data, kind, start),
    }
    return out


def trend(data: list[tuple[dict, list[dict]]], kind: str, start: date, n: int = 6) -> list[dict]:
    """The average of every period, oldest first."""
    spans, s = [], start
    for _ in range(n):
        span = period(kind, s)
        spans.append(span)
        s = span[0] - timedelta(days=1)
    scores = [(_day(a["at"]), a["score"]) for _, rows in data for r in rows for a in real(r)]
    out = []
    for a, b in reversed(spans):
        xs = [v for d, v in scores if a <= d <= b]
        out.append({"start": a.isoformat(), "end": b.isoformat(), "average": _mean(xs), "results": len(xs)})
    return out


def students(m: dict, lang: str) -> list[dict]:
    """Everybody in the school's classes the person may see, with their classes."""
    only = schools.subjects_of(m)
    if only == set():
        raise schools.MasarkError("Your role in the school does not allow this.", status_code=403)
    people: dict[str, dict] = {}
    for c in schools.classes(m["school"], only):
        for mem in classroom.members(c["id"]):
            p = people.setdefault(mem["student"], {"student": mem["student"], "name": mem["name"], "classes": []})
            p["classes"].append({"id": c["id"], "name": c["name"], "subject_slug": c["subject_slug"]})
    return sorted(people.values(), key=lambda p: p["name"])
