from datetime import date, datetime, timedelta, timezone

import pytest

from app.jobs import scheduler as sch
from app.services import firestore_service as db
from app.services import notification_service as ns
from app.services import reminders as R
from app.services.planner.today_view import plan_today_view


def utc(y, mo, d, h, m=0):
    return datetime(y, mo, d, h, m, tzinfo=timezone.utc)


# ------------------------------------------------------------------ when is the next reminder
def test_next_occurrence_cairo_winter_and_summer():
    assert R.next_occurrence("Africa/Cairo", "18:00", utc(2026, 12, 2, 10)) == utc(2026, 12, 2, 16)   # UTC+2
    assert R.next_occurrence("Africa/Cairo", "18:00", utc(2026, 12, 2, 16)) == utc(2026, 12, 3, 16)   # strictly after
    assert R.next_occurrence("Africa/Cairo", "18:00", utc(2026, 7, 1, 10)) == utc(2026, 7, 1, 15)     # UTC+3 (DST)


def test_next_occurrence_follows_dst_changes_in_other_zones():
    # New York springs forward on 2026-03-08: 6 PM stays 6 PM local
    assert R.next_occurrence("America/New_York", "18:00", utc(2026, 3, 7, 23, 30)) == utc(2026, 3, 8, 22)


def test_bad_values_fall_back_to_defaults():
    assert R.next_occurrence("Nope/Zone", "garbage", utc(2026, 12, 2, 10)) == utc(2026, 12, 2, 16)


def test_schedule_fields():
    p = {"timezone": "Africa/Cairo", "reminder_time": "07:30"}
    f = R.schedule_fields(p, utc(2026, 12, 2, 0))
    assert f["next_daily_at"] == utc(2026, 12, 2, 5, 30) and f["next_plan_morning_at"] is None
    f = R.schedule_fields({**p, "plan_morning_time": "08:00"}, utc(2026, 12, 2, 0))
    assert f["next_plan_morning_at"] == utc(2026, 12, 2, 6)
    off = R.schedule_fields({**p, "notifications_enabled": False}, utc(2026, 12, 2, 0))
    assert off == {"next_daily_at": None, "next_plan_morning_at": None}


def test_stale():
    assert not R.is_stale(utc(2026, 12, 2, 16), utc(2026, 12, 2, 17, 59))
    assert R.is_stale(utc(2026, 12, 2, 16), utc(2026, 12, 2, 18, 1))


# ------------------------------------------------------------------ today's slice of the plan
def T(day, subject, kind, minutes, done=False):
    return {"day": day, "subject_name": subject, "kind": kind, "estimated_minutes": minutes, "is_done": done}


PLAN = {"tasks": [
    T("2026-12-01", "Math", "homework", 30),                      # missed yesterday
    T("2026-12-02", "Physics", "watch", 60), T("2026-12-02", "Math", "homework", 30),
    T("2026-12-02", "Arabic", "homework", 30, done=True), T("2026-12-03", "Physics", "homework", 40),
]}


def test_plan_today_view():
    v = plan_today_view(PLAN, date(2026, 12, 2))
    assert (v["total"], v["done"], v["left_count"], v["left_minutes"], v["missed_count"]) == (3, 1, 2, 90, 1)
    assert plan_today_view(PLAN, date(2026, 12, 9)) is None and plan_today_view(None, date(2026, 12, 2)) is None


# ------------------------------------------------------------------ texts
def test_daily_text_with_plan_leads_with_todays_plan():
    v = plan_today_view(PLAN, date(2026, 12, 2))
    title, body, route = ns.compose_daily("en", watch=3, homework=5, overdue=2, slots=1, plan_today=v)
    assert (title, route) == ("Today's plan", "/plan")
    assert "2 tasks left (about 1h 30m)" in body and "Physics watch" in body
    assert "2 overdue" in body and "1 left from earlier days" in body and "1 lecture to add" in body
    ar = ns.compose_daily("ar", watch=3, homework=5, overdue=0, slots=0, plan_today=v)
    assert ar[0] == "خطة النهاردة" and "فاضل 2 مهمة" in ar[1] and "ساعة و30 دقيقة" in ar[1]


def test_after_plan_is_done_only_actionable_leftovers_are_mentioned():
    done_plan = {"tasks": [T("2026-12-02", "Physics", "watch", 60, done=True)]}
    v = plan_today_view(done_plan, date(2026, 12, 2))
    assert ns.compose_daily("en", watch=4, homework=4, overdue=0, slots=0, plan_today=v) is None   # no nagging
    t = ns.compose_daily("en", watch=4, homework=4, overdue=1, slots=0, plan_today=v)
    assert t[0].startswith("Plan done") and "1 overdue" in t[1]


def test_daily_text_without_plan_is_the_general_summary():
    t = ns.compose_daily("en", watch=2, homework=1, overdue=0, slots=0, plan_today=None)
    assert t[2] == "/home" and "2 lectures to watch" in t[1]
    assert ns.compose_daily("en", watch=0, homework=0, overdue=0, slots=0, plan_today=None) is None


def test_item_list_is_capped_and_morning_text():
    many = {"tasks": [T("2026-12-02", f"S{i}", "homework", 30) for i in range(5)]}
    v = plan_today_view(many, date(2026, 12, 2))
    assert ns.compose_plan_morning("en", v)[1].endswith("S0 homework, S1 homework, S2 homework +2")
    assert ns.compose_plan_morning("ar", v)[0] == "صباح الخير"
    assert ns.compose_plan_morning("en", None) is None


def test_format_minutes():
    assert ns.format_minutes(45, "ar") == "45 دقيقة" and ns.format_minutes(60, "ar") == "ساعة"
    assert ns.format_minutes(120, "ar") == "ساعتين" and ns.format_minutes(200, "en") == "3h 20m"


# ------------------------------------------------------------------ the tick, against a fake database
NOW = utc(2026, 12, 2, 16, 3)  # 18:03 in Cairo, Wednesday


class FakeUsers:
    def __init__(self):
        self.users, self.claims, self.sent = {}, set(), []
        self.plans, self.fail_set_for = {}, set()

    def list_users_due(self, field, now, limit=200):
        due = [(u, dict(p)) for u, p in self.users.items() if p.get(field) and p[field] <= now]
        return sorted(due, key=lambda x: x[1][field])[:limit]

    def set_user_fields(self, uid, data):
        if uid in self.fail_set_for:
            raise RuntimeError("firestore down")
        self.users[uid].update(data)

    def claim_notification(self, uid, key):
        if (uid, key) in self.claims:
            return False
        self.claims.add((uid, key)); return True

    def get_study_plan(self, uid, week): return self.plans.get(uid)
    def list_enrollments(self, uid):
        return [{"id": "s1", "subject_name": "Physics", "subject_slug": "physics", "upload_days": [],
                 "offline_days": [], "start_date": "2026-11-01", "color_accent": "#14B8A2"}]
    def list_all_lectures_for_user(self, uid, enrollments=None):
        if uid == "boom":
            raise RuntimeError("bad data")
        return [{"id": "l1", "enrollment_id": "s1", "subject_slug": "physics", "type": "online", "number": 1,
                 "lecture_date": "2026-12-01", "watch_done": False, "homework_done": False}]


def user(**kw):
    base = {"language": "en", "timezone": "Africa/Cairo", "reminder_time": "18:00", "notifications_enabled": True,
            "fcm_tokens": ["tok"], "next_daily_at": utc(2026, 12, 2, 16)}
    base.update(kw)
    return base


@pytest.fixture()
def world(monkeypatch):
    w = FakeUsers()
    for name in ("list_users_due", "set_user_fields", "claim_notification", "get_study_plan",
                 "list_enrollments", "list_all_lectures_for_user"):
        monkeypatch.setattr(db, name, getattr(w, name))
    monkeypatch.setattr(ns, "send_to_user", lambda uid, tokens, title, body, data=None:
                        w.sent.append((uid, title, body, data)) or len(tokens))
    return w


def test_tick_sends_plan_reminder_and_advances_to_tomorrow(world):
    world.users["u1"] = user()
    world.plans["u1"] = PLAN
    assert sch.reminder_tick(NOW) == 1
    uid, title, body, data = world.sent[0]
    assert title == "Today's plan" and data == {"type": "daily", "route": "/plan", "date": "2026-12-02"}
    assert world.users["u1"]["next_daily_at"] == utc(2026, 12, 3, 16)
    assert sch.reminder_tick(NOW + timedelta(minutes=15)) == 0 and len(world.sent) == 1   # never twice


def test_tick_without_plan_sends_general_reminder(world):
    world.users["u1"] = user()
    sch.reminder_tick(NOW)
    assert world.sent[0][3]["route"] == "/home" and "1 lecture to watch" in world.sent[0][2]


def test_tick_skips_stale_reminders_but_still_advances(world):
    world.users["u1"] = user(next_daily_at=utc(2026, 12, 2, 16))
    sch.reminder_tick(utc(2026, 12, 2, 19, 30))            # server was down for 3.5 hours
    assert world.sent == [] and world.users["u1"]["next_daily_at"] == utc(2026, 12, 3, 16)


def test_tick_respects_disabled_notifications_and_missing_tokens(world):
    world.users["off"] = user(notifications_enabled=False)
    world.users["notok"] = user(fcm_tokens=[])
    sch.reminder_tick(NOW)
    assert world.sent == []
    assert world.users["notok"]["next_daily_at"] == utc(2026, 12, 3, 16)   # advanced, not retried forever


def test_tick_sends_nothing_when_nothing_is_left(world, monkeypatch):
    world.users["u1"] = user()
    monkeypatch.setattr(db, "list_all_lectures_for_user", lambda uid, e=None: [])
    sch.reminder_tick(NOW)
    assert world.sent == []


def test_plan_morning_only_when_enabled_and_tasks_exist(world):
    world.users["u1"] = user(next_daily_at=None, plan_morning_time="08:00", next_plan_morning_at=utc(2026, 12, 2, 6))
    world.plans["u1"] = PLAN
    world.users["u2"] = user(next_daily_at=None, plan_morning_time="08:00", next_plan_morning_at=utc(2026, 12, 2, 6))
    sch.reminder_tick(utc(2026, 12, 2, 6, 2))
    assert [s[0] for s in world.sent] == ["u1"] and world.sent[0][1] == "Good morning"   # u2 has no plan
    assert world.users["u1"]["next_plan_morning_at"] == utc(2026, 12, 3, 6)


def test_duplicate_is_blocked_by_the_daily_claim(world):
    world.users["u1"] = user()
    world.claims.add(("u1", "2026-12-02:daily"))      # e.g. another instance already handled it
    sch.reminder_tick(NOW)
    assert world.sent == []


def test_one_failing_student_does_not_block_others_or_loop_forever(world):
    world.users["boom"] = user(next_daily_at=utc(2026, 12, 2, 15))       # raises while composing
    world.users["stuck"] = user(next_daily_at=utc(2026, 12, 2, 15, 30))
    world.fail_set_for.add("stuck")                                       # can't even advance: must not spin
    world.users["ok"] = user()
    assert sch.reminder_tick(NOW) == 1
    assert [s[0] for s in world.sent] == ["ok"]
