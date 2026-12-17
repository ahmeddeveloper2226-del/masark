"""
One week or month of a whole class, for its teacher: the same periods, words and rules as the report of one student
(services/family.py), so the numbers of both always agree. Only the subject of the class. No AI.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from app.services import academic, ai_tasks, class_insights, class_work, classroom, curriculum, family
from app.services.docstore import now_utc, store
from app.services.reminders import _tz

MOVED = 0.1   # of the average, up or down, before somebody is named


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 3) if xs else None


def report(cls: dict, kind: str, on: date, today: date, tz: str | None, lang: str) -> dict:
    zone = _tz(tz)
    day = lambda v: (v if isinstance(v, datetime) else datetime.fromisoformat(str(v))).astimezone(zone).date()  # noqa: E731
    start, end = family.period(kind, min(on, today))
    before = family.period(kind, start - timedelta(days=1))
    inside, earlier = (lambda d: start <= d <= end), (lambda d: before[0] <= d <= before[1])
    members = classroom.members(cls["id"])
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(lambda m: class_insights.gather(cls, m), members))
    names = {c["id"]: c["name"] for c in curriculum.custom_for(cls["teacher"], cls["subject_slug"])}
    now_all, old_all, people = [], [], []
    topics: dict[str, list[tuple[str, float]]] = defaultdict(list)
    questions: dict[str, dict] = {}
    lost, new_weak, fixed = Counter(), Counter(), Counter()
    for row in rows:
        real = [a for a in row["results"] if a.get("score") is not None and a["kind"] not in academic.HELPED]
        now, old = [a for a in real if inside(day(a["at"]))], [a for a in real if earlier(day(a["at"]))]
        mine, was = _mean([a["score"] for a in now]), _mean([a["score"] for a in old])
        now_all += [a["score"] for a in now]
        old_all += [a["score"] for a in old]
        people.append({"student": row["student"], "name": row["name"], "now": mine, "old": was, "results": len(now)})
        for a in now:
            for i in a.get("items") or []:
                for t in i.get("topic_ids") or []:
                    if not t.startswith("lec."):
                        topics[t].append((row["student"], i["score"]))
                if i.get("mistake") and i["mistake"] != "blank":
                    lost[i["mistake"]] += 1
                if a["source"] == "teacher":  # the same question, asked to many
                    q = questions.setdefault(i["key"] + i["question"][:60], {"question": i["question"], "scores": []})
                    q["scores"].append(i["score"])
        for t in row["topics"]:
            if t["id"].startswith("lec."):
                continue
            for h in t.get("history") or []:
                if inside(day(h["at"])):
                    fixed[t["id"]] += h["status"] == "resolved"
                    new_weak[t["id"]] += h["status"] in ("weak", "recurring")
    given = handed = 0
    for w in class_work.of_class(cls["id"]):
        if w["status"] == "sent" and w.get("due_at") and w["due_at"] < now_utc() and inside(day(w["due_at"])):
            done = {s["student"] for s in class_work.submissions(w) if s["status"] != "open"}
            for m in members:
                if classroom.targeted(w.get("target"), m) and w["due_at"] >= m["joined_at"]:
                    given += 1
                    handed += m["student"] in done
    tasks = {t["id"] for t in ai_tasks.of_class(cls["id"])}
    runs = [r for tid in tasks for r in store.list("ai_runs", where=("task", tid)) if r["status"] == "done" and inside(day(r["finished_at"]))]
    label = lambda t: curriculum.label(t, lang, names)  # noqa: E731
    moved = [{**p, "change": round(p["now"] - p["old"], 3)} for p in people if p["now"] is not None and p["old"] is not None]
    hard = [{"topic_id": t, "name": label(t), "average": _mean([s for _, s in xs]), "students": len({u for u, s in xs if s < academic.WEAK_BELOW}),
             "of": len({u for u, _ in xs})} for t, xs in topics.items()]
    return {
        "period": kind, "start": start.isoformat(), "end": end.isoformat(), "running": end >= today, "students": len(members),
        "active": sum(p["results"] > 0 for p in people), "results": len(now_all), "average": _mean(now_all), "before": _mean(old_all),
        "given": given, "handed": handed, "sessions": len(runs),
        "improved": sorted([p for p in moved if p["change"] >= MOVED], key=lambda p: -p["change"])[:8],
        "falling": sorted([p for p in moved if p["change"] <= -MOVED], key=lambda p: p["change"])[:8],
        "quiet": [p["name"] for p in people if not p["results"]],
        "topics": sorted([h for h in hard if h["average"] < academic.STRONG_FROM], key=lambda h: h["average"])[:8],
        "new_weak": [{"topic_id": t, "name": label(t), "students": n} for t, n in new_weak.most_common(6) if n],
        "fixed": [{"topic_id": t, "name": label(t), "students": n} for t, n in fixed.most_common(6) if n],
        "mistakes": [{"mistake": k, "count": n} for k, n in lost.most_common(4)],
        "questions": sorted([{"question": q["question"][:400], "average": _mean(q["scores"]), "answers": len(q["scores"])}
                             for q in questions.values() if len(q["scores"]) >= 2 and _mean(q["scores"]) < academic.WEAK_BELOW], key=lambda q: q["average"])[:5],
    }
