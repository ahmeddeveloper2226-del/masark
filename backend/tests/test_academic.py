"""Phase 0: the topic tree, the academic record (evidence -> status), and who may see a student's data."""
from datetime import timedelta

import pytest

from app.services import academic, access, curriculum
from app.services.docstore import now_utc, store
from tests.test_api_v2 import add_physics, api  # noqa: F401
from tests.test_learning_community import as_user, finish_lecture, world  # noqa: F401

OHM = "physics.electricity.ohms_law"


# ----------------------------------------------------------------------------- topic tree
def test_tree_is_well_formed_and_covers_both_curricula():
    tree = curriculum._tree()
    assert len(tree) > 200
    for t in tree.values():
        assert t["ar"] and t["en"] and t["unit_ar"] and t["curricula"], t["id"]
        assert "/" not in t["id"] and not t["id"].startswith(("x.", "lec."))
    for slug in ("math", "physics", "chemistry", "biology"):
        assert any("igcse" in t["curricula"] for t in curriculum.all_for(slug))


def test_tree_subjects_match_the_catalog():
    from app.services import subject_catalog
    assert [s for s in curriculum.subjects() if not subject_catalog.get(s)] == []


def test_outside_syllabus_codes_land_on_our_topics():
    assert OHM in curriculum.find_by_code("0625:4.2")
    assert curriculum.find_by_code("0580:2.5")  # a sub-section falls back to its section
    assert curriculum.find_by_code("9999:1") == []


def test_suggestions_from_a_lesson_name():
    assert curriculum.suggest("physics", "قانون أوم")[0] == OHM
    assert curriculum.suggest("physics", "Ohm's law")[0] == OHM
    assert curriculum.suggest("math", "المعادلات التربيعية")[0] == "math.algebra.quadratics"
    assert curriculum.suggest("physics", "") == [] and curriculum.suggest("physics", "zzzz") == []


# ----------------------------------------------------------------------------- the rules
def ev(*tests, w=1.0):
    """ev([1, 0], [1]) = two tests, with these answer scores."""
    return [{"k": f"a{i}:{j}", "aid": f"a{i}", "s": s, "w": w, "at": f"2026-12-{i + 1:02d}T10:0{j}:00+00:00"}
            for i, t in enumerate(tests) for j, s in enumerate(t)]


@pytest.mark.parametrize("tests, status", [
    ([[1]], "ok"), ([[1, 1]], "strong"), ([[0, 0, 1]], "weak"),
    ([[0, 0], [0, 0]], "recurring"),
    ([[0, 0], [1]], "improving"),                   # better, but one good answer never resolves it
    ([[0, 0], [1, 1]], "improving"),
    ([[0, 0], [1, 1], [1, 1]], "resolved"),
    ([[0, 0], [1, 1], [1, 1], [0, 0, 0]], "recurring"),  # it came back
])
def test_status_rules(tests, status):
    assert academic.compute_state(ev(*tests))["status"] == status


def test_status_ignores_question_order_and_moves_once_per_test():
    a, b = academic.compute_state(ev([0, 1, 1, 1])), academic.compute_state(ev([1, 1, 1, 0]))
    assert a["status"] == b["status"] and a["estimate"] == b["estimate"] and len(a["history"]) == 1
    h = academic.compute_state(ev([0, 0], [1, 1], [1, 1]))["history"]
    assert [x["status"] for x in h] == ["weak", "improving", "resolved"]


def test_a_teachers_mark_outweighs_a_self_rating():
    both = ev([0, 0])
    both[0]["w"], both[1]["w"], both[1]["s"] = 1.0, 0.3, 1.0
    assert academic.compute_state(both)["estimate"] < 0.3


# ----------------------------------------------------------------------------- recording
def meta(**kw):
    return {"kind": "exam", "source": "teacher", "verified": "teacher", "title": "Paper 1", "subject_slug": "physics",
            "at": "2026-12-01", **kw}


def test_sending_a_result_twice_updates_it():
    items = [{"question": "Q1", "marks": 1, "max_marks": 4, "topic_ids": [OHM]}]
    ext = {"system": "sahahly", "id": "paper-7"}
    a = academic.record("u1", meta(source="sahahly", external=ext), items)
    items[0]["marks"] = 4  # re-marked after review
    assert academic.record("u1", meta(source="sahahly", external=ext), items) == a
    t = store.get(f"users/u1/topic_states/{OHM}")
    assert t["count"] == 1 and t["estimate"] == 1.0
    assert len(store.list("users/u1/assessments")) == 1


def test_marks_decide_a_papers_score():
    academic.record("u1", meta(), [{"question": "a", "marks": 2, "max_marks": 2, "topic_ids": [OHM]},
                                   {"question": "b", "marks": 0, "max_marks": 8, "topic_ids": [OHM]}], "p")
    a = academic.assessments("u1", "en")[0]
    assert (a["marks"], a["max_marks"], a["score"]) == (2, 10, 0.2)


def test_bad_source_or_kind_is_refused():
    for bad in ({"source": "someone"}, {"kind": "guess"}, {"subject_slug": ""}, {"verified": "me"}):
        with pytest.raises(ValueError):
            academic.record("u1", meta(**bad), [])


# ----------------------------------------------------------------------------- through the app
def quiz(world, monkeypatch, eid, lid, verdicts):
    from app.api.routes import lecture_study as ls
    from app.services import firestore_service as real
    state = {"messages": [{"role": "user", "content": "V = IR"}], "quiz": None}
    monkeypatch.setattr(real, "get_lecture_explain", lambda *a: state)
    monkeypatch.setattr(real, "append_lecture_explain_message", lambda *a: None)
    monkeypatch.setattr(real, "save_lecture_explain_quiz", lambda u, e, l, q: state.update(quiz=q))
    monkeypatch.setattr(ls, "lecture_quiz_questions", lambda **kw: [f"Q{i}" for i in range(len(verdicts))])
    it = iter(verdicts)
    monkeypatch.setattr(ls, "lecture_quiz_grade", lambda **kw: (next(it), "fb"))
    base = f"/api/v1/subjects/{eid}/lectures/{lid}/explain"
    r = world.post(f"{base}/quiz")
    assert r.status_code == 200, r.text
    for _ in verdicts:
        assert world.post(base, json={"message": "my answer"}).status_code == 200


def new_lecture(world, eid, **kw):
    r = world.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": "2026-11-30", **kw})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def no_old_quizzes(monkeypatch):
    from app.services import firestore_service as real
    monkeypatch.setattr(real, "list_lecture_quizzes", lambda uid: [])


def test_test_yourself_feeds_the_record_and_follows_the_topic(world, monkeypatch, no_old_quizzes):
    eid = add_physics(world)
    lec = new_lecture(world, eid, title="Circuits")
    quiz(world, monkeypatch, eid, lec["id"], ["wrong", "wrong", "correct"])
    p = world.get("/api/v1/students/me/academic").json()
    t = p["needs_work"][0]
    assert t["is_lecture"] and t["name"] == "Lecture 1 · Circuits" and t["status"] == "weak" and t["count"] == 3
    assert p["recent"][0]["source"] == "masark_test" and p["recent"][0]["items"][0]["answer"] == "my answer"

    # renaming renames it here too; giving it a topic moves the evidence to the topic
    url = f"/api/v1/subjects/{eid}/lectures/{lec['id']}"
    world.patch(url, json={"title": "Ohm"})
    assert world.get("/api/v1/students/me/academic").json()["topics"][0]["name"] == "Lecture 1 · Ohm"
    out = world.patch(url, json={"topic_ids": [OHM]}).json()
    assert out["topics"] == [{"id": OHM, "name": "Ohm's law and resistance"}]
    ts = world.get("/api/v1/students/me/academic").json()["topics"]
    assert [(t["topic_id"], t["count"]) for t in ts] == [(OHM, 3)]
    line = world.get("/api/v1/students/me/timeline").json()
    assert {e["type"] for e in line} == {"result", "topic"}

    # the lecture is deleted: what was learnt about the topic stays
    world.delete(url)
    assert len(world.get("/api/v1/students/me/academic").json()["topics"]) == 1


def test_topics_are_checked_and_own_topics_work(world):
    eid = add_physics(world)
    bad = world.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "topic_ids": ["nope"]})
    assert bad.status_code == 422
    own = world.post("/api/v1/curriculum/physics/topics", json={"name": "Space weather"}).json()
    lec = new_lecture(world, eid, topic_ids=[OHM, own["id"]])
    assert [t["name"] for t in lec["topics"]] == ["Ohm's law and resistance", "Space weather"]
    tree = world.get("/api/v1/curriculum/physics?text=ohm's law").json()
    assert curriculum.get(tree["suggested"][0])["en"] == "Ohm's law for a closed circuit"  # a lesson of the book of their year
    assert tree["units"][-1]["topics"][0]["name"] == "Space weather"
    as_user(world, "u2")
    e2 = add_physics(world)
    r = world.post(f"/api/v1/subjects/{e2}/lectures", json={"type": "online", "topic_ids": [own["id"]]})
    assert r.status_code == 422  # someone else's own topic
    assert world.get("/api/v1/curriculum/nothing").status_code == 404


def test_old_tests_are_brought_in_once(world, monkeypatch):
    from app.services import firestore_service as real
    eid = add_physics(world)
    lec = new_lecture(world, eid)
    calls = []
    monkeypatch.setattr(real, "list_lecture_quizzes", lambda uid: calls.append(uid) or [{
        "enrollment_id": eid, "lecture_id": lec["id"], "updated_at": now_utc() - timedelta(days=9),
        "quiz": {"results": [{"question": "q", "answer": "a", "verdict": "wrong", "feedback": "f"}]}}])
    for _ in range(2):
        assert len(world.get("/api/v1/students/me/academic").json()["recent"]) == 1
    assert calls == ["u1"]


# ----------------------------------------------------------------------------- who may see it
PAGES = {"progress": "progress", "academic": "results", "timeline": "results", "plan": "plan"}


def viewer(world, uid, role):
    from app.core.security import CurrentUser, get_current_user
    from app.main import app
    world.fake.users.setdefault(uid, {"language": "en"})
    app.dependency_overrides[get_current_user] = lambda: CurrentUser({"uid": uid, "email": f"{uid}@x.y"})
    if role:
        assert world.post("/api/v1/me/role", json={"role": role, "full_name": "Hoda Samir"}).status_code == 200


def seen(world, student="u1"):
    return {p for p in PAGES if world.get(f"/api/v1/students/{student}/{p}").status_code == 200}


@pytest.fixture()
def student(world, no_old_quizzes):
    world.fake.users["u1"]["onboarding_completed"] = True
    academic.record("u1", meta(), [{"question": "Q", "answer": "secret words", "score": 0, "topic_ids": [OHM]}], "p")
    return world


def code(world, role="parent", **kw):
    as_user(world, "u1")
    r = world.post("/api/v1/me/access/code", json={"role": role, **kw})
    assert r.status_code == 201, r.text
    return r.json()["code"]


def test_nobody_sees_a_student_without_their_code(student):
    viewer(student, "p1", "parent")
    assert seen(student) == set()
    for p in PAGES:  # the same answer as for a student who does not exist
        a, b = student.get(f"/api/v1/students/u1/{p}"), student.get(f"/api/v1/students/ghost/{p}")
        assert a.status_code == b.status_code == 404 and a.json() == b.json()
    as_user(student, "u2")
    assert seen(student) == set()


def test_parent_links_sees_only_what_was_shared_and_is_logged(student):
    c = code(student, scopes=["progress", "results"])
    viewer(student, "p1", "parent")
    assert student.post("/api/v1/links", json={"code": c.lower()}).status_code == 201
    assert seen(student) == {"progress", "academic", "timeline"}
    r = student.get("/api/v1/students/u1/academic")
    assert r.json()["needs_work"][0]["topic_id"] == OHM and "secret words" not in r.text  # a parent sees results, not answers
    assert [s["name"] for s in student.get("/api/v1/links").json()] == ["Ahmed E."]

    as_user(student, "u1")
    a = student.get("/api/v1/me/access").json()
    assert a["people"][0]["name"] == "Hoda Samir" and a["people"][0]["scopes"] == ["progress", "results"]
    assert {"linked", "viewed:results", "viewed:progress"} <= {v["action"] for v in a["visits"]}
    assert student.delete("/api/v1/me/access/p1").status_code == 200
    viewer(student, "p1", None)
    assert seen(student) == set() and student.get("/api/v1/links").json() == []


def test_teacher_sees_answers(student):
    c = code(student, "teacher")
    viewer(student, "t1", "teacher")
    student.post("/api/v1/links", json={"code": c})
    assert "secret words" in student.get("/api/v1/students/u1/academic").text


def test_codes_work_once_for_the_right_role_and_expire(student):
    old, c = code(student), code(student)
    viewer(student, "t1", "teacher")
    use = lambda x: student.post("/api/v1/links", json={"code": x}).status_code  # noqa: E731
    assert use(c) == 422          # a parent's code in a teacher's hands
    viewer(student, "p1", "parent")
    assert use(old) == 422        # replaced by the newer one
    assert use(c) == 201 and use(c) == 422
    c = code(student)
    store.set(f"link_codes/{c}", {"expires_at": now_utc() - timedelta(minutes=1)}, merge=True)
    viewer(student, "p2", "parent")
    assert use(c) == 422 and seen(student) == set()
    c = code(student)
    as_user(student, "u2")
    assert use(c) == 403          # a student account cannot follow anyone


def test_students_cannot_become_viewers_and_the_other_way_round(student):
    as_user(student, "u1")
    assert student.post("/api/v1/me/role", json={"role": "parent", "full_name": "X Y"}).status_code == 409
    assert student.post("/api/v1/me/role", json={"role": "school_admin", "full_name": "X Y"}).status_code == 422
    viewer(student, "p1", "parent")
    assert student.post("/api/v1/me/role", json={"role": "teacher", "full_name": "X Y"}).status_code == 409
    assert student.post("/api/v1/me/access/code", json={"role": "teacher"}).status_code == 403
    assert student.get("/api/v1/community/posts").status_code == 404


def test_one_email_can_be_a_student_and_a_teacher(student, monkeypatch):
    """The same Firebase login: the app opens the student, the dashboard (X-Masark-Side) a separate account."""
    from app.core import security
    from app.main import app
    app.dependency_overrides.pop(security.get_current_user, None)
    monkeypatch.setattr(security, "_verify_cached", lambda token: {"uid": token, "email": "a@b.c", "name": "Ahmed"})
    app_, dash = {"Authorization": "Bearer u1"}, {"Authorization": "Bearer u1", "X-Masark-Side": "staff"}
    before = dict(student.fake.users["u1"])
    s = student.post("/api/v1/auth/session", headers=dash).json()
    assert s["role"] is None and s["onboarding_completed"] is False      # a new account, not "already a student"
    assert student.post("/api/v1/me/role", json={"role": "teacher", "full_name": "Mr Ahmed"}, headers=dash).status_code == 200
    assert student.post("/api/v1/auth/session", headers=dash).json()["role"] == "teacher"
    assert student.post("/api/v1/auth/session", headers=app_).json()["onboarding_completed"] is True
    assert student.fake.users["u1"] == before                            # the student did not change
    # being the same person gives the teacher side nothing: the student must share, as with anybody
    assert student.get("/api/v1/students/u1/academic", headers=dash).status_code == 404
    c = student.post("/api/v1/me/access/code", json={"role": "teacher"}, headers=app_).json()["code"]
    assert student.post("/api/v1/links", json={"code": c}, headers=dash).status_code == 201
    assert student.get("/api/v1/students/u1/academic", headers=dash).status_code == 200
    assert student.get("/api/v1/teacher", headers=app_).status_code == 403
    # another value of the header, or somebody else's login, opens nothing
    assert student.post("/api/v1/auth/session", headers={**app_, "X-Masark-Side": "admin"}).json()["onboarding_completed"] is True
    assert student.get("/api/v1/teacher", headers={"Authorization": "Bearer u2", "X-Masark-Side": "staff"}).status_code == 403


def test_deleting_one_side_keeps_the_other(student, monkeypatch):
    from firebase_admin import auth as fb
    from app.core import security
    from app.main import app
    from app.services import firestore_service as real
    app.dependency_overrides.pop(security.get_current_user, None)
    monkeypatch.setattr(security, "_verify_cached", lambda token: {"uid": token, "email": "a@b.c"})
    gone = []
    monkeypatch.setattr(fb, "delete_user", gone.append)
    monkeypatch.setattr(real, "delete_user_data", lambda uid: student.fake.users.pop(uid, None))
    for m in ("community", "moderation", "points"):
        mod = __import__(f"app.services.{m}", fromlist=["x"])
        for fn in ("erase_user", "erase"):
            if hasattr(mod, fn):
                monkeypatch.setattr(mod, fn, lambda *a: None)
    app_, dash = {"Authorization": "Bearer u1"}, {"Authorization": "Bearer u1", "X-Masark-Side": "staff"}
    student.post("/api/v1/auth/session", headers=dash)
    student.post("/api/v1/me/role", json={"role": "teacher", "full_name": "Mr Ahmed"}, headers=dash)
    assert student.delete("/api/v1/users/me", headers=dash).status_code == 200
    assert "u1" in student.fake.users and "u1~staff" not in student.fake.users and gone == []
    student.post("/api/v1/auth/session", headers=dash)  # opened again, never set up: does not keep the login alive
    assert student.delete("/api/v1/users/me", headers=app_).status_code == 200
    assert "u1" not in student.fake.users and "u1~staff" not in student.fake.users and gone == ["u1"]


def test_a_viewer_who_changed_role_loses_access(student):
    c = code(student)
    viewer(student, "p1", "parent")
    student.post("/api/v1/links", json={"code": c})
    student.fake.users["p1"]["role"] = "student"
    assert seen(student) == set()


def test_deleting_an_account_removes_links_and_codes(student):
    c = code(student)
    viewer(student, "p1", "parent")
    student.post("/api/v1/links", json={"code": c})
    code(student)
    access.erase("u1")
    assert store.list("links") == [] and store.list("link_codes") == []
