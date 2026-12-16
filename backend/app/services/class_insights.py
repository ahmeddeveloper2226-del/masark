"""
What a teacher sees about a class, only from the academic record of the class's subject.

`summarise` is pure code over what `gather` read, so every number can be explained and tested:
  level       the mean of a student's topic estimates (0..1)
  change      this student's average result in the last 4 weeks minus the 4 weeks before
  needs help  with the reasons, never a score of its own
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from app.services import academic, ai_tasks, class_work, classroom, curriculum
from app.services.docstore import now_utc, store
from app.services.progress_service import _week_bounds

WEEKS = 8
KEEP = 300  # seconds: reading a whole class costs hundreds of reads
_cache: dict[tuple, tuple[float, dict]] = {}


def _day(iso: str) -> date:
    return datetime.fromisoformat(iso).date()


def gather(cls: dict, m: dict) -> dict:
    """Everything of one student in this subject."""
    uid, slug = m["student"], cls["subject_slug"]
    academic.safely(academic.ensure_backfilled, uid)
    return {"student": uid, "name": m["name"], "group": m.get("group"), "joined_at": m["joined_at"],
            "topics": store.list(f"users/{uid}/topic_states", where=("subject_slug", slug)),
            "results": [a for a in store.list(f"users/{uid}/assessments", where=("subject_slug", slug)) if a.get("source") != "self_rating"]}


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def student_numbers(row: dict, today: date) -> dict:
    topics = [t for t in row["topics"] if t.get("estimate") is not None]
    results = [(min(_day(a["at"]), today), a["score"]) for a in row["results"] if a.get("score") is not None]
    last = [s for d, s in results if d > today - timedelta(days=28)]
    before = [s for d, s in results if today - timedelta(days=56) < d <= today - timedelta(days=28)]
    return {
        "level": _mean([t["estimate"] for t in topics]), "topics": len(topics),
        "weak": sum(t["status"] in ("weak", "recurring") for t in topics),
        "recurring": sum(t["status"] == "recurring" for t in topics),
        "resolved": sum(t["status"] == "resolved" for t in topics),
        "recent": _mean(last), "change": round(_mean(last) - _mean(before), 3) if last and before else None,
        "last_at": max((d for d, _ in results), default=None),
    }


def summarise(cls: dict, rows: list[dict], work: dict[str, dict], today: date, lang: str) -> dict:
    """`work`: student -> {given, missing} of what this teacher sent."""
    students, by_topic = [], defaultdict(list)
    mistakes, who, names = Counter(), defaultdict(set), {}
    weeks: dict[date, list[float]] = defaultdict(list)
    for row in rows:
        n, w = student_numbers(row, today), work.get(row["student"]) or {"given": 0, "missing": 0}
        reasons = []
        if n["recurring"]:
            reasons.append("recurring")
        if n["level"] is not None and n["level"] < 0.5:
            reasons.append("low")
        if n["change"] is not None and n["change"] <= -0.15:
            reasons.append("falling")
        if w["missing"] >= 2:
            reasons.append("missing")
        if n["last_at"] and (today - n["last_at"]).days > 21:
            reasons.append("quiet")
        students.append({"student": row["student"], "name": row["name"], "group": row["group"], **n, **w, "needs_help": reasons})
        for t in row["topics"]:
            if t["id"].startswith("lec.") or t.get("estimate") is None:
                continue  # a student's own lecture without a topic says nothing about the class
            by_topic[t["id"]].append(t)
        for a in row["results"]:
            if a.get("score") is not None:
                weeks[_week_bounds(min(_day(a["at"]), today))[0]].append(a["score"])
            for i in a.get("items") or []:
                if i.get("mistake") and _day(i["at"]) > today - timedelta(days=90):
                    for tid in i.get("topic_ids") or []:
                        if not tid.startswith("lec."):
                            mistakes[(tid, i["mistake"])] += 1
                            who[(tid, i["mistake"])].add(row["student"])
    for c in curriculum.custom_for(cls["teacher"], cls["subject_slug"]):
        names[c["id"]] = c["name"]
    label = lambda tid: curriculum.label(tid, lang, names)  # noqa: E731
    topics = [{"topic_id": tid, "name": label(tid), "students": len(ts), "average": _mean([t["estimate"] for t in ts]),
               "weak": sum(t["status"] in ("weak", "recurring") for t in ts), "resolved": sum(t["status"] == "resolved" for t in ts)}
              for tid, ts in by_topic.items()]
    topics.sort(key=lambda t: (-t["weak"], t["average"]))
    start = _week_bounds(today)[0]
    levels = [s["level"] for s in students if s["level"] is not None]
    return {
        "summary": {"students": len(students), "with_results": len(levels), "level": _mean(levels),
                    "recent": _mean([s["recent"] for s in students if s["recent"] is not None]),
                    "change": _mean([s["change"] for s in students if s["change"] is not None]),
                    "needs_help": sum(bool(s["needs_help"]) for s in students)},
        "students": sorted(students, key=lambda s: (-len(s["needs_help"]), s["level"] if s["level"] is not None else 2)),
        "topics": topics,
        "mistakes": [{"topic_id": tid, "name": label(tid), "mistake": mk, "count": n, "students": len(who[(tid, mk)])}
                     for (tid, mk), n in mistakes.most_common(40) if mk != "blank" and n >= 2][:8],
        "weeks": [{"week": (w := start - timedelta(weeks=k)).isoformat(), "average": _mean(weeks.get(w, [])), "results": len(weeks.get(w, []))}
                  for k in range(WEEKS - 1, -1, -1)],
    }


def _work_of(cls: dict, members: list[dict]) -> dict[str, dict]:
    out = {m["student"]: {"given": 0, "missing": 0} for m in members}
    for w in class_work.of_class(cls["id"]):
        if w["status"] != "sent" or (w.get("starts_at") and w["starts_at"] > now_utc()):
            continue
        done = {s["student"] for s in class_work.submissions(w) if s["status"] != "open"}
        for m in members:
            if classroom.targeted(w["target"], m) and (not w.get("due_at") or w["due_at"] >= m["joined_at"]):
                out[m["student"]]["given"] += 1
                out[m["student"]]["missing"] += bool(w.get("due_at") and w["due_at"] < now_utc() and m["student"] not in done)
    return out


def _sessions(cls: dict, lang: str) -> dict:
    """Did the AI sessions help? Only students with a level before and after are compared."""
    tasks = {t["id"]: t for t in ai_tasks.of_class(cls["id"])}
    runs = [r for tid in tasks for r in store.list("ai_runs", where=("task", tid)) if r["status"] == "done"]
    both = [r for r in runs if (r.get("before") or {}).get("estimate") is not None and (r.get("after") or {}).get("estimate") is not None]
    return {"tasks": len(tasks), "finished": len(runs), "compared": len(both),
            "improved": sum(r["after"]["estimate"] > r["before"]["estimate"] + 0.02 for r in both),
            "before": _mean([r["before"]["estimate"] for r in both]), "after": _mean([r["after"]["estimate"] for r in both])}


def overview(cls: dict, today: date, lang: str, *, fresh: bool = False) -> dict:
    key = (cls["id"], lang)
    hit = _cache.get(key)
    if hit and not fresh and time.monotonic() - hit[0] < KEEP:
        return hit[1]
    members = classroom.members(cls["id"])
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(lambda m: gather(cls, m), members))
    out = {**summarise(cls, rows, _work_of(cls, members), today, lang), "sessions": _sessions(cls, lang), "at": now_utc()}
    if len(_cache) > 200:
        _cache.clear()
    _cache[key] = (time.monotonic(), out)
    return out


def forget(cid: str) -> None:
    for k in [k for k in _cache if k[0] == cid]:
        _cache.pop(k, None)


def student_report(cls: dict, m: dict, today: date, lang: str) -> dict:
    """One student in this subject: where they stand, what got fixed, what is open, and whether the sessions helped."""
    row = gather(cls, m)
    custom = {c["id"]: c["name"] for c in curriculum.custom_for(m["student"], cls["subject_slug"])}
    topic = lambda t: {"name": curriculum.label(t["id"], lang, custom, academic._lecture_title(t, lang)), "status": t["status"],  # noqa: E731
                       "estimate": t.get("estimate"), "first": (t.get("history") or [{}])[0].get("estimate"), "count": t.get("count")}
    tasks = {t["id"]: t for t in ai_tasks.of_class(cls["id"])}
    runs = [r for r in store.list("ai_runs", where=("student", m["student"])) if r["task"] in tasks and r["status"] == "done"]
    results = sorted(row["results"], key=lambda a: a["at"], reverse=True)
    lost = Counter(i["mistake"] for a in results for i in a.get("items") or [] if i.get("mistake"))
    order = {s: k for k, s in enumerate(("recurring", "weak", "improving", "ok", "resolved", "strong"))}
    return {
        **{k: v for k, v in student_numbers(row, today).items() if k != "last_at"},
        **(_work_of(cls, [m]).get(m["student"]) or {}),
        "topics": sorted((topic(t) for t in row["topics"]), key=lambda t: (order.get(t["status"], 9), t["estimate"] or 0))[:40],
        "results": [{"title": a.get("title") or academic._lecture_title(a, lang), "kind": a["kind"], "source": a["source"], "at": a["at"],
                     "score": a.get("score"), "marks": a.get("marks"), "max_marks": a.get("max_marks")} for a in results[:12]],
        "mistakes": [{"mistake": k, "count": n} for k, n in lost.most_common(4)],
        "sessions": [{"topic": ai_tasks.topic_name(tasks[r["task"]], lang), "type": tasks[r["task"]]["type"], "score": r.get("score"),
                      "before": (r.get("before") or {}).get("estimate"), "after": (r.get("after") or {}).get("estimate"), "at": academic._iso(r.get("finished_at"))}
                     for r in sorted(runs, key=lambda r: r["finished_at"], reverse=True)[:12]],
    }
