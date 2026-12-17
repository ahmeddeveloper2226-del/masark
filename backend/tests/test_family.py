"""Phase 3: what parents see, the reports, the alerts, and that none of it goes past what the student shared."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.services import academic, family, notification_service, training
from app.services.docstore import now_utc, store
from tests.test_academic import OHM
from tests.test_api_v2 import add_physics, api  # noqa: F401
from tests.test_learning_community import as_user, world  # noqa: F401
from tests.test_study_help import help_, lecture  # noqa: F401
from tests.test_teacher_platform import NEWTON, P, QS, join, ok, school  # noqa: F401


@pytest.fixture
def home(school, monkeypatch):  # noqa: F811
    """Student u1 in a class, and parent p1 who was given everything. Pushes are collected."""
    ok(join(school), 201)
    school.fake.users["p1"] = {"language": "en", "full_name": "Hany Ali", "role": "parent", "fcm_tokens": ["tok"]}
    school.fake.users["u1"]["full_name"] = "Omar Hany"
    school.pushed = []
    monkeypatch.setattr(notification_service, "send_to_user", lambda uid, tokens, title, body, data=None: school.pushed.append((uid, title, body, data)) or 1)
    from zoneinfo import ZoneInfo
    noon = datetime.now(ZoneInfo("Africa/Cairo")).replace(hour=12, minute=0).astimezone(timezone.utc)
    monkeypatch.setattr(notification_service, "now_utc", lambda: noon)  # outside quiet hours, whenever the tests run
    link(school, "p1", ["progress", "results", "plan"])
    return school


def link(s, parent, scopes):
    as_user(s, "u1")
    code = ok(s.post(f"{P}/me/access/code", json={"role": "parent", "scopes": scopes}), 201)["code"]
    as_user(s, parent)
    ok(s.post(f"{P}/links", json={"code": code}), 201)


def paper(score, days_ago, title="Paper", topic=OHM, kind="exam", uid="u1"):
    return academic.record(uid, {"kind": kind, "source": "teacher", "verified": "teacher", "subject_slug": "physics", "title": title,
                                 "at": now_utc() - timedelta(days=days_ago)},
                           [{"question": f"{title}{i}", "score": score, "topic_ids": [topic]} for i in range(2)])


def trained(topic, score, days_ago, uid="u1"):
    at = now_utc() - timedelta(days=days_ago)
    store.set(f"users/{uid}/training/t{days_ago}", {"kind": "training", "status": "done", "topic_id": topic, "topic_name": "x", "subject_slug": "physics",
                                                    "score": score, "created_at": at, "finished_at": at + timedelta(minutes=20), "task": None})
    academic.record(uid, {"kind": "training", "source": "masark_practice", "subject_slug": "physics", "at": at + timedelta(minutes=10)},
                    [{"question": f"t{i}", "score": score, "topic_ids": [topic]} for i in range(4)], aid=f"train-{days_ago}")


def missed_homework(s, title="Forces", ago=timedelta(hours=5)):
    """Sent by the teacher, its date has passed, nothing was handed in."""
    as_user(s, "t1")
    w = ok(s.post(f"{P}/teacher/classes/{s.cls}/work", json={"kind": "homework", "title": title}), 201)["id"]
    ok(s.put(f"{P}/teacher/work/{w}", json={"questions": QS}))
    ok(s.post(f"{P}/teacher/work/{w}/send"))
    store.set(f"class_work/{w}", {"due_at": now_utc() - ago}, merge=True)
    store.set(f"class_members/{s.cls}:u1", {"joined_at": now_utc() - timedelta(days=90)}, merge=True)
    return w


def evening(s, day=None, hour=19):
    """The evening check, as if it were this time in Cairo."""
    from zoneinfo import ZoneInfo
    d = day or datetime.now(ZoneInfo("Africa/Cairo")).date()
    return family.tick(datetime(d.year, d.month, d.day, hour, tzinfo=ZoneInfo("Africa/Cairo")).astimezone(timezone.utc))


def since(s, days=3, parent="p1"):
    """The link is older than today."""
    store.set(f"links/u1:{parent}", {"created_at": now_utc() - timedelta(days=days)}, merge=True)


# ----------------------------------------------------------------------------- what they see
def test_a_parent_sees_all_children_the_one_who_needs_them_first(home):
    s = home
    missed_homework(s), missed_homework(s, "Energy")
    s.fake.users["u2"]["full_name"] = "Mona Hany"
    as_user(s, "u2")
    code = ok(s.post(f"{P}/me/access/code", json={"role": "parent", "scopes": ["progress", "results"]}), 201)["code"]
    as_user(s, "p1")
    ok(s.post(f"{P}/links", json={"code": code}), 201)
    page = ok(s.get(f"{P}/family"))
    assert [(c["name"], c["state"]) for c in page["children"]] == [("Omar H.", "attention"), ("Mona H.", "new")]
    assert "Not handed in to the teacher: 2" in page["children"][0]["reasons"] and page["children"][0]["unfinished"] == 2
    assert page["settings"] == {"missed": True, "changes": True, "reports": True}
    one = ok(s.get(f"{P}/family/u1"))
    assert {x["title"] for x in one["late"]} == {"Forces", "Energy"} and all(x["from_teacher"] for x in one["late"])
    assert len(one["weeks"]) == 8 and one["training"] == []


def test_only_parents_and_only_what_was_shared(home):
    s = home
    paper(0.2, 2, "SECRET")
    s.fake.users["p2"] = {"language": "en", "full_name": "Aunt", "role": "parent"}
    link(s, "p2", ["progress"])
    one = ok(s.get(f"{P}/family/u1"))
    assert one["weeks"] is None and one["training"] is None and one["weak"] is None and one["late"] == []
    r = s.get(f"{P}/family/u1/report")
    assert r.json()["results"] is None and r.json()["open"] is None and "SECRET" not in r.text and r.json()["lectures"] == 0
    link(s, "p2", ["results"])
    one = ok(s.get(f"{P}/family/u1"))
    assert one["unfinished"] is None and one["weak"] == 1 and one["upcoming"] == []
    assert s.get(f"{P}/family/u2").status_code == 404 and s.get(f"{P}/family/u2/report").status_code == 404
    as_user(s, "t1")                                                          # the class teacher has their own pages
    for path in ("family", "family/u1", "family/u1/report"):
        assert s.get(f"{P}/{path}").status_code == 403, path
    as_user(s, "u2")
    assert s.get(f"{P}/family/u1").status_code == 403
    as_user(s, "u1")                                                          # and the student sees who looked
    assert {"viewed:progress", "viewed:results"} <= {v["action"] for v in ok(s.get(f"{P}/me/access"))["visits"]}


def test_answers_notes_and_chats_never_reach_a_parent(home):
    academic.record("u1", {"kind": "exam", "source": "teacher", "subject_slug": "physics", "title": "P"},
                    [{"question": "q", "answer": "MY WORDS", "score": 0, "topic_ids": [OHM]}])
    as_user(home, "p1")
    for path in ("family", "family/u1", "family/u1/report", "students/u1/academic", "students/u1/timeline"):
        assert "MY WORDS" not in home.get(f"{P}/{path}").text, path


# ----------------------------------------------------------------------------- did the training help
def test_training_counts_only_after_a_test(home):
    paper(0.2, 20)
    trained(OHM, 1.0, 10)
    as_user(home, "p1")
    x = ok(home.get(f"{P}/family/u1"))["training"][0]
    assert x["outcome"] == "waiting" and x["now"] is None and x["before"] == 0.2     # perfect answers right after the lesson prove nothing
    paper(1.0, 5, "After"), paper(1.0, 3, "Again")
    x = ok(home.get(f"{P}/family/u1"))["training"][0]
    assert x["outcome"] == "fixed" and x["now"] > 0.75 and x["sessions"] == 1
    paper(0.1, 20, "Motion", NEWTON)
    trained(NEWTON, 0.5, 11)
    paper(0.1, 6, "Motion again", NEWTON)
    assert [x["outcome"] for x in ok(home.get(f"{P}/family/u1"))["training"] if x["topic_id"] == NEWTON] == ["same"]


# ----------------------------------------------------------------------------- reports
def test_a_report_compares_with_the_period_before_and_past_ones_stay(home):
    s, today = home, date.today()
    paper(0.9, 35, "Old"), paper(0.3, 1 if today.day > 1 else 0, "New")
    as_user(s, "p1")
    last = (today.replace(day=1) - timedelta(days=1))
    then = ok(s.get(f"{P}/family/u1/report", params={"period": "month", "on": (today - timedelta(days=35)).isoformat()}))
    assert [r["title"] for r in then["results"]] == ["Old"] and then["average"] == 0.9 and not then["running"] and then["open"] == []
    now = ok(s.get(f"{P}/family/u1/report", params={"period": "month"}))
    assert [r["title"] for r in now["results"]] == ["New"] and now["average"] == 0.3 and now["running"]
    assert [t["topic_id"] for t in now["new_weak"]] == [OHM] and now["start"] == today.replace(day=1).isoformat()
    assert now["before"] == (0.9 if (today - timedelta(days=35)).month == last.month else None)
    assert 1 <= len(now["advice"]) <= 3
    other = ok(s.get(f"{P}/family/u1/report", params={"period": "month", "subject": "chemistry"}))
    assert other["results"] == [] and other["open"] == [] and other["average"] is None
    future = ok(s.get(f"{P}/family/u1/report", params={"on": "2999-01-01"}))
    assert future["running"]                                                         # there is no report of the future


def test_work_from_before_joining_is_not_missed(home):
    w = missed_homework(home, ago=timedelta(days=3))
    store.set(f"class_members/{home.cls}:u1", {"joined_at": now_utc() - timedelta(days=1)}, merge=True)
    as_user(home, "p1")
    assert ok(home.get(f"{P}/family/u1"))["late"] == [] and w


# ----------------------------------------------------------------------------- alerts
def test_the_evening_check_tells_once(home):
    s = home
    since(s)
    missed_homework(s)
    assert evening(s, hour=12) == 0 and s.pushed == []                               # not at noon
    assert evening(s, hour=21) >= 1 and len(s.pushed) == 1
    uid, title, body, data = s.pushed[0]
    assert uid == "p1" and title == "Omar H." and "Forces" in body and data["route"] == "/family/u1"
    assert evening(s, hour=20) == 0 and len(s.pushed) == 1                           # once an evening
    store.set("links/u1:p1", {"checked_on": None, "checked_at": now_utc() - timedelta(days=3)}, merge=True)
    evening(s, hour=20)
    assert len(s.pushed) == 1                                                        # and never the same thing twice
    as_user(s, "p1")
    page = ok(s.get(f"{P}/family"))
    assert page["unseen"] == len(page["alerts"]) >= 1 and page["alerts"][0]["name"] == "Omar H."
    ok(s.post(f"{P}/family/alerts/seen"))
    assert ok(s.get(f"{P}/family"))["unseen"] == 0


def news(s, parent="p1"):
    link_ = store.get(f"links/u1:{parent}")
    now = now_utc()
    return family._news(family.Child(link_, "en"), now - timedelta(days=2), now + timedelta(seconds=1))


def test_a_real_change_is_told_and_small_ones_are_not(home):
    old = [paper(0.8, d, f"old{d}") for d in (40, 30, 20)]
    for aid in old:
        store.set(f"users/u1/assessments/{aid}", {"created_at": now_utc() - timedelta(days=15)}, merge=True)
    paper(0.75, 1, "Normal")
    assert [n[1] for n in news(home) if n[1] in ("fell", "rose")] == []
    paper(0.3, 0, "Bad day")
    told = [n for n in news(home) if n[1] == "fell"]
    assert len(told) == 1 and told[0][2] == "bad" and "30%" in told[0][3] and "Bad day" in told[0][3]


def test_the_first_paper_alarms_nobody(home):
    paper(0.1, 0, "First")
    assert [n[1] for n in news(home) if n[1] in ("fell", "rose")] == []


def test_the_week_ends_with_a_report(home, monkeypatch):
    friday = date(2026, 12, 18)
    monkeypatch.setattr(family, "today_in_tz", lambda tz=None, now=None: friday)
    rep = [n for n in news(home) if n[1] == "report"]
    assert len(rep) == 1 and rep[0][4] == {"period": "week", "on": "2026-12-12"}
    monkeypatch.setattr(family, "today_in_tz", lambda tz=None, now=None: date(2026, 12, 1))
    assert [n[4] for n in news(home) if n[1] == "report"] == [{"period": "month", "on": "2026-11-01"}]


def test_a_switched_off_kind_is_listed_but_does_not_ring(home):
    s = home
    as_user(s, "p1")
    assert ok(s.put(f"{P}/family/settings", json={"reports": False})) == {"missed": True, "changes": True, "reports": False}
    family.teacher_report("u1", "r1", "Mr Samir")
    assert s.pushed == [] and [a["kind"] for a in ok(s.get(f"{P}/family"))["alerts"]] == ["teacher_report"]
    ok(s.put(f"{P}/family/settings", json={"reports": True}))
    family.teacher_report("u1", "r2", "Mr Samir")
    assert len(s.pushed) == 1
    as_user(s, "t1")
    assert s.put(f"{P}/family/settings", json={"reports": True}).status_code == 403


def test_a_shared_teacher_report_reaches_the_parent_at_once(home):
    as_user(home, "t1")
    body = {"comment": "Good work", "share_student": True, "share_parents": False}
    ok(home.post(f"{P}/teacher/classes/{home.cls}/members/u1/reports", json=body), 201)
    assert family.alerts("p1") == []
    ok(home.post(f"{P}/teacher/classes/{home.cls}/members/u1/reports", json={**body, "share_parents": True}), 201)
    assert [p[0] for p in home.pushed if p[3]["type"] == "family"] == ["p1"]


def test_when_the_sharing_ends_nothing_stays(home):
    s = home
    family.add_alert("p1", "u1", "k", "missed", "bad", "SECRET")
    as_user(s, "u1")
    ok(s.delete(f"{P}/me/access/p1"))
    as_user(s, "p1")
    page = s.get(f"{P}/family")
    assert page.json()["children"] == [] and page.json()["alerts"] == [] and store.list("users/p1/alerts") == []
    assert s.get(f"{P}/family/u1").status_code == 404 and evening(s) == 0 and s.pushed == []


def test_a_parents_phone_gets_no_study_reminders(home):
    as_user(home, "p1")
    ok(home.post(f"{P}/users/me/fcm-token", params={"token": "x"}))
    ok(home.get(f"{P}/users/me"))
    assert not home.fake.users["p1"].get("next_daily_at")


def test_what_comes_next(home):
    s = home
    as_user(s, "t1")
    w = ok(s.post(f"{P}/teacher/classes/{s.cls}/work", json={"kind": "exam", "title": "Term exam"}), 201)["id"]
    ok(s.put(f"{P}/teacher/work/{w}", json={"questions": QS, "minutes": 30, "starts_at": (now_utc() + timedelta(days=2)).isoformat(),
                                            "due_at": (now_utc() + timedelta(days=3)).isoformat()}))
    ok(s.post(f"{P}/teacher/work/{w}/send"))
    as_user(s, "p1")
    nxt = ok(s.get(f"{P}/family/u1"))["upcoming"]
    assert [(x["type"], x["starts"]) for x in nxt if x["title"] == "Term exam"] == [("exam", True)]
    assert any(x["type"] == "lecture" for x in nxt)                                  # the class meets twice a week


def test_reading_costs_no_ai(home, monkeypatch):
    from app.services import groq_service
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: pytest.fail("a parent page asked the AI"))
    paper(0.2, 3)
    as_user(home, "p1")
    for path in ("family", "family/u1", "family/u1/report?period=month"):
        ok(home.get(f"{P}/{path}"))
    assert training.KINDS
