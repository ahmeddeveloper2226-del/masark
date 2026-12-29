"""Phase 4: topic spaces, questions and answers, teacher moderation, points for getting better, rankings, badges,
the inbox with quiet hours, and one report for the student, the parent and the teacher."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.services import academic, ai_tasks, class_work, community, family, notification_service, points
from app.services.docstore import now_utc, store
from tests.test_academic import OHM
from tests.test_api_v2 import TODAY, add_physics, api  # noqa: F401
from tests.test_learning_community import PDF, _post, as_user, finish_lecture, world  # noqa: F401
from tests.test_study_help import help_  # noqa: F401
from tests.test_teacher_platform import NEWTON, P, QS, join, ok, school  # noqa: F401

C = f"{P}/community"


@pytest.fixture
def rings(monkeypatch):
    """Every phone rings into this list."""
    out = []
    monkeypatch.setattr(notification_service, "send_to_user", lambda uid, tokens, title, body, data=None: out.append((uid, title, body, data)) or 1)
    monkeypatch.setattr(notification_service, "_awake", lambda profile, now=None: True)
    return out


def total(s):
    return ok(s.get(f"{P}/me/points"))["total"]


def add_paper(uid, score, days_ago, source="teacher", title="Paper", topic=OHM, subject="physics"):
    return academic.record(uid, {"kind": "exam", "source": source, "verified": "teacher" if source == "teacher" else "student", "subject_slug": subject,
                                 "title": title, "at": now_utc() - timedelta(days=days_ago)},
                           [{"question": f"{title}{i}", "score": score, "topic_ids": [topic], "mistake": "calculation" if score < 1 else None} for i in range(3)])


# ----------------------------------------------------------------------------- spaces, search, questions
def test_posts_live_in_topic_spaces(world):
    a = ok(_post(world, lesson="Ohm's law"))                                           # recognised from the lesson's name
    assert a["topic_id"].startswith("physics.s3") and "Ohm" in a["topic_name"]          # the lesson of their book
    assert ok(_post(world, subject_slug="physics", kind="question", lesson="ليه التيار بيتقسم على التوازي؟"))["topic_id"] is None  # one common word is not enough
    b = ok(_post(world, lesson="Chapter 3", topic_id=NEWTON, kind="note"))
    assert b["topic_id"] == NEWTON and b["kind"] == "note"
    assert _post(world, topic_id="math.algebra.quadratics").status_code == 422         # not of this subject
    assert _post(world, topic_id="x.physics.abc").status_code == 422                   # a private topic means nothing to others
    space = ok(world.get(f"{C}/spaces?subject=physics"))
    assert {t["topic_id"]: t["posts"] for t in space} == {a["topic_id"]: 1, NEWTON: 1}
    assert [p["id"] for p in ok(world.get(f"{C}/posts?topic={NEWTON}"))["posts"]] == [b["id"]]
    doc = store.get(f"community/secondary:year_3/posts/{a['id']}")                     # a post from before topics existed
    doc.pop("topic_id"), doc.pop("id")
    store.set(f"community/secondary:year_3/posts/{a['id']}", doc)
    assert [p["id"] for p in ok(world.get(f"{C}/posts?topic={OHM}"))["posts"]] == [a["id"]]


def test_search_understands_spelling_and_looks_everywhere(world):
    up = world.post(f"{C}/files", files={"file": ("ملزمة المقاومات.pdf", PDF, "application/pdf")}).json()
    a = ok(_post(world, lesson="قانون أوم والمقاومة", text="", attachment_ids=[up["id"]]))
    b = ok(_post(world, lesson="Motion", text="Here the word المقاومه comes up only once in a long text.", topic_id=NEWTON))
    find = lambda **q: [p["id"] for p in ok(world.get(f"{C}/posts", params=q))["posts"]]  # noqa: E731
    assert find(q="المقاومة") == [a["id"], b["id"]]                                    # the lesson's name counts more than the text
    assert find(q="اوم") == [a["id"]] and find(q="مقاومات") == [a["id"], b["id"]]      # spelling; one and many
    assert find(q="Ahmed motion") == [b["id"]] and find(q="motion nothing") == []      # the author; every word must be there
    assert find(files="pdf") == [a["id"]] and find(files="image") == []
    store.set(f"community/secondary:year_3/posts/{a['id']}", {"created_at": now_utc() - timedelta(days=20)}, merge=True)
    assert find(days=7) == [b["id"]]


def test_a_question_gets_its_answer_and_the_one_who_answered_the_points(world, rings):
    q = ok(_post(world, kind="question", text="Why is V = I R?"))
    assert total(world) == 0                                                           # asking earns nothing, and costs nothing
    assert [p["id"] for p in ok(world.get(f"{C}/posts?only=open"))["posts"]] == [q["id"]]
    as_user(world, "u2")
    cid = ok(world.post(f"{C}/posts/{q['id']}/comments", json={"text": "Because..."}))[0]["id"]
    ok(world.post(f"{C}/posts/{q['id']}/comments", json={"text": "Also..."}))
    assert world.post(f"{C}/posts/{q['id']}/comments/{cid}/answer").status_code == 403  # only the one who asked
    as_user(world, "u1")
    assert [i["kind"] for i in ok(world.get(f"{P}/users/me/inbox"))["items"]] == ["answer", "answer"]
    got = ok(world.post(f"{C}/posts/{q['id']}/comments/{cid}/answer"))
    assert got[0]["id"] == cid and got[0]["is_answer"]
    assert ok(world.get(f"{C}/posts?only=open"))["posts"] == []
    as_user(world, "u2")
    assert total(world) == 10 and ok(world.get(f"{C}/me"))["answers"] == 1
    as_user(world, "u1")
    ok(world.post(f"{C}/posts/{q['id']}/comments/{cid}/answer"))                       # taken back
    as_user(world, "u2")
    assert total(world) == 0
    as_user(world, "u1")
    ok(world.post(f"{C}/posts/{q['id']}/comments/{cid}/answer"))
    as_user(world, "u2")
    ok(world.delete(f"{C}/posts/{q['id']}/comments/{cid}"))                            # the answer itself is deleted
    assert total(world) == 0 and not ok(world.get(f"{C}/posts/{q['id']}"))["answered"]


def test_answering_my_own_question_earns_nothing(world):
    q = ok(_post(world, kind="question", text="Why is V = I R?"))
    cid = ok(world.post(f"{C}/posts/{q['id']}/comments", json={"text": "I found it"}))[0]["id"]
    ok(world.post(f"{C}/posts/{q['id']}/comments/{cid}/answer"))
    assert total(world) == 0


def test_posting_a_lot_earns_little_and_helping_earns(world):
    ids = [ok(_post(world, lesson=f"Ohm {i}"))["id"] for i in range(4)]
    assert total(world) == 10                                                          # two a day count
    for uid in ("u2", "u3", "u4"):
        as_user(world, uid)
        ok(world.post(f"{C}/posts/{ids[0]}/helpful"))
    as_user(world, "u1")
    assert total(world) == 10 + 3 * 2 + 15                                             # three students found it helpful
    as_user(world, "u4")
    ok(world.post(f"{C}/posts/{ids[0]}/helpful"))                                      # one takes it back
    as_user(world, "u1")
    assert total(world) == 10 + 2 * 2
    ok(world.post(f"{C}/posts/{ids[0]}/helpful"))                                      # my own "helpful" proves nothing
    assert total(world) == 10 + 2 * 2


def test_editing_keeps_the_rules(world):
    p = ok(_post(world))
    changed = ok(world.patch(f"{C}/posts/{p['id']}", json={"text": "A better explanation of the same law, longer.", "topic_id": NEWTON}))
    assert changed["edited"] and changed["topic_id"] == NEWTON and changed["lesson"] == p["lesson"]
    assert world.patch(f"{C}/posts/{p['id']}", json={"text": "x"}).status_code == 422
    assert world.patch(f"{C}/posts/{p['id']}", json={"text": "this is shit and long enough to be saved"}).status_code == 422
    as_user(world, "u2")
    assert world.patch(f"{C}/posts/{p['id']}", json={"text": "I change what others wrote, ha ha ha."}).status_code == 403


def test_saying_it_is_wrong_does_not_hide_it(world, rings):
    p = ok(_post(world))
    for uid in ("u2", "u3", "u4", "u5"):
        as_user(world, uid)
        assert not ok(world.post(f"{C}/posts/{p['id']}/report", json={"reason": "wrong"}))["hidden"]
    for uid in ("u6", "u7", "u8"):
        as_user(world, uid)
        r = ok(world.post(f"{C}/posts/{p['id']}/report", json={"reason": "rude"}))
    assert r["hidden"]
    as_user(world, "u1")
    assert ok(world.get(f"{C}/posts/{p['id']}"))["hidden_why"] == "reports"
    assert ok(world.get(f"{P}/users/me/inbox"))["items"][0]["kind"] == "moderation"


def test_a_reported_comment_disappears_for_the_others(world):
    p = ok(_post(world))
    as_user(world, "u2")
    cid = ok(world.post(f"{C}/posts/{p['id']}/comments", json={"text": "spam spam"}))[0]["id"]
    assert world.post(f"{C}/posts/{p['id']}/comments/{cid}/report", json={}).status_code == 422
    for uid in ("u3", "u4", "u5"):
        as_user(world, uid)
        ok(world.post(f"{C}/posts/{p['id']}/comments/{cid}/report", json={"reason": "spam"}))
    assert ok(world.get(f"{C}/posts/{p['id']}/comments")) == []


# ----------------------------------------------------------------------------- the teacher moderates their own students
@pytest.fixture
def klass(school, monkeypatch):  # noqa: F811
    """u1 and u2 in t1's physics class of the same grade; both posted."""
    from app.api.routes import community as community_route
    monkeypatch.setattr(community_route, "today_in_tz", lambda tz=None, now=None: TODAY)
    for u in ("u1", "u2"):
        ok(join(school, u), 201)
        school.fake.users[u].update(academic_level="secondary", academic_year="year_3")
    as_user(school, "u1")
    school.post_id = ok(_post(school))["id"]
    school.url = f"{P}/teacher/classes/{school.cls}/community"
    return school


def act(s, action, text="", pid=None, cid=None, code=200):
    as_user(s, "t1")
    return ok(s.post(f"{s.url}/{pid or s.post_id}", json={"action": action, "text": text, "comment_id": cid}), code)


def test_a_teacher_recommends_corrects_hides_and_restores(klass, rings):
    s = klass
    act(s, "pick")
    act(s, "pick")                                                                     # twice is once
    act(s, "correct", "The unit is ohm, not volt.")
    as_user(s, "u2")
    p = ok(s.get(f"{C}/posts?only=picked"))["posts"][0]
    assert p["pick"]["teacher"] == "Mr Samir" and p["correction"]["text"].startswith("The unit")
    as_user(s, "u1")
    assert total(s) == 5 + 30
    ok(s.patch(f"{C}/posts/{s.post_id}", json={"text": "Something completely different from what the teacher read."}))
    assert total(s) == 5                                                               # the recommendation was for the other text
    act(s, "hide", "Copied from a book")
    as_user(s, "u2")
    assert s.get(f"{C}/posts/{s.post_id}").status_code == 404
    as_user(s, "u1")
    assert ok(s.get(f"{C}/posts/{s.post_id}"))["hidden_why"] == "Copied from a book"
    for u in ("u2", "u3", "u4"):
        as_user(s, u)
        s.post(f"{C}/posts/{s.post_id}/report", json={"reason": "spam"})
    act(s, "restore")
    as_user(s, "u2")
    assert not ok(s.get(f"{C}/posts/{s.post_id}"))["hidden"]
    ok(s.post(f"{C}/posts/{s.post_id}/report", json={"reason": "spam"}))               # the teacher has looked at this one's report
    assert store.get(f"community/secondary:year_3/posts/{s.post_id}")["reporters"] == []


def test_reported_posts_come_first_and_only_the_classs_own(klass):
    s = klass
    as_user(s, "u2")
    ok(_post(s, lesson="Ohm newer"))
    maths = ok(_post(s, lesson="Equations", subject_slug="math"))["id"]
    ok(s.post(f"{C}/posts/{s.post_id}/report", json={"reason": "wrong"}))
    as_user(s, "u9")                                                                   # same grade, not in the class
    stranger = ok(_post(s, lesson="Ohm stranger"))["id"]
    as_user(s, "t1")
    seen = ok(s.get(s.url))
    assert [p["lesson"] for p in seen["posts"]] == [store.get(f"community/secondary:year_3/posts/{s.post_id}")["lesson"], "Ohm newer"]
    assert seen["to_look"] == 1 and seen["posts"][0]["reports"] == {"wrong": 1} and {c["posts"] for c in seen["contributors"]} == {1}
    for pid in (maths, stranger):
        act(s, "hide", pid=pid, code=404)
    s.fake.users["t2"] = {"language": "en", "full_name": "Other", "role": "teacher"}
    as_user(s, "t2")
    assert s.get(s.url).status_code == 404 and s.post(f"{s.url}/{s.post_id}", json={"action": "hide"}).status_code == 404
    as_user(s, "u1")
    ok(s.delete(f"{P}/classes/{s.cls}"))                                               # leaving the class ends it
    as_user(s, "t1")
    assert all(p["id"] != s.post_id for p in ok(s.get(s.url))["posts"])


# ----------------------------------------------------------------------------- points for getting better
def test_fixing_a_weak_topic_is_worth_a_lot_once(help_):
    add_paper("u1", 0.0, 3)
    as_user(help_, "u1")
    assert total(help_) == 0
    good = [add_paper("u1", 1.0, 2, title="B", source="student_upload"), add_paper("u1", 1.0, 1, title="C", source="student_upload")]
    assert store.get(f"users/u1/topic_states/{OHM}")["status"] == "resolved"
    assert total(help_) == 25
    board = ok(help_.get(f"{P}/leaderboard?by=progress"))
    assert board["entries"][0]["score"] == 25 and ok(help_.get(f"{P}/leaderboard?by=community"))["entries"] == []
    for aid in good:
        academic.remove("u1", aid)                                                     # the proof is gone, so is the award
    assert total(help_) == 0


def test_old_results_that_come_in_late_earn_nothing(help_):
    add_paper("u1", 0.0, 60)
    add_paper("u1", 1.0, 50, title="B", source="student_upload"), add_paper("u1", 1.0, 40, title="C", source="student_upload")
    as_user(help_, "u1")
    assert store.get(f"users/u1/topic_states/{OHM}")["status"] == "resolved" and total(help_) == 0


def test_a_better_paper_counts_only_when_a_teacher_marked_it(help_):
    as_user(help_, "u1")
    for d, sc in ((30, 0.4), (20, 0.4)):
        add_paper("u1", sc, d, title=f"old{d}", topic=NEWTON)
    up = add_paper("u1", 0.9, 1, source="student_upload", title="typed by myself", topic=NEWTON)
    academic.remove("u1", up)
    before = total(help_)
    aid = add_paper("u1", 0.55, 0, title="now", topic=NEWTON)
    assert total(help_) - before == 20                                                 # 15% above the usual 40%
    academic.record("u1", {"kind": "exam", "source": "teacher", "verified": "teacher", "subject_slug": "physics", "title": "now", "at": now_utc()},
                    [{"question": "now0", "score": 0.4, "topic_ids": [NEWTON]}], aid)    # the mark was corrected
    assert total(help_) == before


def test_ticking_many_lectures_is_not_a_way_up(world):
    eid = add_physics(world)
    for d in range(1, 10):
        finish_lecture(world, eid, f"2026-11-{d + 10}")
    assert total(world) == 60                                                          # six a day


def test_studying_on_five_days_of_a_week(world):
    sat = date(2026, 11, 28)
    for k in range(5):
        assert points.award("u1", f"t{k}", 6, "review_done", sat + timedelta(days=k), "physics")
    world.state["today"] = sat + timedelta(days=4)
    me = ok(world.get(f"{P}/me/points"))
    assert me["total"] == 30 + 20 and me["study_days"] == 5
    points.revoke("u1", "t4")
    assert ok(world.get(f"{P}/me/points"))["total"] == 24                              # four days are not five


def test_boards_by_month_subject_and_class(klass):
    s = klass
    as_user(s, "u2")
    points.award("u2", "a", 10, "review_done", None, "physics")
    points.award("u2", "b", 50, "review_done", None, "math")
    points.award("u9", "c", 99, "review_done", None, "physics")
    s.fake.users["u9"] = {"full_name": "Far Away", "academic_level": "prep", "academic_year": "year_1"}
    points.refresh_card("u9")
    get = lambda **q: {e["uid"]: e["score"] for e in ok(s.get(f"{P}/leaderboard", params=q))["entries"]}  # noqa: E731
    assert get(period="month")["u2"] == 60 and "u9" not in get(period="month") and get(scope="all", period="month")["u9"] == 99
    assert get(subject="physics")["u2"] == 10
    assert set(get(scope="class", class_id=s.cls)) == {"u1", "u2"}
    as_user(s, "u9")
    assert s.get(f"{P}/leaderboard", params={"scope": "class", "class_id": s.cls}).status_code == 404
    as_user(s, "t1")
    assert [r["student"] for r in ok(s.get(f"{P}/teacher/classes/{s.cls}/ranking?by=learning"))] == ["u2"]


def test_the_sums_can_be_rebuilt_from_the_log(world):
    points.award("u1", "a", 10, "review_done", None, "physics"), points.award("u1", "b", 10, "best_answer", None, "math")
    before = [store.get(f"leaderboard/u1"), store.list("leaderboard_weeks"), store.list("leaderboard_months")]
    store.set("leaderboard/u1", {"total": 999}, merge=True)
    points.rebuild("u1")
    after = [store.get(f"leaderboard/u1"), store.list("leaderboard_weeks"), store.list("leaderboard_months")]
    strip = lambda x: {k: v for k, v in x.items() if k != "updated_at"}  # noqa: E731
    assert strip(before[0]) == strip(after[0]) and [list(map(strip, x)) for x in before[1:]] == [list(map(strip, x)) for x in after[1:]]


def test_badges_grow_with_what_was_done_and_are_told_once(world, rings):
    points.award("u1", "fixed:a:2026-11-30", 25, "topic_fixed")
    points.revoke("u1", "fixed:a:2026-11-30"), points.award("u1", "fixed:a:2026-11-30", 25, "topic_fixed")
    b = {x["key"]: x for x in ok(world.get(f"{P}/me/points"))["badges"]}
    assert b["fixer"] == {"key": "fixer", "level": 1, "count": 1, "next": 5} and b["helper"]["level"] == 0
    assert [i["kind"] for i in ok(world.get(f"{P}/users/me/inbox"))["items"]] == ["badge"]


# ----------------------------------------------------------------------------- the inbox and the phone
def test_what_rings_what_waits_and_what_is_only_kept(world, monkeypatch):
    rung = []
    monkeypatch.setattr(notification_service, "send_to_user", lambda uid, tokens, title, body, data=None: rung.append(title) or 1)
    world.fake.users["u1"]["fcm_tokens"] = ["t"]
    night, morning = datetime(2026, 12, 17, 22, 30, tzinfo=timezone.utc), datetime(2026, 12, 18, 7, 0, tzinfo=timezone.utc)
    tell = lambda n, **k: notification_service.tell("u1", (n, "x"), (n, "x"), **{"kind": "marked", **k})  # noqa: E731
    monkeypatch.setattr(notification_service, "now_utc", lambda: night)
    tell("low", level="low"), tell("first"), tell("second"), tell("exam", level="urgent", kind="class_work")
    assert rung == ["exam"]
    assert notification_service.release() == 0 and rung == ["exam"]                    # still night
    assert notification_service.release(morning) == 1 and rung[-1] == "2 new notifications"
    assert notification_service.release(morning) == 0
    monkeypatch.setattr(notification_service, "now_utc", lambda: morning)
    ok(world.put(f"{P}/users/me/notify", json={"results": False, "nonsense": True}))
    assert ok(world.get(f"{P}/users/me/notify"))["results"] is False and "nonsense" not in ok(world.get(f"{P}/users/me/notify"))
    n = len(rung)
    tell("quiet"), tell("once", key="k"), tell("once", key="k")
    assert len(rung) == n                                                              # switched off: kept, never rings
    box = ok(world.get(f"{P}/users/me/inbox"))
    assert len(box["items"]) == box["unseen"] == 6
    ok(world.post(f"{P}/users/me/inbox/seen"))
    assert ok(world.get(f"{P}/users/me/inbox"))["unseen"] == 0


def test_a_teacher_has_other_groups_than_a_student(school):
    as_user(school, "t1")
    assert set(ok(school.get(f"{P}/users/me/notify"))) == {"sessions", "results", "messages", "community"}
    as_user(school, "u1")
    assert "work" in ok(school.get(f"{P}/users/me/notify"))


def test_a_session_that_closes_soon_is_reminded_once(klass, rings):
    s = klass
    s.fake.users["u1"]["fcm_tokens"] = ["t"]
    as_user(s, "t1")
    tid = ok(s.post(f"{P}/teacher/classes/{s.cls}/sessions", json={"topic_id": OHM, "type": "test", "due_at": (now_utc() + timedelta(days=3)).isoformat()}), 201)["id"]
    rings.clear()
    ai_tasks.tick()
    assert rings == []
    store.set(f"ai_tasks/{tid}", {"starts_at": now_utc() - timedelta(days=2), "due_at": now_utc() + timedelta(hours=5)}, merge=True)
    ai_tasks.tick(), ai_tasks.tick()
    assert [r[1] for r in rings if r[0] == "u1"] == ["Your session closes within a day"]


def test_a_moved_lecture_is_told(klass, rings, monkeypatch):
    from app.services import classroom, schedule_service
    monkeypatch.setattr(classroom, "today_in_tz", lambda tz_name, now_utc=None: TODAY)  # called like the real one: a time zone is needed
    assert schedule_service.today_in_tz(None)
    s = klass
    as_user(s, "t1")
    url = f"{P}/teacher/classes/{s.cls}/lectures"
    day = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731
    lid = ok(s.post(url, json={"lecture_date": day(3), "title": "Forces"}), 201)["id"]
    ok(s.put(f"{url}/{lid}", json={"lecture_date": day(3), "title": "Forces 2"}))
    assert not [i for i in notification_service.inbox("u1")["items"] if i["kind"] == "schedule"]
    ok(s.put(f"{url}/{lid}", json={"lecture_date": day(5), "title": "Forces 2"}))
    assert [i["body"] for i in notification_service.inbox("u1")["items"] if i["kind"] == "schedule"] == ["Forces 2: 7/12"]


# ----------------------------------------------------------------------------- one report for everybody
def test_the_same_report_for_the_student_the_parent_and_the_teacher(klass):
    s = klass
    add_paper("u1", 0.3, 0, title="Bad"), add_paper("u1", 0.1, 0, title="SECRET", subject="math", topic="math.algebra.quadratics")
    as_user(s, "u1")
    mine = ok(s.get(f"{P}/students/me/report"))
    assert {r["title"] for r in mine["results"]} == {"Bad", "SECRET"} and mine["mistakes"] == [{"mistake": "calculation", "count": 6}]
    assert len(mine["hardest"]) == 5 and len(mine["history"]) == 6 and mine["history"][-1]["average"] == mine["average"]
    assert any("best next step" in a for a in mine["advice"])                          # spoken to the student
    as_user(s, "t1")
    his = ok(s.get(f"{P}/students/u1/report"))
    assert {r["title"] for r in his["results"]} == {"Bad"} and "SECRET" not in s.get(f"{P}/students/u1/report").text
    assert "SECRET" not in s.get(f"{P}/students/u1/report?subject=math").text
    assert any("AI session" in a for a in his["advice"])                               # ...and to the teacher
    as_user(s, "u2")
    assert s.get(f"{P}/students/u1/report").status_code == 404


def test_the_report_of_a_class(klass):
    s = klass
    for u, old, new in (("u1", 0.3, 0.8), ("u2", 0.9, 0.5)):
        add_paper(u, old, 32, title="Old"), add_paper(u, new, 0, title="New", topic=NEWTON)
    as_user(s, "t1")
    r = ok(s.get(f"{P}/teacher/classes/{s.cls}/report?period=month"))
    assert r["students"] == 2 and r["active"] == 2 and r["average"] == 0.65
    if (date.today() - timedelta(days=32)).month == (date.today().replace(day=1) - timedelta(days=1)).month:
        assert [p["student"] for p in r["improved"]] == ["u1"] and [p["student"] for p in r["falling"]] == ["u2"]
    assert r["topics"][0]["topic_id"] == NEWTON and r["questions"] == [] and r["mistakes"][0]["mistake"] == "calculation"
    s.fake.users["t2"] = {"language": "en", "full_name": "Other", "role": "teacher"}
    as_user(s, "t2")
    assert s.get(f"{P}/teacher/classes/{s.cls}/report").status_code == 404


def test_on_friday_the_active_students_hear_about_their_report(help_, rings):
    friday = datetime(2026, 12, 18, 17, 0, tzinfo=timezone.utc)                        # 19:00 in Cairo
    points.award("u1", "a", 6, "review_done")
    assert family.students_tick(friday - timedelta(days=1)) == 0
    assert family.students_tick(friday) == 1 and family.students_tick(friday) == 0
    item = notification_service.inbox("u1")["items"][0]
    assert item["kind"] == "report" and item["route"] == "/report"


def test_nothing_is_left_after_the_account_is_deleted(klass):
    s = klass
    act(s, "pick")
    as_user(s, "u2")
    ok(s.post(f"{C}/posts/{s.post_id}/comments", json={"text": "Thanks"}))
    community.erase_user("u2", "secondary:year_3"), points.erase("u2")
    assert store.list(f"community/secondary:year_3/posts/{s.post_id}/comments") == []
    community.erase_user("u1", "secondary:year_3"), points.erase("u1")
    assert store.list("community/secondary:year_3/posts") == []
    assert not [r for c in ("leaderboard_weeks", "leaderboard_months") for r in store.list(c) if r["uid"] in ("u1", "u2")]
    assert class_work.later
