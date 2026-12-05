"""End-to-end API flow against an in-memory stand-in for Firestore (no network)."""
import copy
import itertools
from datetime import date

import pytest
from fastapi.testclient import TestClient

TODAY = date(2026, 12, 2)  # Wednesday


class FakeDB:
    def __init__(self):
        self.users, self.subjects, self.lectures = {}, {}, {}
        self.ids = itertools.count(1)
        self.deleted_users = []
        self.plans = {}

    # users
    def get_user(self, uid): return copy.deepcopy(self.users.get(uid))
    def create_or_update_user(self, uid, data):
        self.users.setdefault(uid, {}).update(data); return self.users[uid]
    def set_user_fields(self, uid, data): self.users.setdefault(uid, {}).update(data)
    def add_fcm_token(self, uid, t): self.users.setdefault(uid, {}).setdefault("fcm_tokens", []).append(t)
    def remove_fcm_tokens(self, uid, ts):
        u = self.users.setdefault(uid, {}); u["fcm_tokens"] = [x for x in u.get("fcm_tokens", []) if x not in ts]
    def delete_user_data(self, uid): self.deleted_users.append(uid); self.users.pop(uid, None)

    # subjects
    def create_enrollment(self, uid, doc):
        eid = f"s{next(self.ids)}"; self.subjects[(uid, eid)] = {**doc}; self.lectures[(uid, eid)] = {}; return eid
    def list_enrollments(self, uid):
        return [{**v, "id": k[1]} for k, v in self.subjects.items() if k[0] == uid]
    def get_enrollment(self, uid, eid):
        v = self.subjects.get((uid, eid)); return {**copy.deepcopy(v), "id": eid} if v else None
    def update_enrollment(self, uid, eid, data): self.subjects[(uid, eid)].update(data)
    def delete_enrollment(self, uid, eid): self.subjects.pop((uid, eid)); self.lectures.pop((uid, eid))
    def dismiss_slot(self, uid, eid, key): self.subjects[(uid, eid)].setdefault("dismissed_slots", []).append(key)

    # lectures
    def create_lecture(self, uid, eid, data):
        lid = f"l{next(self.ids)}"; self.lectures[(uid, eid)][lid] = copy.deepcopy(data); return lid
    def list_lectures(self, uid, eid):
        items = [{**copy.deepcopy(v), "id": k} for k, v in self.lectures[(uid, eid)].items()]
        return sorted(items, key=lambda l: l.get("number", 0))
    def list_all_lectures_for_user(self, uid, enrollments=None):
        out = []
        for e in self.list_enrollments(uid):
            for l in self.list_lectures(uid, e["id"]):
                l["enrollment_id"] = e["id"]; l["subject_slug"] = e["subject_slug"]; out.append(l)
        return out
    def get_lecture(self, uid, eid, lid):
        v = self.lectures[(uid, eid)].get(lid); return {**copy.deepcopy(v), "id": lid} if v else None
    def update_lecture(self, uid, eid, lid, data): self.lectures[(uid, eid)][lid].update(data)
    def delete_lecture(self, uid, eid, lid): self.lectures[(uid, eid)].pop(lid)
    # study plans
    def get_study_plan(self, uid, week): return copy.deepcopy(self.plans.get((uid, week)))
    def save_study_plan(self, uid, week, plan): self.plans[(uid, week)] = copy.deepcopy(plan)
    def update_study_plan_task(self, uid, week, task_id, done):
        for t in self.plans[(uid, week)]["tasks"]:
            if t["id"] == task_id: t["is_done"] = done
    def list_lecture_ids_with_notes(self, uid): return set()
    def list_lecture_ids_with_explain(self, uid): return set()


@pytest.fixture()
def api(monkeypatch):
    from app.api.routes import lectures, study_plan, subjects
    from app.core.security import CurrentUser, get_current_user
    from app.main import app
    from app.services import firestore_service as real

    from app.core.rate_limit import limiter
    limiter.reset()  # the in-memory limiter is process-wide: every test starts with a clean slate
    fake = FakeDB()
    for name in [n for n in dir(FakeDB) if not n.startswith("_")]:
        if hasattr(real, name):
            monkeypatch.setattr(real, name, getattr(fake, name))
    monkeypatch.setattr(subjects, "today_in_tz", lambda tz=None, now=None: TODAY)
    monkeypatch.setattr(lectures, "today_in_tz", lambda tz=None, now=None: TODAY)
    monkeypatch.setattr(study_plan, "today_in_tz", lambda tz=None, now=None: TODAY)
    from app.services import plan_sync
    monkeypatch.setattr(plan_sync, "today_in_tz", lambda tz=None, now=None: TODAY)
    app.dependency_overrides[get_current_user] = lambda: CurrentUser({"uid": "u1", "email": "a@b.c"})
    fake.users["u1"] = {"language": "en", "timezone": "Africa/Cairo"}
    client = TestClient(app)
    client.fake = fake
    yield client
    app.dependency_overrides.clear()


def add_physics(api, **kw):
    body = {"subject_name": "Physics", "subject_slug": "physics", "upload_days": [0, 3],
            "offline_days": [5], "start_date": "2026-11-23", **kw}
    r = api.post("/api/v1/subjects", json=body)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_full_student_flow(api):
    eid = add_physics(api)
    # duplicate subject is rejected
    assert api.post("/api/v1/subjects", json={"subject_name": "P", "subject_slug": "physics"}).status_code == 409

    slots = api.get("/api/v1/slots/pending").json()
    assert {(s["date"], s["type"]) for s in slots} == {
        ("2026-11-23", "online"), ("2026-11-26", "online"), ("2026-11-28", "offline"), ("2026-11-30", "online")}

    # fill the Monday online slot: two tasks (watch + homework), homework due before the next lecture
    online = api.post(f"/api/v1/subjects/{eid}/lectures",
                      json={"type": "online", "lecture_date": "2026-11-30"}).json()
    assert online["number"] == 1 and online["title"] == "Lecture 1"
    assert online["watch_done"] is False and online["homework_done"] is False
    assert online["homework_due"] == "2026-12-03" and not online["is_overdue"]

    # offline lecture with no title: only homework exists, due the next lecture day (Mon Nov 30) -> overdue
    off = api.post(f"/api/v1/subjects/{eid}/lectures",
                   json={"type": "offline", "lecture_date": "2026-11-28"}).json()
    assert off["watch_done"] is None and off["title"] == "Offline lecture 2"
    assert off["homework_due"] == "2026-11-30" and off["is_overdue"]

    # offline lectures cannot be "watched": the field is ignored
    r = api.patch(f"/api/v1/subjects/{eid}/lectures/{off['id']}", json={"watch_done": True, "homework_done": True})
    assert r.status_code == 200 and r.json()["is_completed"] and r.json()["watch_done"] is None
    assert r.json()["completed_at"] is not None

    # online lecture needs BOTH tasks
    r = api.patch(f"/api/v1/subjects/{eid}/lectures/{online['id']}", json={"watch_done": True}).json()
    assert not r["is_completed"]
    r = api.patch(f"/api/v1/subjects/{eid}/lectures/{online['id']}", json={"homework_done": True}).json()
    assert r["is_completed"]
    # un-ticking clears completion again
    r = api.patch(f"/api/v1/subjects/{eid}/lectures/{online['id']}", json={"homework_done": False}).json()
    assert not r["is_completed"] and r["completed_at"] is None
    api.patch(f"/api/v1/subjects/{eid}/lectures/{online['id']}", json={"homework_done": True})

    subj = api.get("/api/v1/subjects").json()[0]
    assert subj["total_lectures"] == 2 and subj["completed_lectures"] == 2
    assert "dismissed_slots" not in subj

    # manual lecture on a non-scheduled day + a future one + a dismissed slot
    manual = api.post(f"/api/v1/subjects/{eid}/lectures",
                      json={"type": "online", "lecture_date": "2026-12-01", "title": "Extra", "duration_min": 40}).json()
    assert manual["title"] == "Lecture 3 · Extra" and manual["homework_due"] == "2026-12-03"  # the number stays
    api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": "2026-12-07"})
    api.post(f"/api/v1/subjects/{eid}/slots/dismiss", json={"date": "2026-11-23", "type": "online"})
    left = {(s["date"], s["type"]) for s in api.get("/api/v1/slots/pending").json()}
    assert left == {("2026-11-26", "online")}

    today = api.get("/api/v1/home/today").json()
    assert today["pending_slots"] == 1
    assert today["watch_left"] == 1 and today["homework_left"] == 1 and today["overdue"] == 0
    assert all(t["lecture_id"] == manual["id"] for t in today["tasks"])   # future lecture has no tasks yet

    prog = api.get("/api/v1/home/progress").json()
    assert prog["total"] == 4 and prog["completed"] == 2 and prog["remaining"] == 2

    cal = api.get("/api/v1/home/calendar").json()
    assert {m["month_key"] for m in cal} == {"2026-11", "2026-12"}

    # deleting a lecture updates the counters
    assert api.delete(f"/api/v1/subjects/{eid}/lectures/{manual['id']}").status_code == 200
    assert api.get("/api/v1/subjects").json()[0]["total_lectures"] == 3


def test_schedule_edit_and_validation(api):
    eid = add_physics(api)
    r = api.patch(f"/api/v1/subjects/{eid}", json={"upload_days": [1, 1, 4], "offline_days": []})
    assert r.json()["upload_days"] == [1, 4] and r.json()["offline_days"] == []
    assert api.post("/api/v1/subjects", json={"subject_name": "X", "subject_slug": "x", "upload_days": [7]}).status_code == 422
    assert api.get("/api/v1/subjects/nope/lectures").status_code == 404
    assert api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "weird"}).status_code == 422


def test_other_users_cannot_see_my_subjects(api):
    from app.core.security import CurrentUser, get_current_user
    from app.main import app
    eid = add_physics(api)
    app.dependency_overrides[get_current_user] = lambda: CurrentUser({"uid": "u2"})
    assert api.get(f"/api/v1/subjects/{eid}/lectures").status_code == 404
    assert api.get("/api/v1/subjects").json() == []


def test_profile_reminder_settings_and_account_deletion(api, monkeypatch):
    assert api.patch("/api/v1/users/me", json={"reminder_time": "25:00"}).status_code == 422
    assert api.patch("/api/v1/users/me", json={"timezone": "Mars/Base"}).status_code == 422
    assert api.patch("/api/v1/users/me", json={"reminder_time": "07:30", "timezone": "Africa/Cairo",
                                               "notifications_enabled": False}).status_code == 200
    assert api.fake.users["u1"]["reminder_time"] == "07:30"
    api.post("/api/v1/users/me/fcm-token", params={"token": "tok1"})
    api.delete("/api/v1/users/me/fcm-token", params={"token": "tok1"})
    assert api.fake.users["u1"]["fcm_tokens"] == []

    import firebase_admin.auth as fb_auth
    deleted = []
    monkeypatch.setattr(fb_auth, "delete_user", lambda uid: deleted.append(uid))
    assert api.delete("/api/v1/users/me").status_code == 200
    assert api.fake.deleted_users == ["u1"] and deleted == ["u1"]


# ---------------------------------------------------------------------------------------------
# Phase 2: weekly AI plan (code schedules, AI understands the note + explains the result)
# ---------------------------------------------------------------------------------------------
import json as _json  # noqa: E402

from app.core.exceptions import AIServiceError  # noqa: E402


def _good_llm(prompt, **kw):
    if "planning analyst" in kw["system"]:
        return _json.dumps({"subject_weights": {"physics": 2.0}}), "openai/gpt-oss-120b"
    return _json.dumps({"summary_ar": "أسبوع حلو", "summary_en": "Nice week",
                        "day_notes": {"2026-12-02": {"ar": "ابدأ بالفيزياء", "en": "Start with physics"}}}), "openai/gpt-oss-120b"


def _ai_down(prompt, **kw):
    raise AIServiceError("down")


def _seed_plan_world(api):
    api.fake.users["u1"].update({"full_name": "Ali", "academic_level": "secondary",
                                 "availability": {"weekday_hours": 2, "weekend_hours": 3, "off_days": []}})
    eid = add_physics(api)
    a = api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": "2026-11-26",
                                                              "duration_min": 40, "homework_min": 30}).json()
    b = api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": "2026-11-30",
                                                              "duration_min": 40, "homework_min": 30}).json()
    m = api.post("/api/v1/subjects", json={"subject_name": "Math", "subject_slug": "math", "offline_days": [5],
                                           "start_date": "2026-11-23"}).json()["id"]
    c = api.post(f"/api/v1/subjects/{m}/lectures", json={"type": "offline", "lecture_date": "2026-11-28"}).json()
    return eid, m, a, b, c


def _use_llm(monkeypatch, llm):
    from app.services.planner import service
    monkeypatch.setattr(service, "default_llm", llm)


def test_plan_is_valid_even_when_ai_is_completely_down(api, monkeypatch):
    _use_llm(monkeypatch, _ai_down)
    eid, m, a, b, c = _seed_plan_world(api)
    plan = api.post("/api/v1/study-plan/generate", json={"extra_notes": "عندي امتحان فيزياء الخميس"}).json()
    assert plan["generated_by"] == "code" and plan["model_used"] == "none"
    assert plan["summary_ar"] and plan["summary_en"] and plan["day_notes"]       # template text, never empty
    kinds = {(t["lecture_id"], t["kind"]) for t in plan["tasks"]}
    assert (a["id"], "watch") in kinds and (a["id"], "homework") in kinds
    assert (c["id"], "homework") in kinds and (c["id"], "watch") not in kinds     # offline: homework only
    assert all(t["day"] >= "2026-12-02" for t in plan["tasks"])                   # nothing in the past
    budget = {"2026-12-02": 120, "2026-12-03": 120, "2026-12-04": 180}
    for day, cap in budget.items():
        used = sum(t["estimated_minutes"] for t in plan["tasks"] if t["day"] == day)
        assert used <= cap - plan["reserved_minutes"].get(day, 0) or sum(1 for t in plan["tasks"] if t["day"] == day) == 1
    # Thursday is an upload day with no lecture yet: room is kept for it
    assert plan["reserved_minutes"].get("2026-12-03", 0) > 0
    # the watch task of a lecture comes before its homework
    order = [(t["day"], i) for i, t in enumerate(plan["tasks"]) if t["lecture_id"] == a["id"]]
    w = next(i for i, t in enumerate(plan["tasks"]) if t["lecture_id"] == a["id"] and t["kind"] == "watch")
    h = next(i for i, t in enumerate(plan["tasks"]) if t["lecture_id"] == a["id"] and t["kind"] == "homework")
    assert w < h


def test_plan_uses_ai_when_available_and_second_call_returns_saved_plan(api, monkeypatch):
    calls = []
    def llm(prompt, **kw):
        calls.append(1); return _good_llm(prompt, **kw)
    _use_llm(monkeypatch, llm)
    _seed_plan_world(api)
    plan = api.post("/api/v1/study-plan/generate", json={"extra_notes": "focus on physics"}).json()
    assert plan["generated_by"] == "ai+code" and plan["model_used"] == "openai/gpt-oss-120b"
    assert plan["summary_en"] == "Nice week" and plan["day_notes"]["2026-12-02"]["en"] == "Start with physics"
    n = len(calls)
    again = api.post("/api/v1/study-plan/generate").json()
    assert again["id"] == plan["id"] and len(calls) == n                 # no new AI call without force
    assert api.get("/api/v1/study-plan/current").json()["id"] == plan["id"]


def test_ticking_plan_and_lecture_stay_in_sync(api, monkeypatch):
    _use_llm(monkeypatch, _ai_down)
    eid, m, a, b, c = _seed_plan_world(api)
    plan = api.post("/api/v1/study-plan/generate").json()
    wtask = next(t for t in plan["tasks"] if t["lecture_id"] == a["id"] and t["kind"] == "watch")
    htask = next(t for t in plan["tasks"] if t["lecture_id"] == a["id"] and t["kind"] == "homework")

    # plan -> lecture
    assert api.patch(f"/api/v1/study-plan/tasks/{wtask['id']}", params={"is_done": True}).status_code == 200
    lec = next(l for l in api.get(f"/api/v1/subjects/{eid}/lectures").json() if l["id"] == a["id"])
    assert lec["watch_done"] is True and lec["homework_done"] is False
    # lecture -> plan
    api.patch(f"/api/v1/subjects/{eid}/lectures/{a['id']}", json={"homework_done": True})
    cur = api.get("/api/v1/study-plan/current").json()
    assert next(t for t in cur["tasks"] if t["id"] == htask["id"])["is_done"] is True
    assert api.get("/api/v1/subjects").json()[0]["completed_lectures"] == 1   # counters follow


def test_replan_keeps_what_was_done_and_does_not_duplicate(api, monkeypatch):
    _use_llm(monkeypatch, _ai_down)
    eid, m, a, b, c = _seed_plan_world(api)
    plan = api.post("/api/v1/study-plan/generate").json()
    done = next(t for t in plan["tasks"] if t["lecture_id"] == a["id"] and t["kind"] == "watch")
    api.patch(f"/api/v1/study-plan/tasks/{done['id']}", params={"is_done": True})

    # a new lecture is added mid-week, then the student replans
    d = api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": "2026-12-02"}).json()
    new = api.post("/api/v1/study-plan/generate", json={"force": True}).json()

    kept = [t for t in new["tasks"] if t["id"] == done["id"]]
    assert len(kept) == 1 and kept[0]["is_done"] is True                  # same id, still done
    keys = [(t["lecture_id"], t["kind"]) for t in new["tasks"]]
    assert len(keys) == len(set(keys)), "a lecture task appears twice"
    assert (d["id"], "watch") in keys                                     # the new lecture is planned
    ids = [t["id"] for t in new["tasks"]]
    assert len(ids) == len(set(ids))


def test_overload_is_reported_not_hidden(api, monkeypatch):
    _use_llm(monkeypatch, _ai_down)
    api.fake.users["u1"].update({"full_name": "Ali", "availability": {"weekday_hours": 1, "weekend_hours": 1, "off_days": [3]}})
    eid = add_physics(api)
    for i in range(8):
        api.post(f"/api/v1/subjects/{eid}/lectures", json={"type": "online", "lecture_date": "2026-11-30",
                                                             "duration_min": 60, "homework_min": 60})
    plan = api.post("/api/v1/study-plan/generate").json()
    assert plan["overload_minutes"] > 0 and plan["unscheduled"]
    assert {w["code"] for w in plan["warnings"]} >= {"overload"}
    assert all(t["day"] != "2026-12-03" for t in plan["tasks"])           # Thursday is an off day (0=Mon..6=Sun)


def test_nothing_to_plan_is_a_clear_422(api, monkeypatch):
    _use_llm(monkeypatch, _ai_down)
    add_physics(api)
    r = api.post("/api/v1/study-plan/generate")
    assert r.status_code == 422 and "Nothing to plan" in r.text


# ---------------------------------------------------------------------------------------------
# Phase 3: reminder settings
# ---------------------------------------------------------------------------------------------
from datetime import datetime, timezone  # noqa: E402


def _utc(h, m=0, d=2):
    return datetime(2026, 12, d, h, m, tzinfo=timezone.utc)


def test_first_get_me_schedules_the_default_6pm_reminder(api):
    api.get("/api/v1/users/me")
    nxt = api.fake.users["u1"]["next_daily_at"]
    assert nxt.hour == 16 and nxt.minute == 0 and nxt.tzinfo is not None      # 18:00 Cairo (UTC+2) in winter
    assert api.fake.users["u1"].get("next_plan_morning_at") is None


def test_changing_reminder_settings_recomputes_the_next_time(api):
    api.patch("/api/v1/users/me", json={"reminder_time": "07:30"})
    assert api.fake.users["u1"]["next_daily_at"].hour in (5,) and api.fake.users["u1"]["next_daily_at"].minute == 30

    api.patch("/api/v1/users/me", json={"plan_morning_time": "08:00"})
    assert api.fake.users["u1"]["next_plan_morning_at"].hour == 6
    assert api.get("/api/v1/users/me").json()["plan_morning_time"] == "08:00"

    api.patch("/api/v1/users/me", json={"theme": "dark"})                      # unrelated change keeps it
    assert api.fake.users["u1"]["plan_morning_time"] == "08:00"

    api.patch("/api/v1/users/me", json={"plan_morning_time": None})            # explicit null switches it off
    assert api.fake.users["u1"]["plan_morning_time"] is None and api.fake.users["u1"]["next_plan_morning_at"] is None

    api.patch("/api/v1/users/me", json={"notifications_enabled": False})
    assert api.fake.users["u1"]["next_daily_at"] is None                       # off means never due


def test_onboarding_gives_the_default_reminder(api):
    body = {"full_name": "Ali Hassan", "age": 16, "phone_number": "+201001234567", "academic_level": "secondary",
            "academic_year": "year_2", "availability": {"weekday_hours": 3, "weekend_hours": 5, "off_days": [4]}}
    r = api.post("/api/v1/users/me/onboarding", json=body)
    assert r.status_code == 200, r.text
    assert api.fake.users["u1"]["next_daily_at"] is not None


def test_test_notification_button(api, monkeypatch):
    from app.services import notification_service as ns
    sent = []
    monkeypatch.setattr(ns, "send_to_user", lambda uid, tokens, t, b, data=None: sent.append((tokens, t, data)) or len(tokens))
    api.fake.users["u1"]["fcm_tokens"] = ["a", "b"]
    assert api.post("/api/v1/users/me/test-notification").json() == {"delivered": 2, "devices": 2}
    assert sent[0][2]["type"] == "test"
    api.fake.users["u1"]["fcm_tokens"] = []
    assert api.post("/api/v1/users/me/test-notification").json() == {"delivered": 0, "devices": 0}


def test_admin_trigger_needs_the_header_key(api, monkeypatch):
    from app.api.routes import notifications
    from app.core.config import get_settings
    monkeypatch.setattr(notifications, "reminder_tick", lambda: 7)
    key = get_settings().SECRET_KEY
    assert api.post("/api/v1/admin/jobs/run-reminders").status_code == 403
    assert api.post("/api/v1/admin/jobs/run-reminders", headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert api.post("/api/v1/admin/jobs/run-reminders", params={"admin_key": key}).status_code == 403   # query param no longer works
    r = api.post("/api/v1/admin/jobs/run-reminders", headers={"X-Admin-Key": key})
    assert r.status_code == 200 and r.json()["sent"] == 7


# ---------------------------------------------------------------------------------------------
# Before the Flutter app: catalog, custom subjects, app config, mobile sign-in
# ---------------------------------------------------------------------------------------------
def test_catalog_is_served_and_complete(api):
    cat = api.get("/api/v1/subjects/catalog").json()
    by = {c["subject_slug"]: c for c in cat}
    assert len(cat) == 14 and by["biology"]["tool"] == "skeleton" and by["geography"]["tool"] == "geomap"
    assert by["math"]["tool"] == "calculator" and by["physics"]["name_ar"] == "فيزياء"
    assert all(c["color_accent"].startswith("#") and len(c["color_accent"]) == 7 for c in cat)


def test_pick_from_catalog_fills_name_and_colour_in_the_students_language(api):
    r = api.post("/api/v1/subjects", json={"subject_slug": "physics", "upload_days": [0]}).json()
    assert r["subject_name"] == "Physics" and r["color_accent"] == "#0EA5E9"      # profile language is "en"
    api.fake.users["u1"]["language"] = "ar"
    r = api.post("/api/v1/subjects", json={"subject_slug": "math"}).json()
    assert r["subject_name"] == "رياضيات" and r["color_accent"] == "#F59E0B"
    assert api.post("/api/v1/subjects", json={"subject_slug": "math"}).status_code == 409


def test_custom_subjects_get_generated_unique_slugs(api):
    a = api.post("/api/v1/subjects", json={"subject_name": "My Subject"}).json()
    b = api.post("/api/v1/subjects", json={"subject_name": "My Subject"}).json()
    c = api.post("/api/v1/subjects", json={"subject_name": "برمجة"}).json()          # Arabic: no ASCII letters
    assert (a["subject_slug"], b["subject_slug"]) == ("my-subject", "my-subject-2")
    assert c["subject_slug"].startswith("custom-") and c["subject_name"] == "برمجة"
    assert len({a["subject_slug"], b["subject_slug"], c["subject_slug"]}) == 3
    # a custom subject named like a catalog one never steals the catalog slug
    d = api.post("/api/v1/subjects", json={"subject_name": "Physics"}).json()
    assert d["subject_slug"] != "physics" and d["subject_slug"].startswith("custom-")
    # same name -> same colour on every device (stable, derived from the slug)
    assert a["color_accent"].startswith("#")


def test_subject_needs_a_name_or_a_catalog_slug(api):
    assert api.post("/api/v1/subjects", json={}).status_code == 422
    assert api.post("/api/v1/subjects", json={"subject_name": "   "}).status_code == 422
    assert api.post("/api/v1/subjects", json={"subject_slug": "Bad Slug"}).status_code == 422


def test_app_config_is_public_and_complete(api):
    from app.core.security import get_current_user
    from app.main import app
    app.dependency_overrides.pop(get_current_user, None)     # no login needed
    cfg = api.get("/api/v1/app/config").json()
    assert cfg["bundle_id"] == "com.masark.app" and cfg["app_name_ar"] == "مسارك"
    assert cfg["min_app_version"] == {"android": "1.0.0", "ios": "1.0.0"} and cfg["maintenance"] is False
    assert cfg["api_version"] == "2.0.0"


def test_session_returns_provider_profile_for_prefilling_onboarding(api):
    from app.core.security import CurrentUser, get_current_user
    from app.main import app
    claims = {"uid": "newbie", "email": None, "name": "Sara Ali", "picture": "https://x/p.jpg",
              "firebase": {"sign_in_provider": "apple.com"}}                # Apple may give no email
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(claims)
    r = api.post("/api/v1/auth/session").json()
    assert r["onboarding_completed"] is False and r["provider"] == "apple.com"
    assert r["name"] == "Sara Ali" and r["photo_url"] == "https://x/p.jpg" and r["email"] is None


# ---------------------------------------------------------------------------------------------
# Adding a subject mid-term: lectures that already happened, some of them already finished
# ---------------------------------------------------------------------------------------------
def test_add_subject_with_existing_and_finished_lectures(api):
    r = api.post("/api/v1/subjects", json={"subject_name": "Physics", "subject_slug": "physics",
                                           "upload_days": [0, 3], "offline_days": [5],
                                           "existing_lectures": 4, "finished_lectures": 2})
    assert r.status_code == 201, r.text
    subj = r.json()
    assert subj["total_lectures"] == 4 and subj["completed_lectures"] == 2
    lecs = api.get(f"/api/v1/subjects/{subj['id']}/lectures").json()
    # walked back on the schedule from Wed Dec 2: Mon 30 (online), Sat 28 (offline), Thu 26, Mon 23
    assert [(l["number"], l["lecture_date"], l["type"]) for l in lecs] == [
        (1, "2026-11-23", "online"), (2, "2026-11-26", "online"), (3, "2026-11-28", "offline"), (4, "2026-11-30", "online")]
    assert [l["is_completed"] for l in lecs] == [True, True, False, False]
    assert lecs[0]["watch_done"] is True and lecs[0]["homework_done"] is True
    assert lecs[2]["watch_done"] is None  # offline: nothing to watch
    # the open ones are real work: they show up on the home list
    kinds = {(t["lecture_id"], t["kind"]) for t in api.get("/api/v1/home/today").json()["tasks"]}
    assert (lecs[3]["id"], "watch") in kinds and (lecs[2]["id"], "homework") in kinds
    assert lecs[0]["id"] not in {lid for lid, _ in kinds}


def test_finished_cannot_exceed_existing(api):
    r = api.post("/api/v1/subjects", json={"subject_slug": "math", "existing_lectures": 2, "finished_lectures": 3})
    assert r.status_code == 422
