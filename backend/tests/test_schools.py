"""The school platform: people and roles, classes, analytics, AI sessions for students, AI training for teachers."""
import json
import re
from datetime import timedelta

import pytest

from app.core.exceptions import AIServiceError
from app.services import academic, ai_tasks, curriculum, groq_service, notification_service, school_insights, schools, teacher_training
from app.services.docstore import now_utc, store
from app.services.teacher_paths import learn_path
from app import school_cli
from app.school_cli import main as cli
from tests.test_academic import OHM
from tests.test_api_v2 import api  # noqa: F401
from tests.test_learning_community import as_user, world  # noqa: F401
from tests.test_study_help import help_  # noqa: F401
from tests.test_teacher_platform import NEWTON, P, join, ok, school  # noqa: F401


def result(uid, score, topic=OHM, days=3, subject="physics"):
    academic.record(uid, {"kind": "exam", "source": "teacher", "subject_slug": subject, "title": "P", "at": now_utc() - timedelta(days=days)},
                    [{"question": f"q{score}{days}", "score": score, "mistake": "concept" if score < 0.5 else None, "topic_ids": [topic]}])


@pytest.fixture
def campus(school, monkeypatch, capsys):  # noqa: F811
    """School "Nile" with: admin a1, head h1 (science: physics), teacher t1 (class 3A with u1, u2), teacher t2 (class 3B with u3, u4)."""
    s = school
    monkeypatch.setattr(school_cli, "init_firebase", lambda: None)  # never the real database
    school_insights._cache.clear()
    ok(join(s, "u1"), 201)
    ok(join(s, "u2"), 201)
    assert cli(["create", "Nile Language School"]) == 0
    code = capsys.readouterr().out.split("administrator: ")[1].split()[0]
    s.fake.users["a1"] = {"language": "en"}
    as_user(s, "a1")
    assert ok(s.post(f"{P}/school/join", json={"code": code, "full_name": "Mrs Hoda"}))["role"] == "admin"
    assert s.fake.users["a1"]["role"] == "school_admin"
    assert s.post(f"{P}/school/join", json={"code": code}).status_code == 404                 # a code works once
    s.sid = schools.membership("a1")["school"]
    deps = ok(s.put(f"{P}/school/departments", json=[{"name": "Science", "subjects": ["physics", "chemistry"]}, {"name": "Maths", "subjects": ["math"]}]))
    s.sci = deps[0]["id"]

    def invite(uid, role, **kw):
        as_user(s, "a1")
        c = ok(s.post(f"{P}/school/codes", json={"role": role, "departments": [s.sci] if role == "head" else []}), 201)["code"]
        as_user(s, uid)
        return s.post(f"{P}/school/join", json={"code": c.lower(), **kw})
    s.invite = invite
    s.fake.users["h1"] = {"language": "en", "full_name": "Mr Head", "role": "teacher"}
    s.fake.users["t2"] = {"language": "en", "full_name": "Ms Rania", "role": "teacher"}
    for u in ("u3", "u4"):
        s.fake.users[u] = {"language": "ar", "full_name": u.upper(), "role": "student", "onboarding_completed": True}
    ok(invite("h1", "head"))
    ok(invite("t1", "teacher"))
    ok(invite("t2", "teacher"))
    as_user(s, "t2")
    s.cls2 = ok(s.post(f"{P}/teacher/classes", json={"name": "3B", "subject_slug": "physics"}), 201)["id"]
    code2 = ok(s.get(f"{P}/teacher"))["code"]
    for u in ("u3", "u4"):
        as_user(s, u)
        ok(s.post(f"{P}/classes/{s.cls2}/join", json={"code": code2}), 201)
    for uid, cid in (("t1", s.cls), ("t2", s.cls2)):
        as_user(s, uid)
        ok(s.put(f"{P}/teacher/classes/{cid}/school", json={"on": True}))
    return s


def test_people_roles_and_who_may_join(campus):
    s = campus
    s.fake.users["kid"] = {"role": "student", "onboarding_completed": True}
    assert s.invite("kid", "teacher").status_code == 409                                    # never a student
    s.fake.users["new"] = {"language": "ar"}
    assert s.invite("new", "teacher").status_code == 422                                    # a name first
    ok(s.invite("new", "teacher", full_name="Mr New"))
    assert s.fake.users["new"]["role"] == "teacher"
    as_user(s, "t1")
    assert ok(s.get(f"{P}/school/me"))["role"] == "teacher"
    assert s.get(f"{P}/school/overview").status_code == 403 and s.get(f"{P}/school/staff").status_code == 403
    assert s.post(f"{P}/school/codes", json={"role": "admin"}).status_code == 403
    as_user(s, "h1")
    staff = ok(s.get(f"{P}/school/staff"))
    assert staff["codes"] == [] and s.post(f"{P}/school/codes", json={"role": "teacher"}).status_code == 403
    as_user(s, "a1")
    assert s.post(f"{P}/school/codes", json={"role": "head"}).status_code == 422            # a head needs a department
    assert s.patch(f"{P}/school/staff/a1", json={"role": "teacher"}).status_code == 409    # never without an administrator
    ok(s.patch(f"{P}/school/staff/t2", json={"subjects": ["physics", "nonsense"]}))
    assert [p["subjects"] for p in ok(s.get(f"{P}/school/staff"))["staff"] if p["uid"] == "t2"] == [["physics"]]
    as_user(s, "zz")
    assert s.get(f"{P}/school/me").status_code == 404


def test_a_class_joins_the_school_and_its_students_are_told(campus):
    s = campus
    assert store.get(f"classes/{s.cls}")["school"] == s.sid
    as_user(s, "u1")
    titles = [i["title"] for i in notification_service.inbox("u1")["items"]]
    assert any("Nile Language School" in t for t in titles)
    as_user(s, "t1")
    assert ok(s.get(f"{P}/teacher/classes/{s.cls}"))["school"] == "Nile Language School"
    s.fake.users["t9"] = {"language": "en", "full_name": "Outsider", "role": "teacher"}
    as_user(s, "t9")
    c9 = ok(s.post(f"{P}/teacher/classes", json={"name": "X", "subject_slug": "physics"}), 201)["id"]
    assert s.put(f"{P}/teacher/classes/{c9}/school", json={"on": True}).status_code == 404     # not in a school
    as_user(s, "t1")
    assert s.put(f"{P}/teacher/classes/{c9}/school", json={"on": True}).status_code == 404     # not their class
    as_user(s, "a1")
    ok(s.delete(f"{P}/school/classes/{s.cls}"))
    assert store.get(f"classes/{s.cls}")["school"] is None and s.get(f"{P}/school/classes/{s.cls}").status_code == 404


def test_the_school_sees_its_classes_subjects_teachers_and_who_needs_help(campus):
    s = campus
    for u, scores in (("u1", (0.9, 0.8)), ("u2", (0.2, 0.3)), ("u3", (0.5, 0.4)), ("u4", (0.6, 0.5))):
        for k, sc in enumerate(scores):
            result(u, sc, days=2 + k)
    result("u2", 0.1, subject="math", topic="math.algebra.quadratics")             # not a subject of any class: never seen
    result("u2", 0.9, days=40)                                                     # last month, a lot better
    as_user(s, "a1")
    v = ok(s.get(f"{P}/school/overview?period=month"))
    assert v["totals"]["classes"] == 2 and v["totals"]["students"] == 4 and v["totals"]["teachers"] == 2
    assert [c["name"] for c in v["classes"]] == ["3A", "3B"] and v["classes"][1]["average"] == 0.5
    assert {t["name"] for t in v["teachers"]} == {"Mr Samir", "Ms Rania"}
    assert v["subjects"][0]["name"] == "Physics" and v["classes"][0]["subject"] == "Physics"
    assert v["topics"][0]["topic_id"] == OHM and v["topics"][0]["students"] == 4 and v["topics"][0]["mistake"] == "concept"
    helped = {h["student"]: h["reasons"] for h in v["need_help"]}
    assert "low" in helped["u2"] and "u1" not in helped
    assert "quadratics" not in json.dumps(v) and len(v["trend"]) == 6
    week = ok(s.get(f"{P}/school/overview?period=term"))
    assert week["period"] == "term"
    one = ok(s.get(f"{P}/school/classes/{s.cls}"))
    assert one["name"] == "3A" and len(one["overview"]["students"]) == 2
    assert {p["student"] for p in ok(s.get(f"{P}/school/students"))} == {"u1", "u2", "u3", "u4"}


def test_a_head_sees_only_the_subjects_of_their_department(campus):
    s = campus
    as_user(s, "a1")
    ok(s.put(f"{P}/school/departments", json=[{"id": s.sci, "name": "Science", "subjects": ["chemistry"]}]))
    as_user(s, "h1")
    v = ok(s.get(f"{P}/school/overview"))
    assert v["classes"] == [] and s.get(f"{P}/school/classes/{s.cls}").status_code == 404
    assert s.post(f"{P}/school/actions", json={"subject_slug": "physics", "topic_id": OHM, "type": "practice", "classes": [s.cls]}).status_code == 403


def test_an_ai_session_for_the_weak_students_of_the_school(campus, monkeypatch):
    s = campus
    for u, sc in (("u1", 0.9), ("u2", 0.2), ("u3", 0.1), ("u4", 0.95)):
        result(u, sc)
    as_user(s, "h1")
    body = {"title": "Ohm again", "subject_slug": "physics", "topic_id": OHM, "type": "practice", "objective": "Find R", "mode": "weak",
            "classes": [s.cls, s.cls2], "due_at": (now_utc() + timedelta(days=3)).isoformat()}
    a = ok(s.post(f"{P}/school/actions", json=body), 201)
    assert a["classes"] == 2 and a["students"] == 2 and a["state"] == "open"
    as_user(s, "u2")
    mine = ok(s.get(f"{P}/classes"))["sessions"]
    assert len(mine) == 1 and mine[0]["school"] == "Nile Language School"
    assert any("Nile Language School" in i["title"] for i in notification_service.inbox("u2")["items"])
    as_user(s, "u1")
    assert ok(s.get(f"{P}/classes"))["sessions"] == []                                   # not weak, not sent
    as_user(s, "t1")
    assert [x["school"] for x in ok(s.get(f"{P}/teacher/classes/{s.cls}/sessions"))] == ["Nile Language School"]   # the teacher sees it
    store.set(f"ai_runs/{a['id'] and ai_tasks.of_class(s.cls)[0]['id']}:u2", {"task": ai_tasks.of_class(s.cls)[0]["id"], "student": "u2", "training": "x",
                                                                              "status": "done", "score": 0.75, "before": {"estimate": 0.2}, "after": {"estimate": 0.5}})
    as_user(s, "h1")
    r = ok(s.get(f"{P}/school/actions/{a['id']}"))
    assert r["summary"]["students"] == 2 and r["summary"]["done"] == 1 and r["summary"]["improved"] == 1
    assert {c["name"] for c in r["per_class"]} == {"3A", "3B"}
    assert s.post(f"{P}/school/actions", json={**body, "classes": [s.cls], "mode": "weak", "topic_id": NEWTON}).status_code == 422   # nobody is weak
    ok(s.delete(f"{P}/school/actions/{a['id']}"))
    assert ai_tasks.of_class(s.cls) == [] and ok(s.get(f"{P}/school/actions"))[0]["state"] == "cancelled"


def test_the_ai_turns_words_into_a_draft_and_nothing_runs_by_itself(campus, monkeypatch):
    s = campus
    said = {"audience": "students", "title": "مراجعة أوم", "subject": "physics", "topic": "Ohm's law and resistance", "objective": "يحسب المقاومة",
            "type": "practice", "classes": [s.cls, "nope"], "only_weak": True, "starts_in_days": 1, "days_open": 5, "unclear": ""}
    monkeypatch.setattr(groq_service, "complete", lambda prompt, **k: (json.dumps(said), "m"))
    as_user(s, "a1")
    d = ok(s.post(f"{P}/school/actions/draft", json={"text": "اعمل مراجعة لقانون أوم للضعاف في 3A من بكرة لمدة 5 أيام"}))
    assert "ohm" in curriculum.label(d["topic_id"], "en").lower() and d["classes"] == [s.cls] and d["mode"] == "weak" and d["type"] == "practice"
    assert ai_tasks.of_class(s.cls) == []                                                # a draft only
    monkeypatch.setattr(groq_service, "complete", lambda prompt, **k: (json.dumps({**said, "audience": "teachers", "teachers": []}), "m"))
    d = ok(s.post(f"{P}/school/actions/draft", json={"text": "train the physics teachers on Ohm's law"}))
    assert d["audience"] == "teachers" and set(d["teachers"]) == {"t1", "t2"}


CRIT = ("clarity", "flow", "accuracy", "examples", "interaction", "opening", "steps", "check")


@pytest.fixture
def coach(monkeypatch):
    """The AI that trains teachers. `level`: what the rubric gives; `score`: what answers get."""
    from app.core.rate_limit import limiter
    from app.services import lesson_library
    monkeypatch.setattr(limiter, "enabled", False)  # weeks of a teacher's work in one second

    class Coach:
        prompts: list[str] = []
        level, score, no_check = 2, 90, False
    c = Coach()
    c.prompts = []

    def fake(prompt, **k):
        c.prompts.append(prompt)
        if "fixed rubric" in prompt:
            return json.dumps({"marks": {k: {"level": c.level, "say": "why", "quote": "the current splits at the branch" if k == "clarity" else "words nobody said"} for k in CRIT},
                               "strengths": ["calm"], "problems": [{"say": "too fast", "quote": "", "fix": "stop"}]}), "m"
        if "You mark the answers" in prompt:
            n = len(re.findall(r'"n": \d+', prompt.split("For each one")[0]))
            return json.dumps({"marks": [{"n": i, "score": c.score, "feedback": "Good."} for i in range(n)]}), "m"
        if "six teaching skills" in prompt:
            one = {"idea": "i", "steps": ["a", "b"], "weak": "w", "strong": "a strong example", "task": "do it"}
            return json.dumps({k: one for k in ("hook", "simplify", "analogy", "story", "question", "scaffold")}), "m"
        if "Write a model lesson" in prompt:
            return json.dumps({"sections": [{"title": f"S{i}", "goal": "g", "say": "What the teacher says in class. " * 5, "why": "w"} for i in range(3)]}), "m"
        if "Analyse this part of a school curriculum" in prompt:
            return json.dumps({"lessons": [{"n": i, "goal": "g", "ideas": ["a"], "needs": ["b"], "hard": "h", "on": [0, 7] if i else []} for i in range(2)]}), "m"
        if "learns this lesson deeply" in prompt:
            return json.dumps({"wrong": [{"say": "current is used up", "fix": "measure"}], "tasks": {k: {"q": f"task {k}", "expect": f"EXPECT {k}"} for k in learn_path.TASKS}}), "m"
        if "truly UNDERSTANDS" in prompt:
            return json.dumps({k: {"q": f"test {k} {len(c.prompts)}", "expect": f"EXPECT {k}"} for k in learn_path.TESTS}), "m"
        if "You check teaching material before a teacher learns it" in prompt:
            if c.no_check:
                raise AIServiceError("busy")
            return json.dumps({"fixes": [{"n": 1, "find": "a strong example", "put": "a right example"}, {"n": 99, "find": "x", "put": "y"}]}), "m"
        return "Use a water analogy.", "m"
    monkeypatch.setattr(groq_service, "complete", fake)
    monkeypatch.setattr(lesson_library, "ensure", lambda path, spec, extra=None: store.set(path, {
        "state": "ready", "parts": [{"title": "t", "text": "the lesson", "ask": "", "answer": ""}], "version": lesson_library.VERSION, "updated_at": now_utc()}))
    return c


def step(s, tid, do, code=200, **data):
    r = s.post(f"{P}/teacher/trainings/{tid}/step", json={"do": do, **data})
    assert r.status_code == code, r.text
    return r.json()


def test_a_teacher_training_from_the_school_to_the_report(campus, coach):
    s = campus
    for u, sc in (("u1", 0.2), ("u2", 0.3), ("u3", 0.9), ("u4", 0.95)):
        for d in (2, 3, 4):
            result(u, sc, days=d)
    as_user(s, "a1")
    needs = ok(s.get(f"{P}/school/needs"))["suggestions"]
    assert needs == []                                                                   # 2 students each: too few to say anything
    s.fake.users["u5"] = {"language": "ar", "full_name": "U5", "role": "student", "onboarding_completed": True}
    ok(join(s, "u5"), 201)
    for d in (2, 3):
        result("u5", 0.1, days=d)
    s.fake.users["u6"] = {"language": "ar", "full_name": "U6", "role": "student", "onboarding_completed": True}
    as_user(s, "u6")
    ok(s.post(f"{P}/classes/{s.cls2}/join", json={"code": store.get(f"teachers/t2")["code"]}), 201)
    result("u6", 0.9)
    school_insights._cache.clear()
    as_user(s, "a1")
    need = ok(s.get(f"{P}/school/needs"))["suggestions"]
    assert [(n["uid"], n["topic_id"]) for n in need] == [("t1", OHM)] and need[0]["gap"] > 0.5
    t = ok(s.post(f"{P}/school/trainings", json={"subject_slug": "physics", "topic_id": OHM, "objective": "fix 'current is used up'", "teachers": ["t1", "zz"]}), 201)
    assert t["teachers"] == 1 and t["state"] == "open"
    assert any("training" in i["kind"] for i in notification_service.inbox("t1")["items"])
    as_user(s, "t2")
    assert ok(s.get(f"{P}/teacher/trainings")) == [] and s.get(f"{P}/teacher/trainings/{t['id']}").status_code == 404
    as_user(s, "t1")
    assert ok(s.get(f"{P}/teacher/trainings"))[0]["status"] == "none"
    tid, talk = t["id"], "the current splits at the branch and joins again " * 12
    v = ok(s.get(f"{P}/teacher/trainings/{tid}"))
    assert v["path"] == "skill" and v["stage"] == "baseline" and v["ready"] and not coach.prompts
    step(s, tid, "teach", 422, text="short")
    step(s, tid, "next", 409)                                                             # nothing recorded yet
    v = step(s, tid, "teach", text=talk, seconds=60)
    b = v["baseline"]
    assert b["marks"]["clarity"] == 2 and b["score"] == 0.5 and b["measured"]["wpm"] == 108
    assert b["why"]["clarity"]["quote"] and not b["why"]["flow"]["quote"]                 # only what was really said
    v = step(s, tid, "next")
    assert v["stage"] == "skills" and not v["ready"]
    coach.no_check = True
    step(s, tid, "prepare", 503)                                                          # not checked: nobody sees it
    assert not ok(s.get(f"{P}/teacher/trainings/{tid}"))["ready"]
    coach.no_check, wrote = False, sum("six teaching skills" in p for p in coach.prompts)
    v = step(s, tid, "prepare")
    assert sum("six teaching skills" in p for p in coach.prompts) == wrote                # the draft waited for its check
    assert "a right example" in [k["strong"] for k in v["skills"]]
    assert v["ready"] and len(v["skills"]) == 6 and v["skills"][0]["weak_one"] and all(k["animation"]["v"] == 3 and len(k["animation"]["say"]) == 3 for k in v["skills"])
    n = len(coach.prompts)
    step(s, tid, "prepare")
    assert len(coach.prompts) == n                                                       # written once
    v = ok(s.post(f"{P}/teacher/trainings/{tid}/ask", json={"text": "How do I explain resistance?"}))
    assert v["chat"][-1]["text"] == "Use a water analogy."
    step(s, tid, "next", 409)
    for k in v["skills"]:
        step(s, tid, "skill", key=k["key"], text="Imagine water in two pipes...")
    v = step(s, tid, "next")
    assert v["stage"] == "example" and not v["ready"]
    assert len(step(s, tid, "prepare")["example"]) == 3
    step(s, tid, "compare", text="It starts with a question; I started with the definition. I will change that.")
    v = step(s, tid, "next")
    assert v["stage"] == "sections" and v["ready"] and [x["open"] for x in v["sections"]] == [True, False, False]
    step(s, tid, "section", 409, index=1, text=talk)
    assert not step(s, tid, "section", index=0, text=talk)["sections"][0]["passed"]       # half marks: again
    coach.level = 4
    for i in range(3):
        v = step(s, tid, "section", index=i, text=talk, seconds=60)
    assert "opening" not in v["sections"][2]["done"]["marks"]
    assert step(s, tid, "next")["stage"] == "final"
    v = step(s, tid, "teach", text=talk, seconds=60)
    assert v["status"] == "done" and v["score"] == 1.0 and v["final"]["score"] > v["baseline"]["score"]
    assert "first" not in next(p for p in reversed(coach.prompts) if "fixed rubric" in p).split("RUBRIC")[0]    # it does not hear which recording it is
    step(s, tid, "teach", 409, text=talk)
    as_user(s, "a1")
    r = ok(s.get(f"{P}/school/trainings/{t['id']}"))
    assert r["summary"]["done"] == 1 and r["rows"][0]["asked"] == 1
    assert r["rows"][0]["students_before"] == pytest.approx(0.21, abs=0.01) and r["rows"][0]["students_after"] is None   # later results count only
    assert r["rows"][0]["first"]["score"] == 0.5 and r["rows"][0]["last"]["score"] == 1.0 and r["rows"][0]["step"] == 5 and "text" not in r["rows"][0]["first"]
    assert any("finished" in i["title"] for i in notification_service.inbox("a1")["items"])
    ok(s.delete(f"{P}/school/trainings/{tid}"))
    assert not store.list("school_training_texts") and not store.list("school_training_runs")


def test_learning_lessons_one_does_not_know(campus, coach, monkeypatch):
    s = campus
    as_user(s, "a1")
    body = {"subject_slug": "physics", "path": "learn", "teachers": ["t1"]}
    assert s.post(f"{P}/school/trainings", json=body).status_code == 422
    t = ok(s.post(f"{P}/school/trainings", json={**body, "topics": [OHM, NEWTON, "nope"]}), 201)
    assert t["topic"] == "2 lessons" or t["topic"].startswith("2 ")
    tid = t["id"]
    as_user(s, "t1")
    v = ok(s.get(f"{P}/teacher/trainings/{tid}"))
    assert v["stage"] == "map" and not v["ready"] and len(v["lessons"]) == 2 and v["lessons"][0]["unit"]
    v = step(s, tid, "prepare")
    assert v["ready"] and "full_map" not in v                                             # not shown before they tried
    row = {"goal": "goal", "ideas": "ideas", "needs": "needs", "hard": "hard", "on": []}
    step(s, tid, "map", 422, map=[row])
    v = step(s, tid, "map", map=[row, {**row, "on": [0]}])
    assert v["map"]["score"] == 0.9 and v["full_map"][1]["on"] == [0]
    answers = ["an answer that is long enough"] * 6
    for lesson in (0, 1):
        v = step(s, tid, "next")
        assert v["stage"] == "study" and v["at"] == lesson and not v["ready"]
        v = step(s, tid, "prepare")
        assert v["ready"] and v["study"]["parts"] and "EXPECT" not in json.dumps(v["study"])
        coach.score = 40
        step(s, tid, "task", key="why", text="because")
        coach.score = 90
        for k in learn_path.TASKS:
            if k != "why":
                step(s, tid, "task", key=k, text="because of this")
        step(s, tid, "next", 409)                                                         # one task is not right yet
        v = step(s, tid, "task", key="why", text="because of that")
        assert v["study"]["tasks"][1]["expect"]
        assert step(s, tid, "next")["stage"] == "test"
        v = step(s, tid, "prepare")
        assert "EXPECT" not in json.dumps(v["test"])
        first = [q["q"] for q in v["test"]["questions"]]
        assert s.post(f"{P}/teacher/trainings/{tid}/ask", json={"text": "what is the answer?"}).status_code == 409
        coach.score = 50
        assert not step(s, tid, "test", texts=answers)["test"]["result"]["passed"]
        step(s, tid, "next", 409)
        step(s, tid, "again")
        assert [q["q"] for q in step(s, tid, "prepare")["test"]["questions"]] != first and any("Never repeat these" in p for p in coach.prompts)
        coach.score = 90
        assert step(s, tid, "test", texts=["", *answers[1:]])["test"]["result"]["passed"]    # 75%, and the deep ones 90%
        assert step(s, tid, "next")["stage"] == "design"
        assert step(s, tid, "design", texts=answers)["design"]["result"]["passed"]
        assert step(s, tid, "next")["stage"] == "class"
        step(s, tid, "end", 409)
        for i in range(6):
            v = step(s, tid, "say", text="Look, the current splits at the branch.")
        assert v["class"]["turns"] == 6 and v["class"]["chat"][-1]["role"] == "student"
        coach.level = 4 if lesson == 0 else 1
        step(s, tid, "end")
    v = step(s, tid, "next")
    assert v["stage"] == "result" and v["status"] == "open" and v["result"]["low"] == ["engagement"] and v["result"]["redo"] == {"lesson": 1, "stage": "class"}
    v = step(s, tid, "redo")
    assert v["stage"] == "class" and v["at"] == 1 and not v["class"]["chat"]
    for _ in range(6):
        step(s, tid, "say", text="Look, the current splits at the branch.")
    coach.level = 3
    step(s, tid, "end")
    v = step(s, tid, "next")
    assert v["result"]["approved"] and v["status"] == "done" and v["result"]["knowledge"] == 0.75
    as_user(s, "a1")
    row = ok(s.get(f"{P}/school/trainings/{tid}"))["rows"][0]
    assert row["result"]["approved"] and row["step"] == row["steps"] == 9 and row["lessons"][0]["tries"] == 2


def test_a_recording_becomes_words_and_a_piece_of_the_training_an_animation(campus, coach, monkeypatch):
    from app.services import speech
    from app.services.animation import choose
    s = campus
    as_user(s, "a1")
    tid = ok(s.post(f"{P}/school/trainings", json={"subject_slug": "physics", "topic_id": OHM, "teachers": ["t1"]}), 201)["id"]
    as_user(s, "t1")
    ok(s.get(f"{P}/teacher/trainings/{tid}"))
    monkeypatch.setattr(speech, "transcribe", lambda data, name, **k: f"{len(data)} {k['hint'][:7]}")
    assert ok(s.post(f"{P}/teacher/trainings/{tid}/speech", files={"file": ("a.webm", b"123", "audio/webm")}))["text"] == "3 Physics"
    monkeypatch.setattr(choose, "choose", lambda text, **k: {"kind": "scale", "params": {"left": {"x": 1, "n": 2}, "right": {"x": 0, "n": 5}}, "say": []})
    r = ok(s.post(f"{P}/teacher/trainings/{tid}/visual", json={"text": "x + 2 = 5, and what we do on one side we do on the other"}))
    assert "animation" in r
    as_user(s, "t2")
    assert s.post(f"{P}/teacher/trainings/{tid}/visual", json={"text": "x"}).status_code == 404


def test_leaving_and_deleting_an_account(campus, coach):
    s = campus
    as_user(s, "a1")
    t = ok(s.post(f"{P}/school/trainings", json={"subject_slug": "physics", "focus": "lab safety", "teachers": ["t1", "t2"]}), 201)
    as_user(s, "t1")
    ok(s.get(f"{P}/teacher/trainings/{t['id']}"))
    ok(s.post(f"{P}/school/leave"))
    assert store.get(f"classes/{s.cls}")["school"] is None and schools.membership("t1") is None
    assert store.list("school_training_runs", where=("uid", "t1")) == [] and store.get(f"school_trainings/{t['id']}")["teachers"] == ["t2"]
    schools.erase("t2")                                                                  # what deleting the account does (routes/users.py)
    assert schools.membership("t2") is None and store.get(f"classes/{s.cls2}")["school"] is None
    as_user(s, "a1")
    assert s.post(f"{P}/school/leave").status_code == 409                                # the last administrator, with others still in it
    assert teacher_training.state(store.get(f"school_trainings/{t['id']}")) == "open"
