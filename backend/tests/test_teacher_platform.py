"""Phase 2: classes, homework and exams with AI-suggested marks, AI sessions, analytics, messages, reports."""
import json
from datetime import date, timedelta

import pytest

from app.core.exceptions import AIServiceError
from app.services import academic, ai_tasks, class_insights, class_work, classroom, groq_service, training, vision
from app.services.docstore import now_utc, store
from tests.test_academic import OHM
from tests.test_api_v2 import TODAY, add_physics, api  # noqa: F401
from tests.test_learning_community import as_user, world  # noqa: F401
from tests.test_study_help import help_, jpg, lecture  # noqa: F401

P = "/api/v1"
NEWTON = "physics.motion.forces"
QS = [{"id": "a", "type": "choice", "q": "Unit of force?", "choices": ["N", "J", "W"], "answer": "N", "marks": 1, "topic_id": NEWTON},
      {"id": "b", "type": "truefalse", "q": "R = V / I", "answer": "true", "marks": 1, "topic_id": OHM},
      {"id": "c", "type": "long", "q": "F = 20 N, m = 4 kg. Find a.", "answer": "a = F/m = 5 m/s²", "scheme": "1 rule, 2 answer", "marks": 3, "topic_id": NEWTON}]


def ok(r, code=200):
    assert r.status_code == code, r.text
    return r.json()


@pytest.fixture
def school(help_, monkeypatch):  # noqa: F811
    """A teacher "t1" with a physics class; students u1 and u2."""
    for mod in (classroom, class_work):
        monkeypatch.setattr(mod, "later", lambda fn, *a: fn(*a))
    from app.api.routes import teacher
    monkeypatch.setattr(teacher, "today_in_tz", lambda tz=None, now=None: help_.state["today"])
    monkeypatch.setattr(classroom, "today_in_tz", lambda tz=None, now=None: help_.state["today"])
    class_insights._cache.clear()
    help_.fake.users["u1"].update(role="student", onboarding_completed=True)
    help_.fake.users["u2"] = {"language": "ar", "full_name": "Mona Ali", "role": "student", "onboarding_completed": True}
    help_.fake.users["t1"] = {"language": "en", "full_name": "Mr Samir", "role": "teacher"}
    as_user(help_, "t1")
    help_.cls = ok(help_.post(f"{P}/teacher/classes", json={"name": "3A", "subject_slug": "physics", "upload_days": [0], "offline_days": [3]}), 201)["id"]
    help_.code = ok(help_.get(f"{P}/teacher"))["code"]
    return help_


def join(s, uid="u1"):
    as_user(s, uid)
    return s.post(f"{P}/classes/{s.cls}/join", json={"code": s.code.lower()})


def give(s, **kw):
    """The teacher writes and sends work."""
    as_user(s, "t1")
    w = ok(s.post(f"{P}/teacher/classes/{s.cls}/work", json={"kind": kw.pop("kind", "homework"), "title": "Forces"}), 201)["id"]
    ok(s.put(f"{P}/teacher/work/{w}", json={"questions": QS, **kw}))
    ok(s.post(f"{P}/teacher/work/{w}/send"))
    return w


@pytest.fixture
def marks_ai(monkeypatch):
    said = {"points": [{"for": "rule", "worth": 1, "got": 1}, {"for": "answer", "worth": 2, "got": 0}], "mistake": "calculation", "feedback": "check the division", "sure": True}
    monkeypatch.setattr(groq_service, "complete", lambda prompt, **k: (json.dumps({"items": [{"n": 0, **said}]}), "m"))
    return said


# ----------------------------------------------------------------------------- joining and what it shares
def test_a_student_joins_with_the_teacher_id_and_shares_one_subject(school):
    as_user(school, "u1")
    found = ok(school.get(f"{P}/classes/find/{school.code}"))
    assert found["teacher"] == "Mr Samir" and [c["name"] for c in found["classes"]] == ["3A"]
    assert school.get(f"{P}/classes/find/ZZZZZZ").status_code == 404
    assert school.post(f"{P}/classes/{school.cls}/join", json={"code": "ZZZZZZ"}).status_code == 404   # the class id alone opens nothing
    ok(join(school), 201)
    ok(join(school), 201)                                                                             # twice is once
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "physics", "title": "P"}, [{"question": "q", "score": 0, "topic_ids": [OHM]}])
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "math", "title": "SECRET"}, [{"question": "q", "score": 0, "topic_ids": ["math.algebra.quadratics"]}])
    as_user(school, "t1")
    seen = ok(school.get(f"{P}/students/u1/academic"))
    assert [s["subject_slug"] for s in seen["subjects"]] == ["physics"] and "SECRET" not in json.dumps(seen)
    assert "SECRET" not in school.get(f"{P}/students/u1/timeline").text
    assert {s["subject_slug"] for s in ok(school.get(f"{P}/students/u1/progress"))["progress"]["subjects"]} == {"physics"}
    assert school.get(f"{P}/students/u1/plan").status_code == 404                                     # never shared by a class
    assert ok(school.get(f"{P}/links"))[0]["scopes"] == ["progress", "results"]
    as_user(school, "u1")
    me = ok(school.get(f"{P}/me/access"))["people"][0]
    assert me["name"] == "Mr Samir" and me["subjects"] == ["physics"]
    ok(school.delete(f"{P}/classes/{school.cls}"))                                                    # leaving ends it now
    as_user(school, "t1")
    assert school.get(f"{P}/students/u1/academic").status_code == 404
    assert ok(school.get(f"{P}/teacher/classes/{school.cls}"))["members"] == []


def test_stopping_the_teacher_leaves_the_class_and_a_code_survives_it(school):
    ok(join(school), 201)
    ok(school.delete(f"{P}/me/access/t1"))
    assert classroom.memberships("u1") == [] and store.get("links/u1:t1") is None
    code = ok(school.post(f"{P}/me/access/code", json={"role": "teacher", "scopes": ["plan"]}), 201)["code"]
    as_user(school, "t1")
    ok(school.post(f"{P}/links", json={"code": code}), 201)
    assert school.get(f"{P}/students/u1/academic").status_code == 404
    ok(join(school), 201)
    as_user(school, "t1")
    ok(school.get(f"{P}/students/u1/academic"))
    ok(school.delete(f"{P}/teacher/classes/{school.cls}/members/u1"))
    assert school.get(f"{P}/students/u1/academic").status_code == 404                                 # the class part ended
    ok(school.get(f"{P}/students/u1/plan"))                                                           # what they gave by code did not


def test_nobody_else_reaches_a_class(school):
    ok(join(school), 201)
    w = give(school)
    school.fake.users["t2"] = {"language": "en", "full_name": "Other", "role": "teacher"}
    as_user(school, "t2")
    for path in (f"classes/{school.cls}", f"classes/{school.cls}/overview", f"work/{w}", f"work/{w}/results", f"work/{w}/students/u1",
                 f"classes/{school.cls}/messages", "messages/u1", f"classes/{school.cls}/members/u1/report"):
        assert school.get(f"{P}/teacher/{path}").status_code == 404, path
    assert school.delete(f"{P}/teacher/classes/{school.cls}").status_code == 404
    as_user(school, "u2")                                                                             # a student who did not join
    assert school.get(f"{P}/teacher").status_code == 403
    assert school.get(f"{P}/classes/{school.cls}").status_code == 404 and school.get(f"{P}/work/{w}").status_code == 404
    as_user(school, "t1")
    assert school.post(f"{P}/classes/{school.cls}/join", json={"code": school.code}).status_code == 403
    ok(school.patch(f"{P}/teacher/classes/{school.cls}", json={"open": False}))
    assert join(school, "u2").status_code == 409


# ----------------------------------------------------------------------------- the schedule
def test_the_class_schedule_lands_in_the_students_own_subject(school):
    as_user(school, "u1")
    eid = add_physics(school, upload_days=[1], offline_days=[])
    own = lecture(school, eid, "2026-11-30")                                                          # the same lecture, added by the student
    school.patch(f"{P}/subjects/{eid}/lectures/{own['id']}", json={"watch_done": True})
    ok(join(school), 201)
    assert (s := ok(school.get(f"{P}/subjects"))[0])["upload_days"] == [0, 1] and s["offline_days"] == [3]
    as_user(school, "t1")
    url = f"{P}/teacher/classes/{school.cls}/lectures"
    first = ok(school.post(url, json={"lecture_date": "2026-11-30", "title": "Ohm's law", "topic_ids": [OHM]}), 201)["id"]
    second = ok(school.post(url, json={"lecture_date": "2026-12-03", "type": "offline"}), 201)["id"]
    as_user(school, "u1")
    mine = ok(school.get(f"{P}/subjects/{eid}/lectures"))
    assert len(mine) == 2 and mine[0]["id"] == own["id"] and mine[0]["lesson_name"] == "Ohm's law" and mine[0]["watch_done"]
    as_user(school, "t1")
    ok(school.put(f"{url}/{first}", json={"lecture_date": "2026-12-01", "title": "Ohm"}))
    ok(school.delete(f"{url}/{second}"))
    ok(school.patch(f"{P}/teacher/classes/{school.cls}", json={"offline_days": []}))
    as_user(school, "u1")
    mine = ok(school.get(f"{P}/subjects/{eid}/lectures"))
    assert [(m["lesson_name"], m["lecture_date"]) for m in mine] == [("Ohm", "2026-12-01")]
    assert ok(school.get(f"{P}/subjects"))[0]["offline_days"] == []
    as_user(school, "t1")
    ok(school.delete(f"{url}/{first}"))                                                               # they already watched it: it stays theirs
    assert len(school.fake.list_lectures("u1", eid)) == 1


def test_a_new_student_gets_the_subject_and_every_lecture(school):
    as_user(school, "t1")
    topic = ok(school.post(f"{P}/curriculum/physics/topics", json={"name": "Mr Samir's tricks"}), 201)["id"]
    ok(school.post(f"{P}/teacher/classes/{school.cls}/lectures", json={"lecture_date": "2026-11-30", "topic_ids": [topic]}), 201)
    ok(join(school, "u2"), 201)
    subj = ok(school.get(f"{P}/subjects"))[0]
    assert subj["subject_slug"] == "physics" and subj["total_lectures"] == 1
    assert ok(school.get(f"{P}/subjects/{subj['id']}/lectures"))[0]["topics"][0]["name"] == "Mr Samir's tricks"


# ----------------------------------------------------------------------------- homework: answer -> suggest -> approve
def test_marks_count_only_after_the_teacher_approved_them(school, marks_ai):
    ok(join(school), 201)
    w = give(school)
    as_user(school, "u1")
    listed = ok(school.get(f"{P}/classes"))["work"]
    assert [(x["id"], x["state"], x["total"]) for x in listed] == [(w, "todo", 5)]
    sheet = school.get(f"{P}/work/{w}")
    assert "a = F/m" not in sheet.text and "scheme" not in sheet.text and "right" not in sheet.json()["questions"][0]
    assert school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "made up"}}).status_code == 422
    ok(school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "N", "c": "a = 20/4 = 4", "zz": "x"}}))
    done = ok(school.post(f"{P}/work/{w}/submit"))
    assert done["state"] == "submitted" and "a = F/m" not in json.dumps(done)
    assert school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "J"}}).status_code == 409
    assert academic.assessments("u1", "en") == []                                                     # the AI's marks are only a suggestion
    as_user(school, "t1")
    s = ok(school.get(f"{P}/teacher/work/{w}/students/u1"))
    assert s["status"] == "checked" and [q["got"] for q in s["questions"]] == [1, 0, 1]
    assert s["questions"][1]["mistake"] == "blank"
    body = {"marks": {"a": {"marks": 1}, "b": {"marks": 0}, "c": {"marks": 2.5, "feedback": "Nearly!", "mistake": "calculation"}}, "comment": "Good work"}
    assert school.put(f"{P}/teacher/work/{w}/students/u1", json={"marks": {**body["marks"], "c": {"marks": 9}}}).status_code == 422
    ok(school.put(f"{P}/teacher/work/{w}/students/u1", json=body))
    rec = academic.assessments("u1", "en")[0]
    assert rec["source"] == "teacher" and rec["verified"] == "teacher" and (rec["marks"], rec["max_marks"]) == (3.5, 5)
    assert [i["mistake"] for i in rec["items"]] == [None, "blank", "calculation"]
    assert rec["items"][2]["topic_ids"] == [NEWTON]
    as_user(school, "u1")
    back = ok(school.get(f"{P}/work/{w}"))
    assert back["state"] == "returned" and back["marks"] == 3.5 and back["comment"] == "Good work"
    assert back["questions"][2]["feedback"] == "Nearly!" and back["questions"][2]["right"].startswith("a = F/m")
    as_user(school, "t1")
    body["marks"]["b"]["marks"] = 1
    ok(school.put(f"{P}/teacher/work/{w}/students/u1", json=body))                                    # changed later: replaced, not added
    assert [a["marks"] for a in academic.assessments("u1", "en")] == [4.5]
    r = ok(school.get(f"{P}/teacher/work/{w}/results"))
    assert r["students"][0]["marks"] == 4.5 and r["questions"][2]["average"] == 0.833


def test_approve_all_leaves_what_the_ai_was_not_sure_about(school, marks_ai):
    ok(join(school), 201), ok(join(school, "u2"), 201)
    w = give(school)
    for uid, sure in (("u1", True), ("u2", False)):
        marks_ai["sure"] = sure
        as_user(school, uid)
        ok(school.put(f"{P}/work/{w}/answers", json={"answers": {"c": "x"}}))
        ok(school.post(f"{P}/work/{w}/submit"))
    as_user(school, "t1")
    assert ok(school.post(f"{P}/teacher/work/{w}/approve-all")) == {"returned": 1, "left": 1}
    assert len(academic.assessments("u1", "en")) == 1 and academic.assessments("u2", "en") == []
    ok(school.post(f"{P}/teacher/work/{w}/students/u2/reopen"))
    as_user(school, "u2")
    assert ok(school.get(f"{P}/work/{w}"))["state"] == "doing"


def test_without_the_ai_the_teacher_marks_by_hand_and_it_is_tried_again(school, monkeypatch, marks_ai):
    ok(join(school), 201)
    w = give(school)
    good = groq_service.complete

    def down(*a, **k):
        raise AIServiceError("limit")
    monkeypatch.setattr(groq_service, "complete", down)
    as_user(school, "u1")
    ok(school.put(f"{P}/work/{w}/answers", json={"answers": {"c": "a = 5"}}))
    ok(school.post(f"{P}/work/{w}/submit"))
    as_user(school, "t1")
    s = ok(school.get(f"{P}/teacher/work/{w}/students/u1"))
    assert s["status"] == "submitted" and s["waiting"] and s["questions"][2]["said"] == "a = 5"
    assert school.put(f"{P}/teacher/work/{w}/students/u1", json={"marks": {"c": {"marks": 3}}}).status_code == 422   # one mark is not all
    store.set(f"submissions/{w}:u1", {"submitted_at": now_utc() - timedelta(hours=1)}, merge=True)
    monkeypatch.setattr(groq_service, "complete", good)
    class_work.tick()
    assert store.get(f"submissions/{w}:u1")["status"] == "checked"


def test_homework_of_a_lecture_scores_that_lecture(school, marks_ai):
    ok(join(school), 201)
    as_user(school, "t1")
    lid = ok(school.post(f"{P}/teacher/classes/{school.cls}/lectures", json={"lecture_date": "2026-11-30"}), 201)["id"]
    w = give(school, lecture_id=lid)
    as_user(school, "u1")
    ok(school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "N"}}))
    ok(school.post(f"{P}/work/{w}/submit"))
    hw = ok(school.get(f"{P}/students/me/homework"))["done"][0]
    assert hw["status"] == "done"
    as_user(school, "t1")
    ok(school.post(f"{P}/teacher/work/{w}/approve-all"))
    as_user(school, "u1")
    assert ok(school.get(f"{P}/students/me/homework"))["done"][0]["score"] == 0.2


# ----------------------------------------------------------------------------- exams
def test_an_exam_hides_its_questions_and_ends_on_time(school, marks_ai):
    ok(join(school), 201)
    soon, end = now_utc() + timedelta(hours=1), now_utc() + timedelta(hours=3)
    as_user(school, "t1")
    x = ok(school.post(f"{P}/teacher/classes/{school.cls}/work", json={"kind": "exam", "title": "E"}), 201)["id"]
    ok(school.put(f"{P}/teacher/work/{x}", json={"questions": QS}))
    assert school.post(f"{P}/teacher/work/{x}/send").status_code == 422                               # no end date
    w = give(school, kind="exam", starts_at=soon.isoformat(), due_at=end.isoformat(), minutes=30)
    as_user(school, "u1")
    assert ok(school.get(f"{P}/work/{w}"))["state"] == "waiting" and school.post(f"{P}/work/{w}/start").status_code == 409
    store.set(f"class_work/{w}", {"starts_at": now_utc() - timedelta(minutes=1)}, merge=True)
    assert ok(school.get(f"{P}/work/{w}"))["questions"] == []                                         # not before the clock runs
    assert len(ok(school.post(f"{P}/work/{w}/start"))["questions"]) == 3
    ok(school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "N"}}))
    store.set(f"submissions/{w}:u1", {"started_at": now_utc() - timedelta(minutes=40)}, merge=True)
    assert school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "J"}}).status_code == 409
    class_work.tick()                                                                                 # handed in with what was saved
    assert store.get(f"submissions/{w}:u1")["status"] == "checked" and store.get(f"submissions/{w}:u1")["answers"] == {"a": "N"}


def test_sent_questions_never_change(school):
    ok(join(school), 201)
    w = give(school)
    as_user(school, "t1")
    ok(school.put(f"{P}/teacher/work/{w}", json={"title": "New name", "questions": QS[:1], "minutes": 10}))
    got = ok(school.get(f"{P}/teacher/work/{w}"))
    assert got["title"] == "New name" and len(got["questions"]) == 3 and got["minutes"] is None
    assert school.post(f"{P}/teacher/work/{w}/send").status_code == 409


def test_unfinished_questions_cannot_be_sent(school):
    as_user(school, "t1")
    for bad in ({**QS[0], "answer": "Pa"}, {**QS[2], "answer": ""}, {**QS[2], "q": " "}, {**QS[0], "choices": ["N"]}):
        w = ok(school.post(f"{P}/teacher/classes/{school.cls}/work", json={"title": "x"}), 201)["id"]
        ok(school.put(f"{P}/teacher/work/{w}", json={"questions": [bad]}))
        assert school.post(f"{P}/teacher/work/{w}/send").status_code == 422


def test_work_for_a_group_or_chosen_students(school):
    ok(join(school), 201), ok(join(school, "u2"), 201)
    as_user(school, "t1")
    g = ok(school.patch(f"{P}/teacher/classes/{school.cls}", json={"groups": [{"name": "Stars"}]}))["groups"][0]["id"]
    ok(school.put(f"{P}/teacher/classes/{school.cls}/members/u2", json={"group": g}))
    give(school, target={"type": "group", "group": g})
    give(school, target={"type": "students", "students": ["u1", "stranger"]})
    for uid in ("u1", "u2"):
        as_user(school, uid)
        assert len(ok(school.get(f"{P}/classes"))["work"]) == 1


# ----------------------------------------------------------------------------- the AI writes, photos are read
def test_ai_questions_are_checked_before_the_teacher_sees_them(school, monkeypatch):
    asked = []
    rows = [{"type": "choice", "q": "Q1", "topic": OHM, "marks": 1, "solution": "s", "choices": ["1", "2", "3", "4"], "correct": "2"},
            {"type": "choice", "q": "Q2", "topic": OHM, "marks": 1, "solution": "s", "choices": ["1", "2", "3"], "correct": "9"},       # not a choice
            {"type": "long", "q": "Q3", "topic": "made.up", "marks": 4, "solution": "x^2 = 4", "points": "p"},
            {"type": "long", "q": "Q4", "topic": OHM, "marks": 4, "solution": "one too many", "points": "p"}]
    monkeypatch.setattr(groq_service, "complete", lambda p, **k: asked.append(p) or (json.dumps({"questions": rows}), "m"))
    as_user(school, "t1")
    url = f"{P}/teacher/classes/{school.cls}/questions"
    made = ok(school.post(url, json={"topics": [OHM], "counts": {"choice": 2, "long": 1}, "about": "batteries"}))["questions"]
    assert [q["q"] for q in made] == ["Q1", "Q3"] and made[0]["answer"] == "2" and sorted(made[0]["choices"]) == ["1", "2", "3", "4"]
    assert made[1]["topic_id"] == OHM and "x^(2)" in made[1]["answer"].replace("²", "^(2)") and "batteries" in asked[0]
    assert school.post(url, json={"topics": [], "counts": {"choice": 1}}).status_code == 422
    assert school.post(url, json={"topics": [OHM], "counts": {"choice": 50}}).status_code == 422


def test_a_photographed_paper_and_its_key(school, monkeypatch):
    pages = iter([("1 | choice | Unit of force? | N ;; J ;; W | - | 1\n2 | long | Find a when F = 20 N, m = 4 kg | - | - | ?", True),
                  ("1 | (a) | - | ?\n2 | a = F/m ; = 5 | 1 rule ; 2 answer | 3", True)])
    monkeypatch.setattr(vision, "_ask", lambda img, after, prompt="": next(pages))
    as_user(school, "t1")
    w = ok(school.post(f"{P}/teacher/classes/{school.cls}/work", json={"title": "x"}), 201)["id"]
    send = lambda what: ok(school.post(f"{P}/teacher/work/{w}/photos", files=[("photos", ("p.jpg", jpg(), "image/jpeg"))], data={"what": what}))  # noqa: E731
    send("questions")
    qs = ok(school.get(f"{P}/teacher/work/{w}"))["questions"]
    assert [q["type"] for q in qs] == ["choice", "long"] and qs[1]["marks"] == 5 and not qs[0]["answer"]
    send("key")
    qs = ok(school.get(f"{P}/teacher/work/{w}"))["questions"]
    assert qs[0]["answer"] == "N" and qs[1]["answer"] == "a = F/m\n= 5" and qs[1]["marks"] == 3 and "rule" in qs[1]["scheme"]
    ok(school.post(f"{P}/teacher/work/{w}/send"))


def test_photos_of_a_notebook_are_marked_like_typed_answers(school, marks_ai, monkeypatch):
    ok(join(school), 201)
    w = give(school)
    seen = []
    monkeypatch.setattr(vision, "_ask", lambda img, after, prompt="": seen.append(prompt) or ("1 | b\n2 | false\n3 | a = F/m ; = 5 | m/s", True))
    as_user(school, "u1")
    ok(school.put(f"{P}/work/{w}/answers", json={"answers": {"a": "N"}}))
    assert ok(school.post(f"{P}/work/{w}/photos", files={"photo": ("p.jpg", jpg(), "image/jpeg")}), 201)["photos"] == 1
    assert school.get(f"{P}/work/{w}/photos/0").status_code == 200
    ok(school.post(f"{P}/work/{w}/submit"))
    got = store.get(f"submissions/{w}:u1")["answers"]
    assert got == {"a": "N", "b": "false", "c": "a = F/m\n= 5 | m/s"}                                 # what was typed wins
    assert "a = F/m = 5" not in seen[0]                                                               # the reader never sees the right answers
    as_user(school, "t1")
    assert school.get(f"{P}/teacher/work/{w}/students/u1/photos/0").status_code == 200
    as_user(school, "u2")
    assert school.get(f"{P}/work/{w}/photos/0").status_code == 404


@pytest.mark.parametrize("said, want", [("(b)", "J"), ("b) J", "J"), ("N", "N"), ("ج", "W"), ("d", ""), ("banana", ""), ("", "")])
def test_choice_letters(said, want):
    assert class_work._choice(["N", "J", "W"], said) == want


# ----------------------------------------------------------------------------- AI sessions
def session_ai(monkeypatch, verdicts):
    qs = [{"level": lv, "q": f"L{lv}-{k}", "answer": "model", "hint": "h"} for lv in (1, 2, 3) for k in (1, 2)]
    prompts, said = [], iter(verdicts)

    def complete(prompt, **k):
        prompts.append(prompt)
        if "Grade one answer" in prompt:
            v = next(said)
            return json.dumps({"verdict": v, "mistake": None if v == "correct" else "concept", "feedback": "f"}), "m"
        return json.dumps({"lesson": "- lesson", "questions": qs}), "m"
    monkeypatch.setattr(groq_service, "complete", complete)
    return prompts


def test_a_teachers_session_follows_the_student_and_reports_back(school, monkeypatch):
    prompts = session_ai(monkeypatch, ["correct", "wrong", "correct", "correct"])
    ok(join(school), 201), ok(join(school, "u2"), 201)
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "physics", "title": "E"}, [{"question": "q", "score": 0, "topic_ids": [OHM]}])
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": OHM, "type": "explain", "objective": "use R = V/I both ways"}), 201)["id"]
    assert school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": "math.algebra.quadratics"}).status_code == 422
    as_user(school, "u1")
    assert ok(school.get(f"{P}/classes"))["sessions"][0]["status"] == "none"
    x = ok(school.post(f"{P}/ai-sessions/{t}/start"))
    assert any("use R = V/I both ways" in p for p in prompts) and x["total"] == 4 and [q["question"] for q in x["questions"]] == ["L1-1"]
    assert "L1-2" not in json.dumps(x) and x["questions"][0]["model_answer"] is None
    assert ok(school.post(f"{P}/ai-sessions/{t}/start"))["id"] == x["id"]                             # carries on
    for i in range(4):
        x = ok(school.post(f"{P}/training/{x['id']}/answer", json={"index": i, "answer": "a"}))
    assert [q["question"] for q in x["questions"]] == ["L1-1", "L2-1", "L1-2", "L2-2"] and x["status"] == "done"
    as_user(school, "t1")
    r = ok(school.get(f"{P}/teacher/sessions/{t}"))
    assert r["summary"]["students"] == 2 and r["summary"]["done"] == 1 and r["summary"]["average"] == 0.75 and r["summary"]["improved"] == 1
    me = next(s for s in r["students"] if s["student"] == "u1")
    assert me["before"]["status"] == "weak" and me["after"]["estimate"] > 0 and len(me["answers"]) == 4
    assert ok(school.get(f"{P}/teacher/classes/{school.cls}/sessions"))[0]["done"] == 1


def test_a_session_waits_for_its_time_and_needs_no_weakness(school, monkeypatch):
    session_ai(monkeypatch, ["correct"] * 3)
    ok(join(school), 201)
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions",
                       json={"topic_id": NEWTON, "type": "test", "starts_at": (now_utc() + timedelta(hours=2)).isoformat()}), 201)["id"]
    as_user(school, "u1")
    assert school.post(f"{P}/ai-sessions/{t}/start").status_code == 409
    store.set(f"ai_tasks/{t}", {"starts_at": now_utc() - timedelta(minutes=1)}, merge=True)
    told = []
    monkeypatch.setattr(ai_tasks.notification_service, "tell", lambda uid, *a, **k: told.append(uid))
    ai_tasks.tick(), ai_tasks.tick()
    assert told == ["u1"]
    x = ok(school.post(f"{P}/ai-sessions/{t}/start"))
    assert x["kind"] == "recheck" and x["total"] == 3 and x["lesson"] == ""
    as_user(school, "u2")
    assert school.post(f"{P}/ai-sessions/{t}/start").status_code == 404


# ----------------------------------------------------------------------------- analytics
def result(day, score, items=(), **kw):
    return {"at": f"{day.isoformat()}T10:00:00+00:00", "score": score, "items": [{"at": f"{day.isoformat()}T10:00:00+00:00", **i} for i in items], **kw}


def test_class_numbers():
    today = date(2026, 12, 16)
    slip = {"mistake": "calculation", "topic_ids": [OHM]}
    rows = [
        {"student": "a", "name": "A", "group": None, "topics": [{"id": OHM, "estimate": 0.3, "status": "recurring"}, {"id": NEWTON, "estimate": 0.5, "status": "ok"}],
         "results": [result(today - timedelta(days=40), 0.8), result(today - timedelta(days=2), 0.4, [slip, slip])]},
        {"student": "b", "name": "B", "group": None, "topics": [{"id": OHM, "estimate": 0.9, "status": "strong"}, {"id": "lec.x", "estimate": 0.1, "status": "weak"}],
         "results": [result(today - timedelta(days=30), 0.9, [slip])]},
        {"student": "c", "name": "C", "group": None, "topics": [], "results": []}]
    out = class_insights.summarise({"teacher": "t1", "subject_slug": "physics"}, rows, {"a": {"given": 3, "missing": 2}}, today, "en")
    a, b, c = (next(s for s in out["students"] if s["student"] == x) for x in "abc")
    assert a["level"] == 0.4 and a["change"] == -0.4 and a["needs_help"] == ["recurring", "low", "falling", "missing"]
    assert b["needs_help"] == ["quiet"] and c["level"] is None and c["needs_help"] == []
    assert out["students"][0]["student"] == "a" and out["summary"]["needs_help"] == 2 and out["summary"]["level"] == 0.45
    assert [(t["topic_id"], t["weak"], t["average"]) for t in out["topics"]] == [(OHM, 1, 0.6), (NEWTON, 0, 0.5)]
    assert out["mistakes"] == [{"topic_id": OHM, "name": out["topics"][0]["name"], "mistake": "calculation", "count": 3, "students": 2}]
    assert len(out["weeks"]) == 8 and out["weeks"][-1]["average"] == 0.4


def test_the_overview_reads_the_class(school, marks_ai):
    ok(join(school), 201)
    give(school, due_at=(now_utc() + timedelta(days=1)).isoformat())
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "physics", "title": "E"}, [{"question": "q", "score": 0, "topic_ids": [OHM]}])
    as_user(school, "t1")
    o = ok(school.get(f"{P}/teacher/classes/{school.cls}/overview"))
    assert o["summary"]["students"] == 1 and o["topics"][0]["topic_id"] == OHM and o["students"][0]["given"] == 1
    assert o["sessions"]["tasks"] == 0


# ----------------------------------------------------------------------------- messages and reports
def test_messages_stay_between_the_teacher_and_the_student(school):
    ok(join(school), 201), ok(join(school, "u2"), 201)
    as_user(school, "t1")
    g = ok(school.patch(f"{P}/teacher/classes/{school.cls}", json={"groups": [{"name": "G"}]}))["groups"][0]["id"]
    ok(school.put(f"{P}/teacher/classes/{school.cls}/members/u2", json={"group": g}))
    ok(school.post(f"{P}/teacher/classes/{school.cls}/messages", json={"text": "Bring a calculator"}), 201)
    ok(school.post(f"{P}/teacher/classes/{school.cls}/messages", json={"text": "Only the group", "group": g}), 201)
    ok(school.post(f"{P}/teacher/messages/u1", json={"text": "Well done"}), 201)
    assert school.post(f"{P}/teacher/messages/u1", json={"text": "you bitch"}).status_code == 422
    assert school.post(f"{P}/teacher/messages/stranger", json={"text": "hi"}).status_code == 404
    as_user(school, "u1")
    assert ok(school.get(f"{P}/classes"))["classes"][0]["unread"] == 2
    one = ok(school.get(f"{P}/classes/{school.cls}"))
    assert [m["text"] for m in one["messages"]] == ["Bring a calculator"]
    assert [m["text"] for m in ok(school.get(f"{P}/classes/{school.cls}/chat"))] == ["Well done"]
    assert ok(school.get(f"{P}/classes"))["classes"][0]["unread"] == 0
    ok(school.post(f"{P}/classes/{school.cls}/chat", json={"text": "Thank you"}), 201)
    as_user(school, "u2")
    assert ok(school.get(f"{P}/classes/{school.cls}/chat")) == [] and len(ok(school.get(f"{P}/classes/{school.cls}"))["messages"]) == 2
    as_user(school, "t1")
    assert ok(school.get(f"{P}/teacher"))["unread"] == 1
    assert [m["from"] for m in ok(school.get(f"{P}/teacher/messages/u1"))] == ["teacher", "student"]
    assert ok(school.get(f"{P}/teacher"))["unread"] == 0
    as_user(school, "u1")
    ok(school.delete(f"{P}/classes/{school.cls}"))
    as_user(school, "t1")
    assert school.post(f"{P}/teacher/messages/u1", json={"text": "come back"}).status_code == 404     # leaving ends it


def test_reports_reach_only_who_the_teacher_chose(school):
    ok(join(school), 201)
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "physics", "title": "E"}, [{"question": "q", "score": 0, "topic_ids": [OHM], "mistake": "unit"}])
    code = ok(school.post(f"{P}/me/access/code", json={"role": "parent", "scopes": ["results"]}), 201)["code"]
    school.fake.users["p1"] = {"language": "en", "full_name": "Dad", "role": "parent"}
    as_user(school, "p1")
    ok(school.post(f"{P}/links", json={"code": code}), 201)
    as_user(school, "t1")
    url = f"{P}/teacher/classes/{school.cls}/members/u1"
    data = ok(school.get(f"{url}/report"))["data"]
    assert data["weak"] == 1 and data["topics"][0]["status"] == "weak" and data["mistakes"] == [{"mistake": "unit", "count": 1}]
    ok(school.post(f"{url}/reports", json={"comment": "private note"}), 201)
    ok(school.post(f"{url}/reports", json={"comment": "for parents", "share_parents": True}), 201)
    rid = ok(school.post(f"{url}/reports", json={"comment": "for Ahmed", "share_student": True}), 201)["id"]
    assert len(ok(school.get(f"{url}/report"))["saved"]) == 3 and school.get(f"{P}/students/u1/reports").status_code == 404
    as_user(school, "u1")
    assert [r["comment"] for r in ok(school.get(f"{P}/students/me/reports"))] == ["for Ahmed"]
    as_user(school, "p1")
    assert [r["comment"] for r in ok(school.get(f"{P}/students/u1/reports"))] == ["for parents"]
    assert school.delete(f"{P}/teacher/reports/{rid}").status_code == 403


# ----------------------------------------------------------------------------- deleting accounts
def test_a_deleted_account_leaves_nothing(school, marks_ai):
    from app.services import access, class_messages, class_reports

    def erase(uid):
        for m in (class_work, class_messages, ai_tasks, class_reports, classroom, access):
            m.erase(uid)
    ok(join(school), 201)
    w = give(school)
    as_user(school, "u1")
    ok(school.post(f"{P}/work/{w}/photos", files={"photo": ("p.jpg", jpg(), "image/jpeg")}), 201)
    pid = store.get(f"submissions/{w}:u1")["photos"][0]
    ok(school.post(f"{P}/classes/{school.cls}/chat", json={"text": "hi"}), 201)
    erase("u1")
    assert not class_work.photo_path(pid).exists()
    left = [k for k in store.backend.docs if "u1" in k and not k.startswith("users/")]
    assert left == []
    erase("t1")
    assert [k for k in store.backend.docs if not k.startswith("users/")] == []


def test_training_still_works_without_a_teacher(school, monkeypatch):
    session_ai(monkeypatch, ["wrong"] * 4)
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "physics", "title": "E"}, [{"question": "q", "score": 0, "topic_ids": [OHM]}])
    x = training.start("u1", OHM, "training", TODAY, "en")
    for i in range(4):
        x = training.answer("u1", x["id"], i, "a", False, TODAY, "en")
    assert [q["question"] for q in x["questions"]] == ["L1-1", "L1-2", "L2-1", "L2-2"] and x["status"] == "done"
