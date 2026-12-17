"""Points & leaderboard, spaced review, weak spots, catch-up plan and the community, end to end
over the in-memory Firestore stand-ins (FakeDB for lectures, MemoryStore for the new features)."""
from datetime import date, timedelta

import pytest

from tests.test_api_v2 import TODAY, add_physics, api  # noqa: F401 - the fixture is reused

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64


@pytest.fixture()
def world(api, monkeypatch):  # noqa: F811
    from app.api.routes import community as community_route
    from app.api.routes import learning
    from app.services import points

    state = {"today": TODAY}
    for mod in (learning, community_route, points):
        monkeypatch.setattr(mod, "today_in_tz", lambda tz=None, now=None: state["today"])
    api.fake.users["u1"].update({"full_name": "Ahmed Elsayed", "academic_level": "secondary",
                                 "academic_year": "year_3"})
    api.fake.list_lecture_ids_with_notes = lambda uid: set()
    api.state = state
    return api


def as_user(api, uid, name="Mona Ali", year="year_3"):
    from app.core.security import CurrentUser, get_current_user
    from app.main import app
    api.fake.users.setdefault(uid, {"language": "en", "timezone": "Africa/Cairo", "full_name": name,
                                    "academic_level": "secondary", "academic_year": year})
    app.dependency_overrides[get_current_user] = lambda: CurrentUser({"uid": uid, "email": f"{uid}@x.y"})


def finish_lecture(api, eid, d="2026-11-30"):
    lec = api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": d}).json()
    api.patch(f"/api/v1/subjects/{eid}/lectures/{lec['id']}", json={"watch_done": True, "homework_done": True})
    return lec["id"]


# ----------------------------------------------------------------------------- points
def test_points_follow_lectures_and_cannot_be_farmed(world):
    eid = add_physics(world)
    lid = finish_lecture(world, eid)
    me = world.get("/api/v1/me/points").json()
    assert me["total"] == 10 and me["week_points"] == 10 and me["rank_in_grade"] == 1
    assert me["tier"]["key"] == "seed" and 0 < me["tier"]["progress"] < 1
    # un-tick and re-tick: still only 10
    world.patch(f"/api/v1/subjects/{eid}/lectures/{lid}", json={"homework_done": False})
    assert world.get("/api/v1/me/points").json()["total"] == 0
    world.patch(f"/api/v1/subjects/{eid}/lectures/{lid}", json={"homework_done": True})
    assert world.get("/api/v1/me/points").json()["total"] == 10
    # deleting the lecture takes the points back
    world.delete(f"/api/v1/subjects/{eid}/lectures/{lid}")
    assert world.get("/api/v1/me/points").json()["total"] == 0


def test_leaderboard_by_grade_week_and_hiding(world):
    eid = add_physics(world)
    finish_lecture(world, eid)
    finish_lecture(world, eid, "2026-12-01")
    as_user(world, "u2", "Mona Ali")
    e2 = add_physics(world)
    finish_lecture(world, e2)
    as_user(world, "u3", "Omar Zaki", year="year_1")  # another grade
    e3 = add_physics(world)
    for d in ("2026-11-30", "2026-12-01", "2026-12-02"):
        finish_lecture(world, e3, d)

    as_user(world, "u2")
    board = world.get("/api/v1/leaderboard?scope=grade&period=week").json()
    assert [e["name"] for e in board["entries"]] == ["Ahmed E.", "Mona A."]
    assert board["me"]["rank"] == 2 and board["entries"][1]["is_me"]
    everyone = world.get("/api/v1/leaderboard?scope=all&period=all").json()
    assert everyone["entries"][0]["name"] == "Omar Z." and everyone["entries"][0]["score"] == 30

    as_user(world, "u1")
    assert world.patch("/api/v1/me/leaderboard", json={"hidden": True}).json()["hidden"]
    as_user(world, "u2")
    board = world.get("/api/v1/leaderboard?scope=grade&period=week").json()
    assert [e["name"] for e in board["entries"]] == ["Mona A."] and board["me"]["rank"] == 2  # place kept


def test_tiers():
    from app.services.points import tier_for
    assert tier_for(0)["key"] == "seed"
    assert tier_for(150)["key"] == "explorer" and tier_for(150)["progress"] == 0.25
    assert tier_for(10_000)["key"] == "legend" and tier_for(10_000)["next_min"] is None


# ----------------------------------------------------------------------------- spaced review
def test_spaced_review_schedule(world):
    eid = add_physics(world)
    lid = finish_lecture(world, eid)
    lec = world.fake.get_lecture("u1", eid, lid)
    assert lec["review_step"] == 0 and lec["review_due"] == "2026-12-03"
    assert world.get("/api/v1/reviews/due").json() == {"due": [], "needs_material": 0}   # not due yet

    world.state["today"] = date(2026, 12, 3)
    # due, but nothing of the student's own to review: it waits, and the app is told to ask for notes
    assert world.get("/api/v1/reviews/due").json() == {"due": [], "needs_material": 1}
    world.fake.list_lecture_ids_with_notes = lambda uid: {f"{eid}__{lid}"}  # the real key format
    from app.services import firestore_service as real0
    real0.list_lecture_ids_with_notes = world.fake.list_lecture_ids_with_notes
    due = world.get("/api/v1/reviews/due").json()
    assert [d["lecture_id"] for d in due["due"]] == [lid] and due["needs_material"] == 0

    # nothing written about the lecture: self-rating mode
    world.fake.get_lecture_explain = lambda uid, e, l: {"messages": []}
    world.fake.get_lecture_notes = lambda uid, e, l: {"notes": "", "rules": ""}
    from app.services import firestore_service as real
    real.get_lecture_explain, real.get_lecture_notes = world.fake.get_lecture_explain, world.fake.get_lecture_notes
    assert world.post(f"/api/v1/subjects/{eid}/lectures/{lid}/review/questions").json()["mode"] == "self"

    r = world.post(f"/api/v1/subjects/{eid}/lectures/{lid}/review/complete", json={"score": 1}).json()
    assert r == {"next_due": "2026-12-06", "step": 1, "interval_days": 3, "points": 10}
    # the same review again gives no extra points
    assert world.post(f"/api/v1/subjects/{eid}/lectures/{lid}/review/complete",
                      json={"score": 1}).json()["points"] == 0
    # forgetting sends it back to tomorrow
    world.state["today"] = date(2026, 12, 9)
    r = world.post(f"/api/v1/subjects/{eid}/lectures/{lid}/review/complete", json={"score": 0.2}).json()
    assert r["step"] == 0 and r["next_due"] == "2026-12-10"
    # un-finishing the lecture removes it from reviews
    world.patch(f"/api/v1/subjects/{eid}/lectures/{lid}", json={"homework_done": False})
    assert world.fake.get_lecture("u1", eid, lid)["review_due"] is None


def test_review_questions_come_from_my_own_material(world, monkeypatch):
    from app.api.routes import learning
    from app.services import firestore_service as real
    eid = add_physics(world)
    lid = finish_lecture(world, eid)
    seen = {}
    monkeypatch.setattr(real, "get_lecture_explain", lambda uid, e, l: {"messages": [
        {"role": "user", "content": "Ohm's law: V = I R"}, {"role": "model", "content": "Right!"}]})
    monkeypatch.setattr(real, "get_lecture_notes", lambda uid, e, l: {"notes": "R grows with length", "rules": ""})

    def fake_q(**kw):
        seen.update(kw)
        return ["What is V?", "Why does R grow?", "An example?", "A fourth?"]
    monkeypatch.setattr(learning, "lecture_quiz_questions", fake_q)
    r = world.post(f"/api/v1/subjects/{eid}/lectures/{lid}/review/questions").json()
    assert r == {"mode": "quiz", "questions": ["What is V?", "Why does R grow?", "An example?"]}
    assert "R grows with length" in seen["history"][0]["content"]


# ----------------------------------------------------------------------------- weak spots
def test_weak_spots_are_recorded_and_fixed_by_two_right_answers(world, monkeypatch):
    from app.api.routes import learning
    from app.services import firestore_service as real
    eid = add_physics(world)
    lid = finish_lecture(world, eid)
    monkeypatch.setattr(real, "get_lecture_explain", lambda uid, e, l: {"messages": []})
    monkeypatch.setattr(real, "get_lecture_notes", lambda uid, e, l: {"notes": "", "rules": ""})
    monkeypatch.setattr(learning, "lecture_quiz_grade", lambda **kw: ("wrong", "V = I x R"))
    r = world.post(f"/api/v1/subjects/{eid}/lectures/{lid}/review/grade",
                   json={"question": "What is V?", "answer": "no idea"}).json()
    assert r["verdict"] == "wrong"
    ws = world.get("/api/v1/weak-spots").json()
    assert ws["subjects"][0]["count"] == 1 and ws["subjects"][0]["subject_name"] == "Physics"
    spot = ws["spots"][0]
    assert spot["question"] == "What is V?" and spot["feedback"] == "V = I x R" and spot["needed"] == 2

    verdicts = iter([("correct", "Yes"), ("wrong", "No"), ("correct", "Yes"), ("correct", "Yes!")])
    monkeypatch.setattr(learning, "lecture_quiz_grade", lambda **kw: next(verdicts))
    url = f"/api/v1/weak-spots/{spot['id']}/answer"
    assert world.post(url, json={"answer": "V = IR"}).json()["hits"] == 1
    assert world.post(url, json={"answer": "?"}).json()["hits"] == 0      # a miss resets
    assert not world.post(url, json={"answer": "V = IR"}).json()["resolved"]
    last = world.post(url, json={"answer": "V = IR"}).json()
    assert last["resolved"] and last["points"] == 5
    assert world.get("/api/v1/weak-spots").json()["spots"] == []


def test_quiz_misses_become_weak_spots_and_quiz_gives_points(world, monkeypatch):
    from app.api.routes import lecture_study as ls
    from app.models.ai import QuizState
    monkeypatch.setattr(ls.db, "append_lecture_explain_message", lambda *a: None)
    monkeypatch.setattr(ls.db, "save_lecture_explain_quiz", lambda *a: None)
    monkeypatch.setattr(ls.plan_sync, "complete_lecture", lambda *a, **k: False)
    verdicts = iter([("partial", "Almost"), ("correct", "Yes")])
    monkeypatch.setattr(ls, "lecture_quiz_grade", lambda **kw: next(verdicts))
    quiz = QuizState(questions=["q1", "q2"], explain_messages=1)
    r1 = ls._quiz_answer({"subject_name": "Physics", "subject_slug": "physics"}, {"title": "L"}, "en", "u1",
                         "e1", "l1", [], quiz, "a1")
    ls._quiz_answer({"subject_name": "Physics", "subject_slug": "physics"}, {"title": "L"}, "en", "u1",
                    "e1", "l1", [], r1.quiz, "a2")
    from app.services import points, weak_spots
    assert [s["question"] for s in weak_spots.list_open("u1")] == ["q1"]
    assert points.store.get("users/u1/points_log/quiz:l1")["points"] == 6  # 1.5 x 4


# ----------------------------------------------------------------------------- catch-up
def test_catch_up_plan_spreads_overdue_work_and_tracks_progress(world):
    eid = add_physics(world)
    world.fake.users["u1"]["availability"] = {"weekday_hours": 1, "weekend_hours": 1, "off_days": []}
    lids = []
    for d in ("2026-11-16", "2026-11-19", "2026-11-23", "2026-11-26"):
        lids.append(world.post(f"/api/v1/subjects/{eid}/lectures",
                               json={"type": "online", "lecture_date": d, "duration_min": 40,
                                     "homework_min": 20}).json()["id"])
    st = world.get("/api/v1/catch-up").json()
    assert st["behind"] and st["overdue_items"] == 8 and st["plan"] is None

    plan = world.post("/api/v1/catch-up", json={"days": 5}).json()["plan"]
    days = plan["days"]
    assert days[0]["date"] == "2026-12-02"
    assert all(d["minutes"] <= 60 for d in days)          # 1 h a day, 30% kept free -> 42 min, min 1 item
    assert sum(len(d["items"]) for d in days) == 8
    first = days[0]["items"][0]
    assert first["lecture_id"] == lids[0] and first["kind"] == "watch" and not first["done"]

    # ticking anywhere counts here too
    world.patch(f"/api/v1/subjects/{eid}/lectures/{lids[0]}", json={"watch_done": True})
    plan = world.get("/api/v1/catch-up").json()["plan"]
    assert plan["done_items"] == 1 and plan["days"][0]["items"][0]["done"]

    for lid in lids:
        world.patch(f"/api/v1/subjects/{eid}/lectures/{lid}", json={"watch_done": True, "homework_done": True})
    done = world.get("/api/v1/catch-up").json()
    assert not done["behind"] and done["plan"]["completed"] and done["plan"]["points_earned"] == 50
    assert world.get("/api/v1/catch-up").json()["plan"]["points_earned"] == 0  # once
    assert world.delete("/api/v1/catch-up").status_code == 200
    assert world.get("/api/v1/catch-up").json()["plan"] is None


# ----------------------------------------------------------------------------- community
def _post(api, **kw):
    body = {"subject_slug": "physics", "lesson": "Ohm's law", "kind": "summary",
            "text": "V = I R. Resistance grows with the wire's length and falls with its area.", **kw}
    return api.post("/api/v1/community/posts", json=body)


def test_upload_rules(world):
    ok = world.post("/api/v1/community/files", files={"file": ("notes.png", PNG, "image/png")})
    assert ok.status_code == 200 and ok.json()["type"] == "image" and ok.json()["url"].endswith(ok.json()["id"])
    pdf = world.post("/api/v1/community/files", files={"file": ("sum.pdf", PDF, "application/pdf")}).json()
    assert pdf["type"] == "pdf" and pdf["name"] == "sum.pdf"
    # the bytes decide, not the name or the declared type
    bad = world.post("/api/v1/community/files", files={"file": ("evil.png", b"<script>x</script>", "image/png")})
    assert bad.status_code == 415
    got = world.get(ok.json()["url"])
    assert got.status_code == 200 and got.content == PNG and got.headers["content-type"] == "image/png"
    assert world.get("/api/v1/community/files/" + "0" * 32).status_code == 404
    assert world.get("/api/v1/community/files/../../etc").status_code == 404


def test_posting_feed_helpful_comments_and_grades_are_separate(world):
    up = world.post("/api/v1/community/files", files={"file": ("p.png", PNG, "image/png")}).json()
    r = _post(world, text="", attachment_ids=[up["id"]])
    assert r.status_code == 200, r.text
    post = r.json()
    assert post["author"]["name"] == "Ahmed E." and post["is_mine"] and post["attachments"][0]["type"] == "image"
    assert world.get("/api/v1/me/points").json()["total"] == 5        # publishing earns little; helping earns
    # an attachment can only be used once, and must be mine
    assert _post(world, attachment_ids=[up["id"]]).status_code == 422
    assert _post(world, text="too short").status_code == 422
    assert _post(world, subject_slug="nope").status_code == 422

    as_user(world, "u2")
    feed = world.get("/api/v1/community/posts").json()["posts"]
    assert [p["id"] for p in feed] == [post["id"]] and not feed[0]["is_mine"]
    assert world.get("/api/v1/community/posts?subject=math").json()["posts"] == []
    assert len(world.get("/api/v1/community/posts?q=ohm").json()["posts"]) == 1
    h = world.post(f"/api/v1/community/posts/{post['id']}/helpful").json()
    assert h == {"i_found_helpful": True, "helpful_count": 1}
    comments = world.post(f"/api/v1/community/posts/{post['id']}/comments", json={"text": "Thanks!"}).json()
    assert comments[0]["author_name"] == "Mona A." and comments[0]["is_mine"]

    as_user(world, "u3", "Omar Zaki", year="year_1")
    assert world.get("/api/v1/community/posts").json()["posts"] == []  # other grade, other community

    as_user(world, "u1")
    assert world.get("/api/v1/me/points").json()["total"] == 7  # +2 helpful
    got = world.get(f"/api/v1/community/posts/{post['id']}").json()
    assert got["helpful_count"] == 1 and got["comment_count"] == 1
    # the author can remove comments on their post, and delete the post (points go back)
    cid = comments[0]["id"]
    assert world.delete(f"/api/v1/community/posts/{post['id']}/comments/{cid}").json() == []
    assert world.delete(f"/api/v1/community/posts/{post['id']}").status_code == 200
    assert world.get("/api/v1/me/points").json()["total"] == 2


def test_weekly_vote_rules_winner_and_hall_of_fame(world):
    a = _post(world).json()                                   # u1's post
    as_user(world, "u2")
    b = _post(world, lesson="Ohm 2").json()                   # u2's post
    assert world.post(f"/api/v1/community/posts/{b['id']}/vote").status_code == 422   # not my own
    v = world.post(f"/api/v1/community/posts/{a['id']}/vote").json()
    assert v == {"i_voted": True, "votes_this_week": 1}
    as_user(world, "u3", "Omar Zaki")
    world.post(f"/api/v1/community/posts/{b['id']}/vote")
    world.post(f"/api/v1/community/posts/{a['id']}/vote")     # moves u3's vote: b 0, a 2
    best = world.get("/api/v1/community/best").json()
    race = best["race"][0]
    assert race["subject_slug"] == "physics" and [p["votes_this_week"] for p in race["posts"]] == [2]
    assert race["my_vote"] == a["id"]
    assert world.post(f"/api/v1/community/posts/{a['id']}/vote").json()["i_voted"] is False  # toggled off
    world.post(f"/api/v1/community/posts/{a['id']}/vote")

    # next week: last week's winner is frozen once, gets points and a badge
    world.state["today"] = TODAY + timedelta(days=7)
    best = world.get("/api/v1/community/best").json()
    assert best["race"] == [] and best["last_week"][0]["post_id"] == a["id"] and best["last_week"][0]["votes"] == 2
    world.get("/api/v1/community/best")
    as_user(world, "u1")
    log = world.get("/api/v1/me/points").json()
    assert log["total"] == 5 + 3 + 3 + 60   # post + 2 votes + winner (u3's moved vote was taken back)
    assert world.get(f"/api/v1/community/posts/{a['id']}").json()["badges"][0]["type"] == "weekly_winner"


def test_three_reports_hide_a_post(world):
    p = _post(world).json()
    assert world.post(f"/api/v1/community/posts/{p['id']}/report", json={}).status_code == 422  # own post
    for uid in ("u2", "u3", "u4"):
        as_user(world, uid)
        r = world.post(f"/api/v1/community/posts/{p['id']}/report", json={"reason": "spam"}).json()
    assert r["hidden"]
    assert world.get("/api/v1/community/posts").json()["posts"] == []
    assert world.get(f"/api/v1/community/posts/{p['id']}").status_code == 404
    as_user(world, "u1")
    assert world.get(f"/api/v1/community/posts/{p['id']}").json()["hidden"]  # the author still sees it


def test_catch_up_spreads_evenly_over_the_chosen_days(world):
    eid = add_physics(world)
    world.fake.users["u1"]["availability"] = {"weekday_hours": 6, "weekend_hours": 6, "off_days": []}
    for d in ("2026-11-02", "2026-11-05", "2026-11-09", "2026-11-12", "2026-11-16", "2026-11-19"):
        world.post(f"/api/v1/subjects/{eid}/lectures",
                   json={"type": "online", "lecture_date": d, "duration_min": 40, "homework_min": 20})
    # 12 overdue tasks, 6 h a day: before, two days were packed full; now each day gets about 2
    plan = world.post("/api/v1/catch-up", json={"days": 7}).json()["plan"]
    counts = [len(d["items"]) for d in plan["days"]]
    assert 6 <= len(plan["days"]) <= 7 and plan["fits"]
    assert max(counts) <= 2 and sum(counts) == 12
    assert max(d["minutes"] for d in plan["days"]) <= 120


def test_lesson_name_keeps_the_lecture_number(world):
    eid = add_physics(world)
    lec = world.post(f"/api/v1/subjects/{eid}/lectures",
                     json={"type": "online", "lecture_date": "2026-11-30", "title": "Ohm's law"}).json()
    assert lec["title"] == "Lecture 1 · Ohm's law" and lec["lesson_name"] == "Ohm's law"
    r = world.patch(f"/api/v1/subjects/{eid}/lectures/{lec['id']}", json={"title": "Resistance"}).json()
    assert r["title"] == "Lecture 1 · Resistance"
    r = world.patch(f"/api/v1/subjects/{eid}/lectures/{lec['id']}", json={"title": ""}).json()
    assert r["title"] == "Lecture 1" and r["lesson_name"] is None
    task = world.get("/api/v1/home/today").json()["tasks"][0]
    assert task["lecture_title"] == "Lecture 1"


def test_word_filter_and_blocking(world):
    assert _post(world, text="This summary is total shit, but here are the main ideas of the lesson").status_code == 422
    assert _post(world, lesson="درس كسمك").status_code == 422
    from app.services.moderation import contains_blocked
    assert contains_blocked("انت شرموطة") and not contains_blocked("الكستناء مفيدة") and not contains_blocked("Dickens")
    p = _post(world).json()
    as_user(world, "u2")
    world.post(f"/api/v1/community/posts/{p['id']}/comments", json={"text": "nice"})
    assert world.post(f"/api/v1/community/posts/{p['id']}/comments", json={"text": "you bitch"}).status_code == 422
    # u2 blocks u1: u1's posts disappear for u2 ...
    assert world.post("/api/v1/community/users/u1/block").json() == {"blocked": True}
    assert world.get("/api/v1/community/posts").json()["posts"] == []
    assert world.get(f"/api/v1/community/posts/{p['id']}").status_code == 404
    # ... and u2's comments disappear for u1 (both ways)
    as_user(world, "u1")
    assert world.get(f"/api/v1/community/posts/{p['id']}/comments").json() == []
    assert world.post("/api/v1/community/users/u1/block").status_code == 422  # not yourself
    as_user(world, "u2")
    world.delete("/api/v1/community/users/u1/block")
    assert len(world.get("/api/v1/community/posts").json()["posts"]) == 1


def test_account_deletion_removes_community_data_too(world, monkeypatch):
    up = world.post("/api/v1/community/files", files={"file": ("p.png", PNG, "image/png")}).json()
    mine = _post(world, attachment_ids=[up["id"]]).json()
    eid = add_physics(world)
    finish_lecture(world, eid)
    as_user(world, "u2")
    other = _post(world, lesson="Mona's").json()
    as_user(world, "u1")
    world.post(f"/api/v1/community/posts/{other['id']}/comments", json={"text": "thanks!"})
    world.post(f"/api/v1/community/posts/{other['id']}/helpful")
    world.post(f"/api/v1/community/posts/{other['id']}/vote")
    world.post("/api/v1/community/users/u2/block")
    import firebase_admin.auth as fb_auth
    monkeypatch.setattr(fb_auth, "delete_user", lambda uid: None)
    assert world.delete("/api/v1/users/me").status_code == 200

    as_user(world, "u2")
    posts = world.get("/api/v1/community/posts").json()["posts"]
    assert [p["id"] for p in posts] == [other["id"]]          # u1's post is gone, u2 sees again
    assert posts[0]["helpful_count"] == 0 and posts[0]["comment_count"] == 0 and posts[0]["votes_this_week"] == 0
    assert world.get(f"/api/v1/community/files/{up['id']}").status_code == 404
    board = world.get("/api/v1/leaderboard?scope=all&period=all").json()
    assert all(e["uid"] != "u1" for e in board["entries"])
    mem = world.fake  # FakeDB removed u1's own data
    assert "u1" in mem.deleted_users
