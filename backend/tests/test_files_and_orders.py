"""Homework as a file, and what teachers order from a partner: materials that become a draft, and a team of assistants."""
import json
import time
from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.services import academic, file_store, groq_service, notification_service, partner_orders, partners
from app.services.docstore import now_utc, store
from tests.test_academic import OHM
from tests.test_api_v2 import api  # noqa: F401
from tests.test_learning_community import PDF, PNG, as_user, world  # noqa: F401
from tests.test_partners import SECRET, V, on, paper  # noqa: F401
from tests.test_study_help import help_, jpg  # noqa: F401
from tests.test_teacher_platform import NEWTON, P, QS, join, ok, school  # noqa: F401


@pytest.fixture
def klass(school, monkeypatch):  # noqa: F811
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: pytest.fail("the AI was asked"))
    ok(join(school), 201)
    as_user(school, "t1")
    return school


def upload(s, w, data=PDF, name="Sheet 4.pdf", code=201):
    r = s.post(f"{P}/teacher/work/{w}/files", files={"file": (name, data, "application/octet-stream")})
    assert r.status_code == code, r.text
    return r.json()


def new(s, kind="homework", title="Sheet 4"):
    as_user(s, "t1")
    return ok(s.post(f"{P}/teacher/classes/{s.cls}/work", json={"kind": kind, "title": title}), 201)["id"]


# ----------------------------------------------------------------------------- a file is the homework
def test_a_teacher_uploads_a_file_and_marks_the_photos_by_eye(klass):
    s = klass
    w = new(s)
    assert s.post(f"{P}/teacher/work/{w}/send").status_code == 422                     # nothing in it yet
    got = upload(s, w)
    assert [f["name"] for f in got["files"]] == ["Sheet 4.pdf"] and got["files"][0]["type"] == "pdf"
    ok(s.put(f"{P}/teacher/work/{w}", json={"file_marks": 200, "file_topic": NEWTON}))
    ok(s.put(f"{P}/teacher/work/{w}", json={"file_marks": 20}))
    sent = ok(s.post(f"{P}/teacher/work/{w}/send"))
    assert sent["total"] == 20 and sent["count"] == 0 and sent["file_count"] == 1
    assert s.post(f"{P}/teacher/work/{w}/files", files={"file": ("b.pdf", PDF, "x")}).status_code == 409   # sent is sent
    as_user(s, "u1")
    mine = ok(s.get(f"{P}/work/{w}"))
    assert mine["questions"][0]["type"] == "file" and mine["max_photos"] == 12
    assert s.get(mine["files"][0]["url"]).content == PDF
    assert s.post(f"{P}/work/{w}/submit").status_code == 422                           # a photo of the solution is needed
    for _ in range(7):
        ok(s.post(f"{P}/work/{w}/photos", files={"photo": ("a.jpg", jpg(), "image/jpeg")}), 201)
    assert ok(s.post(f"{P}/work/{w}/submit"))["state"] == "submitted"
    as_user(s, "t1")
    sheet = ok(s.get(f"{P}/teacher/work/{w}/students/u1"))
    assert sheet["status"] == "checked" and sheet["photos"] == 7 and sheet["questions"][0]["got"] is None
    assert ok(s.get(f"{P}/teacher/work/{w}/results"))["questions"][0]["average"] is None
    assert ok(s.post(f"{P}/teacher/work/{w}/approve-all")) == {"returned": 0, "left": 1}   # no mark was invented
    assert s.put(f"{P}/teacher/work/{w}/students/u1", json={"marks": {}}).status_code == 422
    assert s.put(f"{P}/teacher/work/{w}/students/u1", json={"marks": {"file": {"marks": 21}}}).status_code == 422
    ok(s.put(f"{P}/teacher/work/{w}/students/u1", json={"marks": {"file": {"marks": 8, "feedback": "Check question 3."}}, "comment": "Better next time"}))
    as_user(s, "u1")
    back = ok(s.get(f"{P}/work/{w}"))
    assert back["state"] == "returned" and back["marks"] == 8 and back["questions"][0]["feedback"] == "Check question 3."
    a = academic.assessments("u1", "en")[0]
    assert a["score"] == 0.4 and store.get(f"users/u1/topic_states/{NEWTON}")["status"] == "weak"
    assert ok(s.get(f"{P}/weak-spots"))["spots"] == []                                 # "the whole sheet" is no question to practise
    assert s.post(f"{P}/work/{w}/explain", json={"key": "file", "lang": "ar"}).status_code == 404


def test_files_beside_questions_and_their_rules(klass):
    s = klass
    w = new(s)
    upload(s, w, PNG, "figure.png")
    assert s.post(f"{P}/teacher/work/{w}/files", files={"file": ("virus.pdf", b"MZ not a pdf", "application/pdf")}).status_code == 415
    for k in range(4):
        last = upload(s, w, name=f"{k}.pdf")
    upload(s, w, code=422)                                                             # five at most
    gone = last["files"][-1]
    ok(s.delete(f"{P}/teacher/work/{w}/files/{gone['id']}"))
    assert file_store.meta(gone["id"]) is None
    ok(s.put(f"{P}/teacher/work/{w}", json={"questions": QS}))
    sent = ok(s.post(f"{P}/teacher/work/{w}/send"))
    assert sent["count"] == 3 and len(sent["files"]) == 4 and sent["total"] == 5
    as_user(s, "u1")
    mine = ok(s.get(f"{P}/work/{w}"))
    assert [q["type"] for q in mine["questions"]] == ["choice", "truefalse", "long"] and len(mine["files"]) == 4 and mine["max_photos"] == 6
    as_user(s, "t1")
    ok(s.delete(f"{P}/teacher/work/{w}"))
    assert s.get(mine["files"][0]["url"]).status_code == 404                           # the files go with the work


def test_the_file_of_an_exam_is_hidden_until_it_starts(klass):
    s = klass
    w = new(s, "exam", "Mock")
    f = upload(s, w)["files"][0]
    ok(s.put(f"{P}/teacher/work/{w}", json={"due_at": (now_utc() + timedelta(days=1)).isoformat(), "minutes": 60}))
    ok(s.post(f"{P}/teacher/work/{w}/send"))
    as_user(s, "u1")
    assert f["id"] not in s.get(f"{P}/work/{w}").text and f["id"] not in s.get(f"{P}/classes").text
    assert ok(s.post(f"{P}/work/{w}/start"))["files"][0]["id"] == f["id"]


def test_only_the_teacher_adds_files_and_a_homework_file_is_nobodys_post(klass):
    s = klass
    w = new(s)
    f = upload(s, w)["files"][0]
    as_user(s, "u1")
    assert s.post(f"{P}/teacher/work/{w}/files", files={"file": ("a.pdf", PDF, "x")}).status_code == 403
    s.fake.users["t2"] = {"language": "en", "full_name": "Other", "role": "teacher"}
    as_user(s, "t2")
    assert s.post(f"{P}/teacher/work/{w}/files", files={"file": ("a.pdf", PDF, "x")}).status_code == 404
    assert s.delete(f"{P}/teacher/work/{w}/files/{f['id']}").status_code == 404


# ----------------------------------------------------------------------------- ordering from the partner
@pytest.fixture
def shop(on, monkeypatch):  # noqa: F811
    monkeypatch.setenv("PARTNER_SAHAHLY_SERVICES", "materials, assistants")
    get_settings.cache_clear()
    as_user(on, "t1")
    on.orders = f"{P}/teacher/classes/{on.cls}/orders"
    return on


def send_file(s, oid, data=PDF, name="Classified.pdf"):
    path, stamp = f"{V}/orders/{oid}/files?name={name}", str(int(time.time()))
    return s.post(path, content=data, headers={"X-Partner": "sahahly", "X-Timestamp": stamp, "X-Signature": partners.sign(SECRET, stamp, "POST", path, data)})


def order(s, **kw):
    as_user(s, "t1")
    return ok(s.post(s.orders, json={"service": "materials", "kind": "classified", "topics": [OHM], "questions": 10, "notes": "From 2022 on", **kw}), 201)["orders"][0]


def test_nothing_can_be_ordered_before_it_is_offered(on):
    s = on
    as_user(s, "t1")
    url = f"{P}/teacher/classes/{s.cls}/orders"
    v = ok(s.get(url))
    assert v["materials"] is False and v["assistants"] is False and v["orders"] == []
    assert s.post(url, json={"service": "materials", "topics": [OHM]}).status_code == 404
    assert s.call("GET", "/orders").status_code == 404
    ok(s.call("GET", "/ping"))                                                         # corrected papers do not depend on it


def test_an_order_becomes_a_draft_the_teacher_sends(shop):
    s = shop
    o = order(s)
    got = ok(s.call("GET", "/orders"))
    assert got[0]["order"] == o["id"] and got[0]["topic_names"] == ["Ohm's law and resistance"] or got[0]["topics"] == [OHM]
    text = s.call("GET", "/orders").text
    assert "t1" not in text and "Samir" not in text and "u1" not in text and got[0]["students"] == 1   # a number, never who
    ok(s.call("PATCH", f"/orders/{o['id']}", {"state": "accepted", "message": "Ready on Sunday"}))
    assert s.call("PATCH", f"/orders/{o['id']}", {"state": "ended"}).status_code == 409
    ok(send_file(s, o["id"]), 201)
    assert send_file(s, o["id"], b"not a file").status_code == 415
    r = ok(s.call("PUT", f"/orders/{o['id']}/delivery", {"title": "Ohm's law classified", "questions": [
        {"type": "choice", "question": "The unit of resistance is", "choices": ["ohm", "volt"], "answer": "ohm", "topic": "0625:4.2"},
        {"type": "long", "question": "Find R.", "marks": 4, "topic": "Weird skill"}]}))
    assert r["state"] == "delivered" and r["questions"] == 2 and r["files"] == 1 and r["unknown_topics"] == ["Weird skill"] and "1 questions came without" in r["warnings"][0]
    as_user(s, "u1")
    assert ok(s.get(f"{P}/classes"))["work"] == []                                     # no student sees it
    as_user(s, "t1")
    mine = ok(s.get(s.orders))["orders"][0]
    w = ok(s.get(f"{P}/teacher/work/{mine['works'][0]}"))
    assert mine["state"] == "delivered" and w["status"] == "draft" and w["from_partner"] == "sahahly" and len(w["files"]) == 1
    assert [q["topic_id"] for q in w["questions"]] == [OHM, OHM]                        # the order was about one topic
    assert s.post(f"{P}/teacher/work/{w['id']}/send").status_code == 422               # an answer is missing
    qs = w["questions"]
    qs[1]["answer"] = "R = V / I"
    ok(s.put(f"{P}/teacher/work/{w['id']}", json={"questions": qs}))
    ok(s.post(f"{P}/teacher/work/{w['id']}/send"))
    as_user(s, "u1")
    assert len(ok(s.get(f"{P}/classes"))["work"]) == 1
    assert [i["kind"] for i in notification_service.inbox("t1")["items"]].count("partner") == 2


def test_a_delivered_file_alone_is_a_homework(shop):
    s = shop
    o = order(s, kind="exam")
    ok(send_file(s, o["id"], name="Mock.pdf"), 201)
    ok(s.call("PUT", f"/orders/{o['id']}/delivery", {"title": "Mock 1", "total": 50, "minutes": 90}))
    as_user(s, "t1")
    w = ok(s.get(f"{P}/teacher/work/{ok(s.get(s.orders))['orders'][0]['works'][0]}"))
    assert w["kind"] == "exam" and w["minutes"] == 90 and w["file_marks"] == 50 and w["questions"] == [] and w["files"][0]["name"] == "Mock.pdf"


def test_cancelling_forgets_the_files_and_stops_the_delivery(shop):
    s = shop
    o = order(s)
    ok(send_file(s, o["id"]), 201)
    fid = store.get(f"partner_orders/{o['id']}")["files"][0]["id"]
    as_user(s, "t1")
    ok(s.delete(f"{P}/teacher/orders/{o['id']}"))
    assert file_store.meta(fid) is None and s.call("PUT", f"/orders/{o['id']}/delivery", {"title": "x", "questions": []}).status_code == 410
    assert ok(s.call("GET", "/orders")) == [] and ok(s.call("GET", f"/orders/{o['id']}"))["state"] == "cancelled"
    assert s.post(s.orders, json={"service": "materials"}).status_code == 422          # what should they make?


def test_a_team_of_assistants(shop):
    s = shop
    body = {"service": "assistants", "tasks": ["follow_up", "questions"], "phone": "+20 100 123 4567", "hours": "Sat and Mon evening", "notes": ""}
    assert s.post(s.orders, json={**body, "phone": ""}).status_code == 422 and s.post(s.orders, json={**body, "tasks": []}).status_code == 422
    oid = ok(s.post(s.orders, json=body), 201)["orders"][0]["id"]
    assert s.post(s.orders, json=body).status_code == 409                              # once per class
    theirs = ok(s.call("GET", f"/orders/{oid}"))
    assert theirs["phone"] == "+201001234567" and theirs["teacher_name"] == "Mr Samir"
    team = {"assistants": [{"name": "Nour", "role": "Physics"}], "office_hours": [{"day": 5, "from": "18:00", "to": "20:00"}], "contact": "https://wa.me/201001234567"}
    assert s.call("PUT", f"/orders/{oid}/team", {**team, "contact": "http://bad.example"}).status_code == 422
    ok(s.call("PUT", f"/orders/{oid}/team", team))
    ok(s.call("PUT", f"/orders/{oid}/team", {**team, "assistants": [{"name": "Nour"}, {"name": "Ali"}]}))
    as_user(s, "u1")
    seen = ok(s.get(f"{P}/classes/{s.cls}"))["support"][0]
    assert seen["assistants"] == ["Nour", "Ali"] and seen["office_hours"] == [{"day": 5, "from": "18:00", "to": "20:00"}]
    ok(s.call("PATCH", f"/orders/{oid}", {"state": "ended"}))
    assert ok(s.get(f"{P}/classes/{s.cls}"))["support"] == []
    doc = store.get(f"partner_orders/{oid}")
    assert "phone" not in doc["spec"] and doc["team"] is None                          # needed no longer


def test_orders_of_others(shop):
    s = shop
    o = order(s)
    s.fake.users["t2"] = {"language": "en", "full_name": "Other", "role": "teacher"}
    as_user(s, "t2")
    assert s.get(s.orders).status_code == 404 and s.delete(f"{P}/teacher/orders/{o['id']}").status_code == 404
    partner_orders.erase("t1")
    left = json.dumps(store.get(f"partner_orders/{o['id']}"), default=str)
    assert "From 2022 on" not in left and store.get(f"partner_orders/{o['id']}")["teacher"] is None
    assert ok(s.call("GET", f"/orders/{o['id']}"))["state"] == "cancelled"
    assert paper
