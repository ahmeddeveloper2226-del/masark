"""Phase 5: a partner's server sends reviewed papers; nobody is connected without saying yes; nothing about a student goes out."""
import json
import time
from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.services import academic, curriculum, groq_service, notification_service, papers, partners
from app.services.docstore import now_utc, store
from tests.test_academic import OHM
from tests.test_api_v2 import add_physics, api  # noqa: F401
from tests.test_learning_community import as_user, world  # noqa: F401
from tests.test_study_help import help_  # noqa: F401
from tests.test_teacher_platform import NEWTON, P, join, ok, school  # noqa: F401

SECRET = "s" * 40
V = "/partner/v1"


@pytest.fixture
def on(school, monkeypatch):  # noqa: F811
    """The partner is switched on; `call` signs like its server would."""
    monkeypatch.setenv("PARTNER_SAHAHLY_SECRET", SECRET)
    get_settings.cache_clear()
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: pytest.fail("the AI was asked"))
    s = school
    ok(join(s), 201)
    as_user(s, "u1")

    def call(method, path, body=None, secret=SECRET, partner="sahahly", at=None, **headers):
        raw = json.dumps(body).encode() if body is not None else b""
        stamp = str(int(at or time.time()))
        return s.request(method, V + path, content=raw, headers={"X-Partner": partner, "X-Timestamp": stamp, "Content-Type": "application/json",
                                                                 "X-Signature": partners.sign(secret, stamp, method, V + path, raw), **headers})
    s.call = call
    return s


def paper(lid, **kw):
    return {"link": lid, "kind": "mock", "title": "Mock 3", "subject": "Physics", "date": now_utc().date().isoformat(), "reviewed_by": "team",
            "updated_at": now_utc().isoformat(), "total": 4, "questions": [
                {"id": "1a", "number": "1(a)", "question": "State Ohm's law.", "answer": "V = IR", "marks": 2, "max_marks": 2, "topics": ["0625:4.2"]},
                {"id": "1b", "number": "1(b)", "answer": "5 N", "marks": 2, "max_marks": 5, "feedback": "Method right, units missing.", "topics": [NEWTON], "mistake": "unit"}], **kw}


def connect(s, uid="u1"):
    as_user(s, uid)
    code = ok(s.post(f"{P}/connections/sahahly/code"), 201)["code"]
    return ok(s.call("POST", "/links", {"code": code, "student_ref": f"stu-{uid}"}), 201)["link"]


# ----------------------------------------------------------------------------- the door
def test_without_a_secret_there_is_no_door(school):
    as_user(school, "u1")
    assert school.get(f"{V}/ping").status_code == 404
    assert ok(school.get(f"{P}/connections")) == []
    assert school.post(f"{P}/connections/sahahly/code").status_code == 404
    as_user(school, "t1")
    assert ok(school.get(f"{P}/teacher/classes/{school.cls}/partners/sahahly"))["enabled"] is False


def test_only_signed_fresh_unchanged_requests_come_in(on):
    assert ok(on.call("GET", "/ping"))["partner"] == "sahahly"
    assert on.get(f"{V}/ping").status_code == 401
    assert on.call("GET", "/ping", secret="x" * 40).status_code == 401
    assert on.call("GET", "/ping", partner="other").status_code == 401
    assert on.call("GET", "/ping", at=time.time() - 400).status_code == 401
    stamp = str(int(time.time()))
    good = partners.sign(SECRET, stamp, "POST", f"{V}/links", b'{"code": "AAAAAAAAAA", "student_ref": "a"}')
    r = on.post(f"{V}/links", content=b'{"code": "AAAAAAAAAA", "student_ref": "b"}', headers={"X-Partner": "sahahly", "X-Timestamp": stamp, "X-Signature": good})
    assert r.status_code == 401                                                        # the body was changed on the way
    assert on.call("GET", "/subjects", **{"X-Signature": "v1=" + "0" * 64}).status_code == 401


def test_the_old_secret_works_while_it_is_changed_and_a_short_one_never(on, monkeypatch):
    monkeypatch.setenv("PARTNER_SAHAHLY_SECRET", "n" * 40)
    monkeypatch.setenv("PARTNER_SAHAHLY_SECRET_OLD", SECRET)
    get_settings.cache_clear()
    ok(on.call("GET", "/ping")), ok(on.call("GET", "/ping", secret="n" * 40))
    monkeypatch.setenv("PARTNER_SAHAHLY_SECRET_OLD", "short")
    get_settings.cache_clear()
    assert on.call("GET", "/ping", secret="short").status_code == 401 and on.call("GET", "/ping").status_code == 401


# ----------------------------------------------------------------------------- a student connects
def test_a_student_connects_with_a_code_used_once(on):
    s = on
    code = ok(s.post(f"{P}/connections/sahahly/code"), 201)["code"]
    for bad in ("omar@mail.com", "+20 100 123 4567"):
        assert s.call("POST", "/links", {"code": code, "student_ref": bad}).status_code == 422   # not ours to hold; the code is not used up
    got = s.call("POST", "/links", {"code": code, "student_ref": "stu-1"})
    assert set(ok(got, 201)) == {"link", "status", "student_ref"} and "u1" not in got.text and "Ahmed" not in got.text
    assert s.call("POST", "/links", {"code": code, "student_ref": "stu-1"}).status_code == 422
    assert ok(s.get(f"{P}/connections"))[0]["connected"] and s.post(f"{P}/connections/sahahly/code").status_code == 409
    as_user(s, "t1")
    assert s.post(f"{P}/connections/sahahly/code").status_code == 403


def test_a_paper_lands_in_the_record_and_can_be_trained(on):
    s = on
    link = connect(s)
    r = ok(s.call("PUT", "/results/mock-3", paper(link)))
    assert r["state"] == "recorded" and r["unknown_topics"] == [] and r["warnings"] == []
    p = ok(s.get(f"{P}/students/me/papers"))[0]
    assert (p["source"], p["reviewed_by"], p["marks"], p["max_marks"], p["kind"], p["status"]) == ("sahahly", "team", 4, 7, "exam", "confirmed")
    one = ok(s.get(f"{P}/students/me/papers/{p['id']}"))
    assert [i["topics"][0]["id"] for i in one["items"]] == [OHM, NEWTON] and one["items"][1]["note"] == "Method right, units missing." and one["items"][1]["mistake"] == "unit"
    a = academic.assessments("u1", "en")[0]
    assert a["source"] == "sahahly" and a["verified"] == "teacher" and a["score"] == round(4 / 7, 3)
    assert store.get(f"users/u1/topic_states/{NEWTON}")["status"] == "weak"
    assert any(w["topic_id"] == NEWTON for w in ok(s.get(f"{P}/training"))["weak"])
    assert len(ok(s.get(f"{P}/weak-spots"))["spots"]) == 1
    assert [i["body"] for i in notification_service.inbox("u1")["items"]] == ["Mock 3: 4/7"]
    as_user(s, "t1")                                                                   # the class teacher of the subject sees it like every result
    assert ok(s.get(f"{P}/students/u1/papers"))[0]["source"] == "sahahly"


def test_sending_again_replaces_and_an_older_one_is_ignored(on):
    s = on
    link = connect(s)
    ok(s.call("PUT", "/results/mock-3", paper(link)))
    better = paper(link)
    better["questions"][1]["marks"], better["total"] = 5, 9
    r = ok(s.call("PUT", "/results/mock-3", better))
    assert r["state"] == "updated" and r["warnings"] and "add up to 7" in r["warnings"][0]
    assert len(academic.assessments("u1", "en")) == 1 and academic.assessments("u1", "en")[0]["score"] == 1.0
    assert ok(s.get(f"{P}/weak-spots"))["spots"] == []
    old = paper(link, updated_at=(now_utc() - timedelta(hours=1)).isoformat())
    assert ok(s.call("PUT", "/results/mock-3", old))["state"] == "ignored_older" and academic.assessments("u1", "en")[0]["score"] == 1.0
    assert len(notification_service.inbox("u1")["items"]) == 1                         # told once
    ok(s.call("DELETE", "/results/mock-3"))
    assert academic.assessments("u1", "en") == [] and ok(s.get(f"{P}/students/me/papers")) == []
    assert s.call("DELETE", "/results/mock-3").status_code == 404


def test_what_is_refused(on):
    s = on
    link = connect(s)
    q = paper(link)["questions"]
    for change in ({"reviewed_by": "none"}, {"subject": "Cooking"}, {"date": "2019-01-01"}, {"date": "2999-01-01"}, {"questions": []},
                   {"questions": [{**q[0], "marks": 3}]}, {"questions": [q[0], q[0]]}, {"link": "lnk_unknown_number"}):
        r = s.call("PUT", "/results/x", paper(link, **change))
        assert r.status_code in (404, 422), (change, r.text)
    assert s.call("PUT", "/results/bad%2Fid", paper(link)).status_code in (404, 422)
    assert ok(s.call("PUT", "/results/x?dry_run=true", paper(link)))["state"] == "valid"
    assert ok(s.get(f"{P}/students/me/papers")) == [] and store.list("partner_results") == []
    other = connect(s, "u2")
    ok(s.call("PUT", "/results/x", paper(link)))
    assert s.call("PUT", "/results/x", paper(other)).status_code == 409                # one result is one student's


def test_the_student_cannot_change_it_but_can_end_it(on):
    s = on
    link = connect(s)
    ok(s.call("PUT", "/results/a", paper(link)))
    pid = ok(s.get(f"{P}/students/me/papers"))[0]["id"]
    item = {"key": ok(s.get(f"{P}/students/me/papers/{pid}"))["items"][1]["key"], "question": "q", "marks": 5, "max_marks": 5}
    assert s.put(f"{P}/students/me/papers/{pid}", json={"items": [item]}).status_code == 409
    assert s.delete(f"{P}/papers/{pid}").status_code == 409
    ok(s.delete(f"{P}/connections/sahahly"))
    assert len(ok(s.get(f"{P}/students/me/papers"))) == 1                              # what arrived stays, unless asked
    assert s.call("PUT", "/results/b", paper(link)).status_code == 410
    assert ok(s.call("GET", f"/links/{link}")) == {"link": link, "status": "ended", "student_ref": None}
    assert store.get(f"partner_links/{link}")["student"] is None
    connect(s)
    ok(s.delete(f"{P}/connections/sahahly?delete_results=true"))
    assert ok(s.get(f"{P}/students/me/papers")) == [] and academic.assessments("u1", "en") == []


def test_a_photographed_paper_counts_once(on):
    s = on
    as_user(s, "u1")
    eid = ok(s.get(f"{P}/subjects"))[0]["id"]
    store.set("users/u1/papers/photo", {"status": "confirmed", "verified": "student", "kind": "exam", "title": "", "subject_slug": "physics", "subject_name": "Physics",
                                        "enrollment_id": eid, "lecture_id": None, "lecture": None, "at": now_utc().date().isoformat(), "pages": 1, "created_at": now_utc(), "updated_at": now_utc(),
                                        "items": [{"key": "q0", "question": "whole", "answer": "", "marks": 4.0, "max_marks": 7.0, "note": "", "feedback": "", "topic_ids": [OHM]}]})
    papers.publish("u1", papers.get("u1", "photo"))
    link = connect(s)
    assert ok(s.call("PUT", "/results/a", paper(link)))["replaces_photo"]
    assert [a["source"] for a in academic.assessments("u1", "en")] == ["sahahly"]
    assert [p["source"] for p in ok(s.get(f"{P}/students/me/papers"))] == ["sahahly"]
    ok(s.call("DELETE", "/results/a"))
    assert [a["source"] for a in academic.assessments("u1", "en")] == ["student_upload"]
    assert [p["id"] for p in ok(s.get(f"{P}/students/me/papers"))] == ["photo"]


# ----------------------------------------------------------------------------- their words for topics
def test_unknown_topic_names_are_learned_also_for_old_papers(on, monkeypatch):
    s = on
    link = connect(s)
    asked = []

    def ai(prompt, **k):
        asked.append(prompt)
        return json.dumps({"0": OHM, "1": "physics.not.real"}), "m"
    monkeypatch.setattr(groq_service, "complete", ai)
    p = paper(link, questions=[{"id": "1", "marks": 1, "max_marks": 3, "topics": ["V-I graphs"]}, {"id": "2", "marks": 3, "max_marks": 3, "topics": ["Exam technique"]},
                               {"id": "3", "marks": 1, "max_marks": 1, "topics": ["Forces and Newton's laws"]}, {"id": "4", "marks": 1, "max_marks": 1, "topics": ["Forces and Newton's laws"]}])
    r = ok(s.call("PUT", "/results/a", p))
    assert r["unknown_topics"] == ["V-I graphs", "Exam technique"] and len(asked) == 1
    assert "u1" not in asked[0] and "Mock 3" not in asked[0] and "stu-" not in asked[0]  # only the words
    items = store.get(f"users/u1/papers/{academic.external_id('sahahly', 'a')}")["items"]
    assert items[0]["topic_ids"] == [OHM] and store.get(f"users/u1/topic_states/{OHM}")["status"] == "weak"
    ok(s.call("PUT", "/results/b", p))
    assert len(asked) == 1                                                             # learned once; the rest waits for a person
    assert partners.set_label("sahahly", "physics", "exam  TECHNIQUE", NEWTON, "admin") == 2


def test_subjects_by_name_code_and_class_name():
    for text, slug in (("Physics", "physics"), ("0625", "physics"), ("IG", None), ("Maths", "math"), ("4MA1", "math"), ("Chemistry (Y11)", "chemistry"), ("رياضيات", "math"), ("لغة عربية", "arabic"), ("", None)):
        assert partners.subject_of(text) == slug, text
    assert partners.topics_for("sahahly", "physics", "0580:1.1") == []                  # another subject's syllabus
    assert partners.topics_for("sahahly", "math", OHM) == []
    assert partners.topics_for("sahahly", "physics", "0625:4.2", "State Ohm's law.") == [OHM]
    assert 1 <= len(partners.topics_for("sahahly", "physics", "0625:4.2")) <= 2
    assert len(curriculum.all_for("physics")) > 10


# ----------------------------------------------------------------------------- a whole class
@pytest.fixture
def klass(on):
    s = on
    ok(join(s, "u2"), 201)
    as_user(s, "t1")
    s.url = f"{P}/teacher/classes/{s.cls}/partners/sahahly"
    code = ok(s.post(f"{s.url}/code"), 201)["code"]
    s.kid = ok(s.call("POST", "/classes", {"code": code}), 201)["class"]
    ok(s.call("PUT", f"/classes/{s.kid}/roster", {"students": [{"student_ref": "r1", "name": "Ahmed Elsayed"}, {"student_ref": "r2", "name": "mona  ALI"}, {"student_ref": "r3", "name": "Somebody Else"}]}))
    return s


def state(s):
    return {r["student_ref"]: (r["state"], bool(r["link"])) for r in ok(s.call("GET", f"/classes/{s.kid}/roster"))}


def test_a_class_is_matched_by_the_teacher_and_agreed_by_each_student(klass):
    s = klass
    as_user(s, "t1")
    v = ok(s.get(s.url))
    rows = {r["name"]: r for r in v["rows"]}
    assert rows["mona ALI"]["suggested"] == "u2" and rows["Somebody Else"]["suggested"] is None
    assert state(s)["r2"] == ("waiting_for_teacher", False)
    ok(s.put(f"{s.url}/rows/{rows['mona ALI']['id']}", json={"student": "u2"}))
    assert s.put(f"{s.url}/rows/{rows['Somebody Else']['id']}", json={"student": "u2"}).status_code == 409
    assert s.put(f"{s.url}/rows/{rows['Somebody Else']['id']}", json={"student": "stranger"}).status_code == 404
    assert state(s)["r2"] == ("waiting_for_student", False)                            # the teacher alone opens nothing
    as_user(s, "u2")
    inv = ok(s.get(f"{P}/connections"))[0]["invites"][0]
    assert inv["teacher"] == "Mr Samir" and inv["class"] == "3A"
    as_user(s, "u1")
    assert s.post(f"{P}/connections/invites/{inv['id']}", json={"accept": True}).status_code == 404   # not mine
    as_user(s, "u2")
    assert ok(s.post(f"{P}/connections/invites/{inv['id']}", json={"accept": True}))[0]["connected"]
    got = next(r for r in ok(s.call("GET", f"/classes/{s.kid}/roster")) if r["student_ref"] == "r2")
    assert got["state"] == "active" and ok(s.call("PUT", "/results/m", paper(got["link"])))["state"] == "recorded"
    assert "Mona" not in s.call("GET", f"/classes/{s.kid}/roster").text
    assert next(r for r in store.list("partner_roster") if r["ref"] == "r2")["name"] == ""   # the name has done its work


def test_saying_no_leaving_and_ending(klass):
    s = klass
    as_user(s, "t1")
    for r in ok(s.get(s.url))["rows"]:
        if r["name"] != "Somebody Else":
            ok(s.put(f"{s.url}/rows/{r['id']}", json={"student": "u2" if "mona" in r["name"] else "u1"}))
    as_user(s, "u1")
    ok(s.post(f"{P}/connections/invites/{ok(s.get(f'{P}/connections'))[0]['invites'][0]['id']}", json={"accept": False}))
    assert state(s)["r1"] == ("declined", False)
    as_user(s, "u2")
    ok(s.post(f"{P}/connections/invites/{ok(s.get(f'{P}/connections'))[0]['invites'][0]['id']}", json={"accept": True}))
    link = next(r["link"] for r in ok(s.call("GET", f"/classes/{s.kid}/roster")) if r["link"])
    ok(s.delete(f"{P}/classes/{s.cls}"))                                               # leaving the class ends what came through it
    assert s.call("PUT", "/results/m", paper(link)).status_code == 410
    as_user(s, "t1")
    ok(s.delete(s.url))
    assert s.call("GET", f"/classes/{s.kid}/roster").status_code == 410 and store.list("partner_roster") == []


def test_names_that_lead_to_nobody_are_forgotten(klass):
    for r in store.list("partner_roster"):
        store.set(f"partner_roster/{r['id']}", {"at": now_utc() - timedelta(days=31)}, merge=True)
    partners.tick()
    assert store.list("partner_roster") == []


def test_only_the_classs_teacher(klass):
    s = klass
    s.fake.users["t2"] = {"language": "en", "full_name": "Other", "role": "teacher"}
    as_user(s, "t2")
    assert s.get(s.url).status_code == 404 and s.post(f"{s.url}/code").status_code == 404 and s.delete(s.url).status_code == 404
    as_user(s, "u1")
    assert s.get(s.url).status_code == 403


def test_deleting_the_account_ends_everything(klass):
    s = klass
    link = connect(s)
    ok(s.call("PUT", "/results/a", paper(link)))
    partners.erase("u1"), partners.erase("t1")
    assert s.call("PUT", "/results/a", paper(link)).status_code == 410 and store.list("partner_results") == [] and store.list("partner_roster") == []
    assert s.call("GET", f"/classes/{s.kid}/roster").status_code == 410


def test_the_example_in_the_guide_for_their_developers():
    """docs/SAHAHLY_INTEGRATION.md prints this value: a change here breaks their code."""
    assert partners.sign("0123456789abcdef" * 2, "1765972800", "GET", "/partner/v1/ping", b"") == "v1=e6d1cf5a6d9325e9bba2949222888fa24e1bb583223a560ba4f976213e78f7cf"
