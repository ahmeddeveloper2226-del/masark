"""Phase 1: homework statuses, marked papers, voice answers, training + re-checks, plans that adapt."""
import io
import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from app.core.exceptions import AIServiceError
from app.services import academic, groq_service, papers, speech, training, vision
from app.services.docstore import now_utc, store
from app.services.planner import adaptive
from tests.test_academic import OHM
from tests.test_api_v2 import TODAY, add_physics, api  # noqa: F401
from tests.test_learning_community import as_user, world  # noqa: F401

NEWTON = "physics.mechanics.newton_laws"


@pytest.fixture
def help_(world, monkeypatch):  # noqa: F811
    from app.api.routes import study_help
    from app.services import firestore_service as real
    monkeypatch.setattr(real, "list_lecture_quizzes", lambda uid: [])
    monkeypatch.setattr(study_help, "today_in_tz", lambda tz=None, now=None: world.state["today"])
    monkeypatch.setattr(papers, "start", lambda uid, pid: papers._read(uid, pid))  # no background thread
    monkeypatch.setattr(papers, "_tell", lambda uid: None)
    return world


def lecture(api, eid, d="2026-11-30", **kw):  # noqa: F811
    return api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": d, **kw}).json()


def patch(api, eid, lid, **kw):  # noqa: F811
    r = api.patch(f"/api/v1/subjects/{eid}/lectures/{lid}", json=kw)
    assert r.status_code == 200, r.text
    return r.json()


# ----------------------------------------------------------------------------- homework
def test_homework_status_follows_homework_done(help_):
    eid = add_physics(help_)
    l = lecture(help_, eid)
    assert l["homework_status"] == "todo"
    assert patch(help_, eid, l["id"], homework_status="stuck")["homework_status"] == "stuck"
    done = patch(help_, eid, l["id"], homework_status="done")
    assert done["homework_done"] and done["homework_status"] == "done"
    # the old tick still works, and an old "stuck" does not come back
    undone = patch(help_, eid, l["id"], homework_done=False)
    assert undone["homework_status"] == "todo" and not undone["homework_done"]


def test_homework_list_puts_late_first(help_):
    eid = add_physics(help_)
    old, new = lecture(help_, eid, "2026-11-23"), lecture(help_, eid, "2026-11-30")
    patch(help_, eid, new["id"], homework_status="stuck")
    out = help_.get("/api/v1/students/me/homework").json()
    assert [i["lecture_id"] for i in out["open"]] == [old["id"], new["id"]]
    assert out["open"][0]["late"] and out["counts"]["late"] >= 1 and out["counts"]["stuck"] == 1


# ----------------------------------------------------------------------------- reading a paper
PAGE = """number | question | answer | marks | max | note
1 | Define velocity | rate of change of displacement | 2 | 2 | -
2 | F = 20 N, m = 4 kg, find a | a = F × m = 80 | ١ | ٤ | a = F/m = 5
3 | Find |x| + 1 | a | b | ? | 3 | -
4 | Why do passengers move forward? | - | 0 | 3 | inertia
TOTAL | 9 | 16"""


def test_a_page_is_parsed_without_guessing():
    rows, total = vision.parse(PAGE)
    assert total == (9, 16) and [r["number"] for r in rows] == ["1", "2", "3", "4"]
    assert rows[1]["marks"] == 1 and rows[1]["max_marks"] == 4 and rows[1]["note"] == "a = F/m = 5"
    assert rows[2]["answer"] == "a | b" and rows[2]["marks"] is None  # unreadable stays empty
    assert rows[3]["answer"] == ""
    assert vision.parse("1 | q | a | 9 | 4 | -")[0][0]["marks"] is None  # impossible mark
    assert vision.parse("UNREADABLE") == ([], None)


def test_ticks_and_crosses_are_marks():
    rows, _ = vision.parse("""1 | Weight of 6 kg? | 0.6 N | CROSS | ? | ? | 60 N
2 | Unit of force? | newton | TICK | ? | ? | -
3 | Find a | a = 5 | TICK | ? | 3 | -
4 | Why? | because | HALF | ? | 2 | -
5 | Find v | v = 8 | NONE | ? | ? | -
6 | Find p | p = 14 | CROSS | 2 | 2 | -
7 | Find W | W = 3 | CROSS | 1 | 4 | -
8 | Find T | x | y | CROSS | ? | ? | T = 2""")
    assert [(r["marks"], r["max_marks"]) for r in rows] == [
        (0, 1), (1, 1), (3, 3), (None, 2),   # a half mark and no sign at all are left to a person
        (None, None), (None, 2),             # a cross next to full marks does not add up: a person looks
        (1, 4), (0, 1)]
    assert rows[7]["answer"] == "x | y" and rows[0]["note"] == "60 N"


def test_the_teachers_correction_is_never_the_students_answer():
    rows, _ = vision.parse("1 | Capital of Egypt? | Cairo | CROSS | ? | ? | Cairo")
    assert rows[0]["answer"] == "" and rows[0]["marks"] == 0
    # a notebook without printed questions: what was written is the answer
    rows, _ = vision.parse("1 | log 100 = 2 | - | TICK | ? | ? | -\n2 | 7 x 8 = 54 | - | CROSS | ? | ? | 56")
    assert [r["answer"] for r in rows] == ["log 100 = 2", "7 x 8 = 54"]


def test_a_total_on_top_says_what_a_tick_is_worth():
    def page(signs):
        return vision.parse("\n".join(f"{i} | q{i} | a | {s} | ? | ? | -" for i, s in enumerate(signs)))[0]
    rows = page(["TICK", "CROSS", "TICK", "TICK", "CROSS"])
    vision.share_total(rows, 6, 10)
    assert [(r["marks"], r["max_marks"]) for r in rows] == [(2, 2), (0, 2), (2, 2), (2, 2), (0, 2)]
    rows = page(["TICK", "CROSS"])
    vision.share_total(rows, 7, 10)  # does not add up: left alone
    assert [r["max_marks"] for r in rows] == [1, 1]


def test_a_long_page_is_read_in_parts(monkeypatch):
    parts = iter([("1 | a | x | 1 | 1 | -\n2 | b | y | 1 | 2 | -\n3 | c | cut o", False),
                  ("3 | c | z | 0 | 2 | -\nTOTAL | 2 | 5", True)])
    asked = []
    monkeypatch.setattr(vision, "_ask", lambda img, after: asked.append(after) or next(parts))
    rows, total = vision.read_page(jpg())
    assert [r["number"] for r in rows] == ["1", "2", "3"] and rows[2]["answer"] == "z" and total == (2, 5)
    assert asked[0] == "" and "question 2" in asked[1]


def jpg(size=(800, 1000)):
    from PIL import Image
    b = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6  # photographed sideways
    Image.new("RGB", size, "white").save(b, "JPEG", exif=exif)
    return b.getvalue()


def test_photos_are_turned_upright_and_cleaned():
    from PIL import Image
    out = Image.open(io.BytesIO(vision.prepare(jpg((3000, 2000)))))
    assert out.size[1] > out.size[0] and max(out.size) <= vision.MAX_SIDE and not out.getexif()
    with pytest.raises(Exception):
        vision.prepare(b"not a photo")


@pytest.fixture
def reads(monkeypatch):
    monkeypatch.setattr(vision, "_ask", lambda img, after: (PAGE, True))
    reply = {"items": [{"n": 0, "topic": OHM, "mistake": "concept", "why": "x"}, {"n": 1, "topic": "made.up.topic", "mistake": "concept", "why": "F = ma"},
                       {"n": 99, "topic": OHM}]}
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: (json.dumps(reply), "m"))


def send(api, eid, **kw):  # noqa: F811
    return api.post("/api/v1/papers", files=[("photos", ("p.jpg", jpg(), "image/jpeg"))],
                    data={"enrollment_id": eid, "title": "Unit test", **kw})


def checked(paper, **over):
    return {"items": [{"key": i["key"], "question": i["question"], "answer": i["answer"],
                       "marks": i["marks"] if i["marks"] is not None else 2, "max_marks": i["max_marks"],
                       "topic_ids": [t["id"] for t in i["topics"]], **over} for i in paper["items"]]}


def test_a_paper_counts_only_after_a_person_checked_it(help_, reads):
    eid = add_physics(help_)
    r = send(help_, eid)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["status"] == "review" and p["count"] == 4 and (p["marks"], p["max_marks"]) == (3, 9)  # one mark is missing: not counted
    assert p["read_total"] == 9 and p["items"][0]["topics"][0]["id"] == OHM
    assert p["items"][0]["mistake"] is None            # full marks: no mistake, whatever the AI says
    assert all(t["id"] != "made.up.topic" for i in p["items"] for t in i["topics"])
    assert store.list("users/u1/assessments") == []    # nothing recorded yet

    url = f"/api/v1/students/me/papers/{p['id']}"
    bad = checked(p)
    bad["items"][0]["marks"] = 5
    assert help_.put(url, json=bad).status_code == 422
    done = help_.put(url, json=checked(p)).json()
    assert done["status"] == "confirmed" and (done["marks"], done["max_marks"]) == (5, 12)
    a = store.get(f"users/u1/assessments/paper-{p['id']}")
    assert a["source"] == "student_upload" and a["verified"] == "student" and a["marks"] == 5
    # checking it again corrects the result instead of adding a second one
    help_.put(url, json=checked(p, marks=0))
    assert store.get(f"users/u1/assessments/paper-{p['id']}")["marks"] == 0
    assert len(store.list("users/u1/assessments")) == 1

    assert help_.get(url + "/photos/0").headers["content-type"] == "image/jpeg"
    assert help_.get(url + "/photos/1").status_code == 404
    assert help_.delete(f"/api/v1/papers/{p['id']}").status_code == 200
    assert store.list("users/u1/assessments") == [] and not papers.photo(p["id"], 0).exists()


def test_marks_are_optional(help_, reads):
    eid = add_physics(help_)
    l = lecture(help_, eid)
    p = send(help_, eid, kind="homework", lecture_id=l["id"]).json()
    url, aid = f"/api/v1/students/me/papers/{p['id']}", f"users/u1/assessments/paper-{p['id']}"
    as_read = checked(p)
    for mine, read in zip(as_read["items"], p["items"]):
        mine["marks"] = read["marks"]                       # saved just as it was read: question 3 has no mark
    done = help_.put(url, json=as_read)
    assert done.status_code == 200 and (done.json()["marks"], done.json()["max_marks"], done.json()["count"]) == (3, 9, 4)
    a = store.get(aid)                                      # only what has a mark says something about the student
    assert a["count"] == 3 and a["score"] == round(3 / 9, 3) and all(i["marks"] is not None for i in a["items"])
    none = checked(p, marks=None, max_marks=None)
    none["items"][0]["marks"] = 2                           # 2 out of nothing is no mark
    done = help_.put(url, json=none).json()
    assert done["status"] == "confirmed" and done["marks"] is None and store.get(aid) is None
    assert store.list("users/u1/topic_states") == []
    hw = help_.get("/api/v1/students/me/homework").json()["done"][0]
    assert hw["status"] == "done" and hw["score"] is None   # finished, just not marked
    for i, mine in enumerate(none["items"]):
        mine["marks"] = i % 2                               # right or wrong, without a maximum: out of 1
    done = help_.put(url, json=none).json()
    assert [(i["marks"], i["max_marks"]) for i in done["items"]] == [(0, 1), (1, 1), (0, 1), (1, 1)]
    assert (done["marks"], done["max_marks"]) == (2, 4) and store.get(aid)["score"] == 0.5


def test_marked_homework_gives_the_lecture_its_score(help_, reads):
    eid = add_physics(help_)
    l = lecture(help_, eid)
    p = send(help_, eid, kind="homework", lecture_id=l["id"]).json()
    help_.put(f"/api/v1/students/me/papers/{p['id']}", json=checked(p))
    item = help_.get("/api/v1/students/me/homework").json()["done"][0]
    assert item["status"] == "checked" and item["score"] == round(5 / 12, 3)


def test_papers_connect_to_a_lecture_or_stay_alone(help_, reads):
    eid = add_physics(help_)
    a, b = lecture(help_, eid), lecture(help_, eid, "2026-12-01")
    exam = send(help_, eid, lecture_id=a["id"]).json()          # an exam can belong to a lecture too
    assert exam["lecture_id"] == a["id"] and exam["lecture_title"]
    hw = send(help_, eid, kind="homework").json()               # and a homework to none
    assert hw["lecture_id"] is None
    help_.put(f"/api/v1/students/me/papers/{hw['id']}", json=checked(hw))

    def marked():
        return {i["lecture_id"]: i["score"] for i in help_.get("/api/v1/students/me/homework").json()["done"]}
    assert marked() == {}
    url, half = f"/api/v1/papers/{hw['id']}", round(5 / 12, 3)
    assert help_.patch(url, json={"lecture_id": a["id"]}).json()["lecture_id"] == a["id"]
    assert marked() == {a["id"]: half}
    help_.patch(url, json={"lecture_id": b["id"]})
    assert marked() == {a["id"]: None, b["id"]: half}           # the mark moved, "done" stayed
    assert store.get(f"users/u1/assessments/paper-{hw['id']}")["lecture_id"] == b["id"]
    help_.patch(url, json={"lecture_id": None})
    assert marked()[b["id"]] is None
    assert help_.patch(url, json={"lecture_id": "nope"}).status_code == 404
    help_.patch(url, json={"lecture_id": a["id"]})
    help_.delete(url)
    assert marked()[a["id"]] is None


# ----------------------------------------------------------------------------- detailed explanations
@pytest.fixture
def teacher_ai(monkeypatch):
    from app.services import teaching
    boards, talks = [], []

    def board(**kw):
        boards.append(kw)
        return {"answer": kw["question"]["student_answer"]}

    def teach(b, **kw):
        talks.append(kw)
        return {"wrong": f"{kw['lang']}: {b['answer']}", "idea": "`F = m a`", "how": [], "steps": ["s"], "answer": "5", "remember": "r"}, len(talks) != 1
    monkeypatch.setattr(teaching, "make_board", board)
    monkeypatch.setattr(teaching, "teach", teach)
    return boards, talks


def test_lost_questions_are_explained_in_the_chosen_language(help_, reads, teacher_ai):
    boards, talks = teacher_ai
    p = send(help_, add_physics(help_)).json()
    assert [b["question"]["question"] for b in boards] == [p["items"][1]["question"], p["items"][3]["question"]]
    assert len(boards[0]["paper"]) == len(p["items"])                                          # the whole paper is there to look in
    url = f"/api/v1/papers/{p['id']}/explain"
    one = {"key": p["items"][1]["key"], "lang": "en"}
    assert help_.post(url, json=one).json()["idea"] == "`F = m a`" and len(talks) == 2          # it was ready
    assert help_.post(url, json={**one, "lang": "ar"}).json()["wrong"].startswith("ar")
    assert len(talks) == 3 and len(boards) == 2                                                # solved once, talked through again
    assert help_.get(f"/api/v1/students/me/papers/{p['id']}").json()["explain_lang"] == "ar"   # remembered
    help_.post(url, json={**one, "lang": "ar"})
    assert len(talks) == 3
    help_.post(url, json={**one, "lang": "ar_pure"})
    assert [b["language"] for b in boards] == ["English", "English", "Arabic"]
    fixed = checked(p)
    fixed["items"][1]["answer"] = "a = 7"                        # the reading was corrected: explained afresh
    help_.put(f"/api/v1/students/me/papers/{p['id']}", json=fixed)
    assert "a = 7" in help_.post(url, json={**one, "lang": "ar"}).json()["wrong"] and len(boards) == 4
    assert help_.post(url, json={"key": "zz", "lang": "ar"}).status_code == 404
    as_user(help_, "u2")
    assert help_.post(url, json=one).status_code == 404
    as_user(help_, "u1")
    help_.delete(f"/api/v1/papers/{p['id']}")
    assert store.list("users/u1/paper_notes") == []


def test_a_stand_in_explanation_is_written_again_later(help_, reads, teacher_ai):
    from datetime import timedelta

    from app.core.exceptions import AIServiceError
    from app.services import teaching
    p = send(help_, add_physics(help_)).json()
    key = p["items"][1]["key"]
    ask = lambda: help_.post(f"/api/v1/papers/{p['id']}/explain", json={"key": key, "lang": "en"})  # noqa: E731
    path = f"users/u1/paper_notes/{p['id']}-{key}-en"
    assert ask().status_code == 200 and len(teacher_ai[1]) == 2          # fresh: good enough for now
    store.set(path, {"at": store.get(path)["at"] - timedelta(hours=1)}, merge=True)
    teach = teaching.teach
    teaching.teach = lambda *a, **k: (_ for _ in ()).throw(AIServiceError("busy"))
    assert ask().json()["steps"] == ["s"]                                # no better one to be had: the first one stays
    teaching.teach = teach
    ask()
    assert len(teacher_ai[1]) == 3 and store.get(path)["best"]
    ask()
    assert len(teacher_ai[1]) == 3


def link(api, viewer, role, scopes=("progress", "results")):  # noqa: F811
    as_user(api, "u1")
    api.fake.users["u1"]["onboarding_completed"] = True
    code = api.post("/api/v1/me/access/code", json={"role": role, "scopes": list(scopes)}).json()["code"]
    as_user(api, viewer)
    api.fake.users[viewer]["role"] = role
    assert api.post("/api/v1/links", json={"code": code}).status_code == 201


def test_only_a_linked_teacher_sees_and_confirms_papers(help_, reads):
    eid = add_physics(help_)
    p = send(help_, eid).json()
    url = f"/api/v1/students/u1/papers/{p['id']}"
    as_user(help_, "stranger")
    assert help_.get(url).status_code == 404 and help_.get(url + "/photos/0").status_code == 404
    link(help_, "mum", "parent")
    assert help_.get(url).status_code == 404 and help_.get(url + "/photos/0").status_code == 404
    assert help_.put(url, json=checked(p)).status_code == 404
    link(help_, "mr", "teacher")
    assert help_.get(url + "/photos/0").status_code == 200
    assert help_.put(url, json=checked(p)).json()["verified"] == "teacher"
    assert store.get(f"users/u1/assessments/paper-{p['id']}")["verified"] == "teacher"
    as_user(help_, "u1")  # the student can no longer change it, and removing the photos keeps the result
    assert help_.put(f"/api/v1/students/me/papers/{p['id']}", json=checked(p)).status_code == 409
    help_.delete(f"/api/v1/papers/{p['id']}")
    assert store.get(f"users/u1/assessments/paper-{p['id']}") is not None


def test_a_failed_reading_says_why_and_can_be_retried(help_, monkeypatch):
    eid = add_physics(help_)
    def busy(*a):
        e = AIServiceError("x"); e.kind = "transient"; raise e  # noqa: E702
    monkeypatch.setattr(vision, "_ask", busy)
    p = send(help_, eid).json()
    assert p["status"] == "failed" and p["error"] == "busy"
    monkeypatch.setattr(vision, "_ask", lambda *a: ("UNREADABLE", True))
    assert help_.post(f"/api/v1/papers/{p['id']}/retry").json()["error"] == "unreadable"


def test_a_paper_waits_for_the_ai_limit_and_is_read_by_itself(help_, monkeypatch):
    from app.services.docstore import now_utc
    eid = add_physics(help_)
    room, asked = [1], []

    def ask(*a):
        if not room[0]:
            e = AIServiceError("x"); e.kind = "limit"; raise e  # noqa: E702
        room[0] -= 1
        asked.append(1)
        return f"{len(asked)} | q{len(asked)} | a | TICK | ? | ? | -", True
    monkeypatch.setattr(vision, "_ask", ask)
    two = [("photos", (f"{i}.jpg", jpg(), "image/jpeg")) for i in range(2)]
    p = help_.post("/api/v1/papers", files=two, data={"enrollment_id": eid}).json()
    url = f"/api/v1/students/me/papers/{p['id']}"
    assert p["status"] == "reading" and p["waiting"]                    # one page was read, then the limit came
    store.set(f"users/u1/papers/{p['id']}", {"updated_at": now_utc() - timedelta(hours=2)}, merge=True)
    papers.tick()
    assert help_.get(url).json()["waiting"]                             # still no room, and not given up
    room[0] = 1
    papers.tick()
    done = help_.get(url).json()
    assert done["status"] == "review" and not done["waiting"] and len(asked) == 2  # the first page was not read again
    assert [(i["page"], i["marks"]) for i in done["items"]] == [(0, 1), (1, 1)] and store.list("paper_queue") == []

    p = help_.post("/api/v1/papers", files=two, data={"enrollment_id": eid}).json()
    store.set(f"paper_queue/{p['id']}", {"at": now_utc() - timedelta(hours=40)}, merge=True)
    papers.tick()
    assert help_.get(f"/api/v1/students/me/papers/{p['id']}").json()["error"] == "busy" and store.list("paper_queue") == []
    p = help_.post("/api/v1/papers", files=two, data={"enrollment_id": eid}).json()
    help_.delete(f"/api/v1/papers/{p['id']}")
    papers.tick()
    assert store.list("paper_queue") == [] and len(store.list("users/u1/papers")) == 2


def test_marks_are_shown_before_the_explanations_and_a_deleted_paper_stays_deleted(help_, reads, monkeypatch):
    eid, seen = add_physics(help_), []

    def slow(uid, pid, paper, items):
        seen.append(store.get(f"users/{uid}/papers/{pid}")["status"])
        papers.delete(uid, pid)                                         # the student does not want it after all
    monkeypatch.setattr(papers, "_prepare_explanations", slow)
    monkeypatch.setattr(papers, "get", lambda uid, pid, real=papers.get: store.get(f"users/{uid}/papers/{pid}") or {"id": pid, "status": "gone"})
    send(help_, eid)
    assert seen == ["review"] and store.list("users/u1/papers") == []


def test_wrong_answers_are_trained_even_when_the_topic_is_fine(help_, monkeypatch):
    """4 of 6 right is 67%: not a weak topic, but the student still got two questions wrong."""
    from app.services import academic, training
    uid, now = "u1", now_utc()
    meta = {"kind": "homework", "source": "student_upload", "subject_slug": "physics", "title": "hw", "topic_ids": [OHM], "at": now}
    marks = [1, 0, 1, 0, 1, 1]
    academic.record(uid, meta, [{"question": f"q{i}", "marks": m, "max_marks": 1, "topic_ids": [OHM]} for i, m in enumerate(marks)], "paper-x")
    assert store.get(f"users/{uid}/topic_states/{OHM}")["status"] == "ok"
    weak = help_.get("/api/v1/training").json()["weak"]
    assert [(t["topic_id"], t["missed"]) for t in weak] == [(OHM, 2)]
    # trained on it: it leaves the list, and a new mistake brings it back
    store.set(f"users/{uid}/training/t1", {"status": "done", "kind": "training", "topic_id": OHM, "topic_name": "x", "subject_slug": "physics",
                                           "subject_name": "Physics", "questions": [], "results": [], "created_at": now_utc(), "finished_at": now_utc()})
    assert help_.get("/api/v1/training").json()["weak"] == []
    academic.record(uid, meta, [{"question": "new", "marks": 0, "max_marks": 1, "topic_ids": [OHM]}], "paper-y")
    assert [t["topic_id"] for t in help_.get("/api/v1/training").json()["weak"]] == [OHM]
    assert training.academic.missed_by_topic("nobody") == {}


def test_a_question_without_a_topic_gets_the_topic_of_its_paper():
    items = [{"topic_ids": ["a"]}, {"topic_ids": []}, {"topic_ids": ["a"]}, {"topic_ids": ["b"]}]
    papers._share_topic(items)
    assert items[1]["topic_ids"] == ["a"] and items[3]["topic_ids"] == ["b"]
    mixed = [{"topic_ids": ["a"]}, {"topic_ids": []}, {"topic_ids": ["b"]}, {"topic_ids": ["c"]}]
    papers._share_topic(mixed)
    assert mixed[1]["topic_ids"] == []                       # no main topic: not guessed


def test_the_short_reason_does_not_give_the_answer_away():
    assert papers._no_result("الـ distance في الثانية السادسة لازم تتحسب من 5 ل 6، النتيجة 6 مش 1") == "الـ distance في الثانية السادسة لازم تتحسب من 5 ل 6"
    assert papers._no_result("You forgot the constant, so the result is 4.") == "You forgot the constant."
    assert papers._no_result("ضربت بدل ما تقسم.") == "ضربت بدل ما تقسم."


def test_paper_limits(help_, reads, monkeypatch):
    from app.core.rate_limit import limiter
    monkeypatch.setattr(limiter, "enabled", False)  # the per-minute guard is not what is tested here
    eid = add_physics(help_)
    assert send(help_, eid, at=(TODAY + timedelta(days=2)).isoformat()).status_code == 422
    sent = [send(help_, eid) for _ in range(11)]
    assert [r.status_code for r in sent] == [201] * 10 + [409]
    # deleting gives the place back...
    assert help_.delete(f"/api/v1/papers/{sent[0].json()['id']}").status_code == 200
    assert send(help_, eid).status_code == 201 and send(help_, eid).status_code == 409
    # ...but reading is not endless: the AI plan is shared
    for _ in range(9):
        pid = help_.get("/api/v1/students/me/papers").json()[0]["id"]
        help_.delete(f"/api/v1/papers/{pid}")
        assert send(help_, eid).status_code == 201
    pid = help_.get("/api/v1/students/me/papers").json()[0]["id"]
    help_.delete(f"/api/v1/papers/{pid}")
    assert send(help_, eid).status_code == 409


def test_a_paper_that_could_not_be_read_takes_no_place(help_, monkeypatch):
    eid = add_physics(help_)
    monkeypatch.setattr(vision, "_ask", lambda *a: ("UNREADABLE", True))
    p = send(help_, eid).json()
    day = lambda: next(d["kept"] for d in store.list("users/u1/paper_days"))  # noqa: E731
    assert p["status"] == "failed" and day() == 0
    help_.post(f"/api/v1/papers/{p['id']}/retry")
    assert day() == 0
    help_.delete(f"/api/v1/papers/{p['id']}")
    assert day() == 0


def test_a_paper_is_not_stuck_after_a_restart(help_, reads):
    from app.services.docstore import now_utc
    store.set("users/u1/papers/p1", {"status": "reading", "pages": 1, "subject_slug": "physics",
                                     "updated_at": now_utc() - timedelta(minutes=5), "created_at": now_utc()})
    assert help_.get("/api/v1/students/me/papers").json()[0]["status"] == "failed"


# ----------------------------------------------------------------------------- voice
def test_speech_drops_invented_words_from_silence(help_, monkeypatch):
    seen = {}

    def create(**kw):
        seen.update(kw)
        return SimpleNamespace(text="x", segments=[{"text": " القوة تساوي", "no_speech_prob": 0.1},
                                                   {"text": "شكرا للمشاهدة", "no_speech_prob": 0.9}])
    fake = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create)))
    monkeypatch.setattr(groq_service, "_get_client", lambda: fake)
    r = help_.post("/api/v1/speech", files={"file": ("a.m4a", b"123", "audio/mp4")}, data={"language": "ar", "hint": "Physics"})
    assert r.json() == {"text": "القوة تساوي"} and seen["language"] == "ar" and seen["prompt"] == "Physics"
    assert help_.post("/api/v1/speech", files={"file": ("a.exe", b"123")}).status_code == 415
    with pytest.raises(Exception):
        speech.transcribe(b"", "a.m4a")


# ----------------------------------------------------------------------------- training
def weaken(topic=OHM, uid="u1", at="2026-11-20"):
    academic.record(uid, {"kind": "exam", "source": "teacher", "verified": "teacher", "title": "Exam", "subject_slug": "physics",
                          "at": at}, [{"question": f"{topic}{i}", "marks": 0, "max_marks": 2, "topic_ids": [topic]} for i in range(2)],
                    f"exam-{topic}")


@pytest.fixture
def coach(monkeypatch):
    """The AI: writes sessions, and grades every answer with state["verdict"]."""
    st = {"verdict": "correct", "prompts": []}

    def complete(prompt, **kw):
        st["prompts"].append(prompt)
        if prompt.startswith("Grade"):
            return json.dumps({"verdict": st["verdict"], "mistake": "unit", "feedback": "fb"}), "m"
        n = len(st["prompts"])
        return json.dumps({"lesson": "V = IR", "questions": [{"q": f"Q{n}-{i}", "answer": "SECRET", "hint": "h"} for i in range(4)]}), "m"
    monkeypatch.setattr(groq_service, "complete", complete)
    return st


def run(api, kind="training"):  # noqa: F811
    r = api.post("/api/v1/training", json={"topic_id": OHM, "kind": kind})
    assert r.status_code == 201, r.text
    s = r.json()
    seen = []
    for i in range(s["total"]):
        a = api.post(f"/api/v1/training/{s['id']}/answer", json={"index": i, "answer": "my answer", "spoken": i == 0})
        assert a.status_code == 200, a.text
        seen.append(a.json())
    return s, seen


def test_weakness_to_proof(help_, coach):
    """weak -> training -> re-check days later -> a second re-check -> resolved."""
    weaken()
    ag = help_.get("/api/v1/training").json()
    assert [t["topic_id"] for t in ag["weak"]] == [OHM] and ag["rechecks"] == []
    assert help_.post("/api/v1/training", json={"topic_id": OHM, "kind": "recheck"}).status_code == 409  # not due

    s, seen = run(help_)
    assert s["lesson"] and "SECRET" not in json.dumps(s)          # model answers stay on the server
    assert seen[0]["questions"][0]["model_answer"] == "SECRET" and seen[0]["questions"][1]["model_answer"] is None
    end = seen[-1]
    assert end["status"] == "done" and end["score"] == 1 and end["recheck_on"] == (TODAY + timedelta(days=2)).isoformat()
    assert end["after"] == "improving"                            # training alone never proves it is fixed
    assert store.get(f"users/u1/assessments/train-{s['id']}")["items"][0]["spoken"] is True

    ag = help_.get("/api/v1/training").json()
    assert ag["weak"] == [] and ag["rechecks"][0]["ready"] is False
    help_.state["today"] = TODAY + timedelta(days=2)
    r, seen = run(help_, "recheck")
    assert r["lesson"] == "" and r["questions"][0]["hint"] == ""
    assert seen[0]["questions"][0]["verdict"] is None             # no help until the end
    assert seen[-1]["questions"][0]["verdict"] == "correct" and seen[-1]["after"] == "resolved"
    assert help_.get("/api/v1/training").json()["rechecks"] == []
    help_.state["today"] = TODAY


def test_a_perfect_training_is_not_proof():
    def ev(kind, score, day, n=4):
        return [{"aid": f"{kind}{day}", "s": score, "w": 1.0, "at": f"2026-12-{day:02d}T10:00:00+00:00", "kind": kind} for _ in range(n)]
    trained = ev("exam", 0.4, 1) + ev("training", 1, 2) + ev("training", 1, 3) + ev("practice", 1, 4)
    assert academic.compute_state(trained)["status"] == "improving"
    assert academic.compute_state(trained + ev("reassessment", 1, 6))["status"] == "resolved"
    assert academic.compute_state(ev("exam", 1, 1) + ev("training", 1, 2))["status"] == "strong"  # and it takes nothing away


def test_a_paper_from_today_is_older_than_the_training_after_it(help_, coach):
    from app.services.docstore import now_utc
    weaken(at=now_utc().date() + timedelta(days=1))  # noon of the date is still ahead
    assert store.get(f"users/u1/assessments/exam-{OHM}")["at"] <= now_utc().isoformat()
    _, seen = run(help_)
    assert seen[-1]["after"] == "improving" and seen[-1]["recheck_on"]


def test_failing_the_recheck_brings_training_back(help_, coach):
    weaken()
    run(help_)
    help_.state["today"] = TODAY + timedelta(days=2)
    coach["verdict"] = "wrong"
    _, seen = run(help_, "recheck")
    assert seen[-1]["after"] in academic.OPEN and seen[-1]["recheck_on"] is None
    assert [t["topic_id"] for t in help_.get("/api/v1/training").json()["weak"]] == [OHM]
    help_.state["today"] = TODAY


def test_session_details(help_, coach):
    weaken()
    body = {"topic_id": OHM}
    s = help_.post("/api/v1/training", json=body).json()
    assert help_.post("/api/v1/training", json=body).json()["id"] == s["id"]  # carries on, no second session
    assert f"{OHM}0" in coach["prompts"][0]                                    # built from their own mistakes
    url = f"/api/v1/training/{s['id']}/answer"
    n = len(coach["prompts"])
    r = help_.post(url, json={"index": 0, "answer": "مش عارف"}).json()
    assert r["questions"][0]["verdict"] == "wrong" and r["questions"][0]["mistake"] == "blank" and len(coach["prompts"]) == n
    assert help_.post(url, json={"index": 0, "answer": "again"}).json()["answered"] == 1  # sent twice: graded once
    as_user(help_, "u2")
    assert help_.post(url, json={"index": 1, "answer": "x"}).status_code == 404


def test_a_broken_ai_answer_changes_nothing(help_, coach, monkeypatch):
    weaken()
    s = help_.post("/api/v1/training", json={"topic_id": OHM}).json()
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: ("no json", "m"))
    assert help_.post(f"/api/v1/training/{s['id']}/answer", json={"index": 0, "answer": "x"}).status_code == 503
    assert help_.get(f"/api/v1/training/{s['id']}").json()["answered"] == 0


# ----------------------------------------------------------------------------- the plan adapts
def test_plan_gets_training_and_ticks_it(help_, coach):
    eid = add_physics(help_)
    lecture(help_, eid)
    assert help_.post("/api/v1/study-plan/generate", json={"training": True}).status_code == 200
    assert help_.get("/api/v1/study-plan/changes").json() == {"new_weaknesses": 0}
    weaken()
    assert help_.get("/api/v1/study-plan/changes").json() == {"new_weaknesses": 1}
    old_app = help_.post("/api/v1/study-plan/generate", json={"force": True}).json()
    assert {t["kind"] for t in old_app["tasks"]} <= {"watch", "homework"}
    plan = help_.post("/api/v1/study-plan/generate", json={"force": True, "training": True}).json()
    mine = [t for t in plan["tasks"] if t["kind"] == "training"]
    assert len(mine) == 1 and mine[0]["topic_id"] == OHM and mine[0]["reason"] == "weak" and mine[0]["estimated_minutes"] == 20
    assert help_.get("/api/v1/study-plan/changes").json() == {"new_weaknesses": 0}
    run(help_)
    plan = help_.get("/api/v1/study-plan/current").json()
    assert [t["is_done"] for t in plan["tasks"] if t["kind"] == "training"] == [True]


def test_sessions_never_make_lectures_late():
    from app.services.planner import engine
    from app.services.planner.types import PlanInputs, SubjectCtx, WorkItem
    days = [date(2026, 12, 5) + timedelta(days=i) for i in range(4)]
    items = [WorkItem("e", f"l{i}", "physics", "Physics", "", i, "homework", 55, days[0], d) for i, d in enumerate(days)]
    budgets = {d: 60 for d in days}

    def schedule(extra):
        return engine.schedule(PlanInputs(plan_from=days[0], week_end=days[-1], budgets=budgets, items=items,
                                          subjects={"physics": SubjectCtx("physics", "Physics")}, locked_minutes=extra))
    s = [{"topic_id": f"t{i}", "kind": "training", "from": days[0]} for i in range(3)]
    placed, _ = adaptive.fit(s, days, budgets, {}, schedule)
    assert len(placed) == 1                                                       # full week: only the one guaranteed
    budgets = {d: 180 for d in days}
    placed, result = adaptive.fit(s, days, budgets, {}, schedule)
    assert len(placed) == 3 and len({p["day"] for p in placed}) == 3 and not result.unscheduled


def test_exam_subjects_are_trained_first():
    ag = {"weak": [{"topic_id": "a", "subject_slug": "math", "status": "recurring", "estimate": 0.1},
                   {"topic_id": "b", "subject_slug": "physics", "status": "weak", "estimate": 0.5}],
          "rechecks": [{"topic_id": "c", "subject_slug": "math", "due": "2026-12-07"}, {"topic_id": "d", "subject_slug": "math", "due": "2026-12-20"}]}
    out = adaptive.wanted(ag, {"physics": date(2026, 12, 12)}, date(2026, 12, 5), date(2026, 12, 11))
    assert [s["topic_id"] for s in out] == ["c", "b", "a"]


def test_timeline_has_lectures_only_for_who_may_see_progress(help_):
    eid = add_physics(help_)
    l = lecture(help_, eid)
    patch(help_, eid, l["id"], watch_done=True, homework_done=True)
    weaken()
    kinds = {e["type"] for e in help_.get("/api/v1/students/me/timeline").json()}
    assert kinds == {"lecture", "result", "topic"}
    link(help_, "mr", "teacher", ("results",))
    assert {e["type"] for e in help_.get("/api/v1/students/u1/timeline").json()} == {"result", "topic"}


def test_deleting_the_account_deletes_the_photos(help_, reads):
    p = send(help_, add_physics(help_)).json()
    assert papers.photo(p["id"], 0).exists()
    papers.erase("u1")
    assert not papers.photo(p["id"], 0).exists()
