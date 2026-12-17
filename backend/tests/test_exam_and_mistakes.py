"""One place for mistakes, "try one like it", exam mode, photo questions, the second look at a page, error reports, backups."""
import io
import json
import os
import tarfile
from datetime import datetime, timedelta

import pytest

from app.core.exceptions import AIServiceError
from app.services import ai_budget, groq_service, papers, vision, weak_spots
from app.services.docstore import now_utc, store
from tests.test_academic import OHM, add_physics, as_user, world  # noqa: F401
from tests.test_api_v2 import api  # noqa: F401
from tests.test_study_help import checked, help_, jpg, reads, send  # noqa: F401

TODAY_KEY = "users/u1/papers"


@pytest.fixture
def ai(monkeypatch):
    answers, asked = [], []
    before = groq_service.complete  # reading a paper has its own answers (fixture `reads`)

    def complete(prompt, **kw):
        if not answers:
            return before(prompt, **kw)
        asked.append(prompt)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return (a if isinstance(a, str) else json.dumps(a, ensure_ascii=False)), "m"
    monkeypatch.setattr(groq_service, "complete", complete)
    return answers, asked


def grade(verdict, mistake=None):
    return {"verdict": verdict, "mistake": mistake, "feedback": "the result is 42"}


def paper_with_mistakes(api, eid, **kw):  # noqa: F811
    p = send(api, eid, **kw).json()
    return api.put(f"/api/v1/students/me/papers/{p['id']}", json=checked(p, topic_ids=[OHM])).json()


# ----------------------------------------------------------------------------- all mistakes in one place
def test_mistakes_of_a_paper_are_on_the_list_and_follow_it(help_, reads):  # noqa: F811
    eid = add_physics(help_)
    p = paper_with_mistakes(help_, eid, kind="homework")
    lost = [i for i in p["items"] if i["marks"] < i["max_marks"]]
    out = help_.get("/api/v1/weak-spots").json()
    assert {s["question"] for s in out["spots"]} == {i["question"] for i in lost} and len(lost) == 3
    assert out["subjects"][0]["count"] == 3 and out["spots"][0]["work_kind"] == "homework" and out["spots"][0]["enrollment_id"] == eid

    # practised once: saving the paper again does not take that away
    sid = weak_spots.work_id(f"paper-{p['id']}", lost[0]["key"])
    weak_spots.hit("u1", sid)
    url, again = f"/api/v1/students/me/papers/{p['id']}", checked(p)
    again["items"][[i["key"] for i in p["items"]].index(lost[1]["key"])]["marks"] = lost[1]["max_marks"]   # this one was right after all
    help_.put(url, json=again)
    left = weak_spots.list_open("u1")
    assert len(left) == 2 and weak_spots.get("u1", sid)["hits"] == 1
    help_.delete(f"/api/v1/papers/{p['id']}")
    assert weak_spots.list_open("u1") == []


def test_a_paper_mistake_without_a_lecture_can_be_practised(help_, reads, ai, monkeypatch):  # noqa: F811
    from app.api.routes import learning
    monkeypatch.setattr(learning, "lecture_quiz_grade", lambda **kw: ("correct", "good"))
    paper_with_mistakes(help_, add_physics(help_))
    spot = help_.get("/api/v1/weak-spots").json()["spots"][0]
    for hits in (1, 2):
        r = help_.post(f"/api/v1/weak-spots/{spot['id']}/answer", json={"answer": "a = 5"}).json()
        assert r["hits"] == hits
    assert r["resolved"] and len(help_.get("/api/v1/weak-spots").json()["spots"]) == 2
    assert any(a["kind"] == "practice" for a in store.list("users/u1/assessments"))


# ----------------------------------------------------------------------------- try one like it
NEW_Q = {"solution": "...", "q": "F = 30 N, m = 6 kg. Find a.", "answer": "a = F/m = 5 m/s²", "hint": "Which law links F and a?"}


def test_try_one_like_it_right_at_once(help_, reads, ai):  # noqa: F811
    p = paper_with_mistakes(help_, add_physics(help_))
    key = next(i["key"] for i in p["items"] if i["marks"] < i["max_marks"])
    ai[0][:] = [NEW_Q, grade("correct")]
    url = f"/api/v1/papers/{p['id']}/similar"
    q = help_.post(url, json={"key": key}).json()
    assert q["question"] == NEW_Q["q"] and q["hint"] is None and q["solution"] is None and "5 m" not in json.dumps(q)
    assert help_.post(url, json={"key": key}).json()["id"] == q["id"] and len(ai[0]) == 1            # the same one, not a second one
    r = help_.post(f"/api/v1/similar/{q['id']}/answer", json={"answer": "5 m/s²"}).json()
    assert r["done"] and r["verdict"] == "correct" and r["solution"]
    assert weak_spots.get("u1", weak_spots.work_id(f"paper-{p['id']}", key))["hits"] == 1
    ai[0][:] = [{**NEW_Q, "q": "Another one"}]
    assert help_.post(url, json={"key": key}).json()["question"] == "Another one" and NEW_Q["q"][:20] in ai[1][-1]


def test_wrong_gives_a_hint_first_and_never_the_answer(help_, reads, ai):  # noqa: F811
    p = paper_with_mistakes(help_, add_physics(help_))
    key = next(i["key"] for i in p["items"] if i["marks"] < i["max_marks"])
    ai[0][:] = ["no json", NEW_Q, grade("wrong", "concept"), grade("wrong", "concept")]
    q = help_.post(f"/api/v1/papers/{p['id']}/similar", json={"key": key}).json()
    one = help_.post(f"/api/v1/similar/{q['id']}/answer", json={"answer": "180"}).json()
    assert not one["done"] and one["hint"] == NEW_Q["hint"] and one["feedback"] is None and one["solution"] is None
    two = help_.post(f"/api/v1/similar/{q['id']}/answer", json={"answer": "36"}).json()
    assert two["done"] and two["solution"] == "a = F/m = 5 m/s²"
    assert weak_spots.get("u1", weak_spots.work_id(f"paper-{p['id']}", key))["hits"] == 0
    assert help_.post("/api/v1/similar/nope/answer", json={"answer": "x"}).status_code == 404
    as_user(help_, "u2")
    assert help_.post(f"/api/v1/similar/{q['id']}/answer", json={"answer": "x"}).status_code == 404   # somebody else's
    assert help_.post(f"/api/v1/papers/{p['id']}/similar", json={"key": key}).status_code == 404


def test_the_checker_drops_wrong_answers_and_corrects_the_lesson(ai, monkeypatch):
    import importlib

    from app.services import checker
    real = importlib.reload(checker)
    qs = [{"q": "2 + 2?", "answer": "4"}, {"q": "3 + 3?", "answer": "7"}]
    lesson = "المسافة = `r(b) - r(a)` دايما. وبعدين نكمل."
    ai[0][:] = [{"results": [{"n": 0, "mine": "4", "ok": True}, {"n": 1, "mine": "6", "ok": False}],
                 "fixes": [{"find": "المسافة = `r(b) - r(a)` دايما.", "put": "الـ displacement = `r(b) - r(a)`."}, {"find": "not there", "put": "x"}, 5]}]
    good, text = real.check(qs, subject="Math", slug="math", lang="ar", lesson=lesson)
    assert good == qs[:1] and text == "الـ displacement = `r(b) - r(a)`. وبعدين نكمل."
    ai[0][:] = ["no json"]
    assert real.check(qs, subject="Math", slug="math", lang="ar", lesson=lesson) == (qs, lesson)   # nobody to check: as it was
    assert real.with_steps("الناتج 4 م", "`s = t⁴ - 3t²` from 0 to 2 = 16 - 12 = 4", "ar", "math").endswith("\nالناتج 4 م")
    assert real.with_steps("`a = F/m = 5`", "long solution of the question here", "ar", "math") == "`a = F/m = 5`"


# ----------------------------------------------------------------------------- exam mode
def exam_in(api, eid, days):  # noqa: F811
    d = (api.state["today"] + timedelta(days=days)).isoformat()
    assert api.patch(f"/api/v1/subjects/{eid}", json={"exam_date": d}).status_code == 200


def test_exam_mode_opens_two_weeks_before_and_starts_with_the_mistakes(help_, reads, ai):  # noqa: F811
    eid = add_physics(help_)
    assert help_.get("/api/v1/exam-mode").json() == []
    exam_in(help_, eid, 15)
    assert help_.get("/api/v1/exam-mode").json() == []
    exam_in(help_, eid, 10)
    e = help_.get("/api/v1/exam-mode").json()[0]
    assert e["days_left"] == 10 and e["next"] == "mock" and e["mistakes"] == {"left": 0, "fixed": 0}
    paper_with_mistakes(help_, eid)
    e = help_.get("/api/v1/exam-mode").json()[0]
    assert e["next"] == "mistakes" and e["mistakes"]["left"] == 3 and [t["topic_id"] for t in e["topics"]] == [OHM]
    for s in weak_spots.list_open("u1"):
        weak_spots.hit("u1", s["id"])
        weak_spots.hit("u1", s["id"])
    e = help_.get("/api/v1/exam-mode").json()[0]
    assert e["next"] == "topics" and e["mistakes"] == {"left": 0, "fixed": 3}
    exam_in(help_, eid, 1)
    assert help_.get("/api/v1/exam-mode").json()[0]["next"] == "rest"                # the evening before: nothing new


def test_the_mock_exam_shows_nothing_before_its_end(help_, reads, ai):  # noqa: F811
    eid = add_physics(help_)
    url = f"/api/v1/exam-mode/{eid}/mock"
    assert help_.post(url).status_code == 409                                          # nothing studied yet
    paper_with_mistakes(help_, eid)
    half = lambda a: {"questions": [{"topic": OHM if i else "made.up", "q": f"{a}{i}", "answer": f"secret {a}{i}"} for i in range(4)]}  # noqa: E731
    ai[0][:] = [half("a"), half("b")]
    x = help_.post(url).json()
    assert x["kind"] == "mock" and x["total"] == 8 and "secret" not in json.dumps(x)
    assert help_.post(url).json()["id"] == x["id"] and ai[0] == []                    # carries on
    assert help_.get("/api/v1/exam-mode").json() == []                                # no exam date: the mode is closed, the mock is not
    for i in range(8):
        ai[0][:] = [grade("correct" if i < 6 else "wrong", None if i < 6 else "concept")]
        x = help_.post(f"/api/v1/training/{x['id']}/answer", json={"index": i, "answer": "x"}).json()
        if i < 7:
            assert "secret" not in json.dumps(x) and x["questions"][i]["verdict"] is None
    assert x["status"] == "done" and x["score"] == 0.75 and x["recheck_on"] is None and x["questions"][7]["model_answer"] == "secret b3"
    exam_in(help_, eid, 9)
    e = help_.get("/api/v1/exam-mode").json()[0]
    assert e["mock"]["results"][0]["score"] == 0.75 and not e["mock"]["open"]
    ag = help_.get("/api/v1/training").json()
    assert ag["recent"] == [] and ag["open"] == []                                    # it is not a training
    ai[0][:] = [AIServiceError("busy")]
    assert help_.post(url).status_code == 503


# ----------------------------------------------------------------------------- a question by photo
def test_a_photographed_question_goes_into_the_chat(help_, ai, monkeypatch):  # noqa: F811
    from app.services import firestore_service as db
    kept = []
    monkeypatch.setattr(db, "get_subject_qa_history", lambda *a, **k: [], raising=False)
    monkeypatch.setattr(db, "append_subject_qa_message", lambda uid, slug, role, text: kept.append((role, text)), raising=False)
    monkeypatch.setattr(vision, "_ask", lambda img, after, prompt="": ("Find a when F = 20 N, m = 4 kg.\nMY TRY: a = 80", True))
    ai[0][:] = ["What links F and a?"]
    post = lambda: help_.post("/api/v1/ai/photo-question", files={"photo": ("q.jpg", jpg(), "image/jpeg")}, data={"subject_slug": "physics"})  # noqa: E731
    r = post().json()
    assert r["question"].startswith("📷 Find a when") and "My try: a = 80" in r["question"] and r["answer"] == "What links F and a?"
    assert [x[0] for x in kept] == ["user", "model"]
    monkeypatch.setattr(vision, "_ask", lambda *a: ("UNREADABLE", True))
    assert post().status_code == 422
    monkeypatch.setattr(ai_budget, "room_to_talk", lambda: False)                     # homework photos come first
    assert post().status_code == 409 and len(kept) == 2


# ----------------------------------------------------------------------------- the second look
FIRST = "5 | r(5) = ... (a) 5 (b) 15 (c) 33 | (c) 33 | TICK | ? | ? | -\n6 | v = 3t² - 2t then (a) 6t - 2 (b) 3t³ - 2t² + 1 | (b) 3t³ - 2t² + 1 | CROSS | ? | ? | -\n" \
        "7 | State the law | F = ma | TICK | ? | ? | -\n8 | s = ... (a) 0 (b) 1 (c) 6 | (a) 0 | TICK | ? | ? | -"
CLOSE = "5 r(5) = ...\n(a) 3\n(b) 13\n(c) 33\ns = ...\n(a) 0 (b) 1 (c) 6\n6 If v = 3t^2 - 2t then\n(a) 6t - 2\n(b) 3t^2 - 2t + 1\nSolution:"


def test_the_second_look_corrects_the_choices_and_marks_them(help_, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ai_budget, "room_for_a_second_look", lambda: True)
    monkeypatch.setattr(vision, "_ask", lambda img, after="", prompt="": (CLOSE, True) if prompt else (FIRST, True))
    rows, _ = vision.read_page(jpg())
    assert rows[0]["question"] == "r(5) = ... (a) 3 (b) 13 (c) 33" and rows[0]["check"] and rows[0]["answer"] == "(c) 33"
    assert rows[1]["question"].endswith("(a) 6t - 2 (b) 3t² - 2t + 1") and rows[1]["answer"] == "(b) 3t² - 2t + 1"
    assert not rows[2].get("check") and not rows[3].get("check")                      # no choices; read the same twice
    assert [r["marks"] for r in rows] == [1, 0, 1, 1]                                 # marks are never touched
    # the limit is reached between the two: what was read stays
    calls = []

    def limited(img, after="", prompt=""):
        calls.append(prompt)
        if prompt:
            raise AIServiceError("limit")
        return FIRST, True
    monkeypatch.setattr(vision, "_ask", limited)
    assert len(vision.read_page(jpg())[0]) == 4 and len(calls) == 2
    p = send(help_, add_physics(help_)).json()
    assert p["status"] == "review" and p["items"][0]["check"] is False


def test_the_close_up_never_puts_other_choices_in(monkeypatch):
    rows = [{"number": "1", "question": "Find it (a) 12 kg (b) 15 kg (c) 18 kg", "answer": "(a) 12 kg"}]
    monkeypatch.setattr(vision, "_ask", lambda *a: ("(a) red (b) blue (c) green", True))
    vision.look_again(jpg(), rows)
    assert rows[0]["question"] == "Find it (a) 12 kg (b) 15 kg (c) 18 kg" and "check" not in rows[0]


# ----------------------------------------------------------------------------- failures report themselves
def test_error_reports_hold_nothing_about_a_person(world):  # noqa: F811
    from app.services import error_reports as er
    er.save(source="app", where="/papers/abc123def456/retry", kind="FormatException: 'my answer is 42' of a@b.com",
            stack="#0 PaperScreen._save (package:masark/paper_screen.dart:120:5)\n#1 uid zzSECRETuid1234567890 01012345678 إجابتي هي كذا", version="1.6.0")
    er.save(source="app", where="/papers/abc123def456/retry", kind="FormatException: 'another answer' of c@d.com",
            stack="#0 PaperScreen._save (package:masark/paper_screen.dart:120:5)\n#1 uid zzSECRETuid1234567890 01012345678 إجابتي هي كذا", version="1.6.0")
    rows = store.list("error_reports")
    assert len(rows) == 1 and rows[0]["count"] == 2                                   # the same failure is one line
    text = json.dumps(rows[0], default=str, ensure_ascii=False)
    for private in ("my answer", "a@b.com", "abc123def456", "zzSECRET", "01012345678", "إجابتي"):
        assert private not in text
    assert "paper_screen.dart:120:5" in text
    assert world.post("/api/v1/client-errors", json={"kind": "TypeError", "where": "home"}).status_code == 202
    assert world.post("/api/v1/client-errors", json={"where": "x"}).status_code == 422


# ----------------------------------------------------------------------------- the photos are copied every day
def test_uploads_are_copied_once_a_day_and_old_copies_go(tmp_path, monkeypatch):
    from app.core.config import get_settings
    from app.jobs import backup
    up, to = tmp_path / "up", tmp_path / "copies"
    (up / "papers").mkdir(parents=True)
    (up / "papers" / "x-0.jpg").write_bytes(b"photo")
    monkeypatch.setattr(get_settings(), "UPLOAD_DIR", str(up))
    monkeypatch.setattr(get_settings(), "BACKUP_DIR", str(to))
    assert backup.run() is None                                                       # no folder: nothing happens
    to.mkdir()
    made = backup.run()
    with tarfile.open(made) as tar:
        assert tar.extractfile("./papers/x-0.jpg").read() == b"photo"
    assert backup.run() is None                                                       # there is a fresh one
    for i in range(1, 20):
        old = to / f"uploads-2026-01-{i:02}.tar.gz"
        old.write_bytes(b"x")
        os.utime(old, (0, 0))
    os.utime(made, (0, 0))
    assert backup.run(datetime.now()) and len(backup.copies()) == backup.KEEP
