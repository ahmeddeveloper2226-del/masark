from datetime import date, datetime, timezone

from app.services import schedule_service as ss

# 2026-12-02 is a Wednesday (weekday 2)
TODAY = date(2026, 12, 2)


def subj(**kw):
    base = {"id": "s1", "subject_name": "Physics", "subject_slug": "physics", "color_accent": "#14B8A2",
            "upload_days": [0, 3], "offline_days": [5], "start_date": "2026-11-23", "dismissed_slots": []}
    base.update(kw)
    return base


def lec(i, d, kind="online", watch=False, hw=False, number=None):
    return {"id": i, "type": kind, "number": number or 1, "lecture_date": d,
            "watch_done": watch if kind == "online" else None, "homework_done": hw}


def test_completion_rules():
    assert not ss.lecture_completed(lec("a", "2026-11-30"))
    assert not ss.lecture_completed(lec("a", "2026-11-30", watch=True))
    assert ss.lecture_completed(lec("a", "2026-11-30", watch=True, hw=True))
    # offline lectures have no watch task: homework alone completes them
    assert ss.lecture_completed(lec("b", "2026-11-28", kind="offline", hw=True))
    assert not ss.lecture_completed(lec("b", "2026-11-28", kind="offline"))


def test_homework_due_is_next_scheduled_day():
    s = subj()
    mon = lec("a", "2026-11-30")           # Monday -> next scheduled is Thursday Dec 3
    assert ss.homework_due(s, mon, [mon]) == date(2026, 12, 3)
    thu = lec("t", "2026-12-03")           # Thursday -> next is Saturday Dec 5 (offline day)
    assert ss.homework_due(s, thu, [thu]) == date(2026, 12, 5)


def test_homework_due_uses_an_earlier_existing_lecture():
    s = subj()
    mon = lec("a", "2026-11-30")
    extra = lec("x", "2026-12-01")         # manual lecture on Tuesday comes before Thursday
    assert ss.homework_due(s, mon, [mon, extra]) == date(2026, 12, 1)


def test_homework_due_none_without_schedule_or_later_lecture():
    s = subj(upload_days=[], offline_days=[])
    a = lec("a", "2026-11-30")
    assert ss.homework_due(s, a, [a]) is None
    b = lec("b", "2026-12-04")
    assert ss.homework_due(s, a, [a, b]) == date(2026, 12, 4)


def test_pending_slots_and_filling():
    s = subj()
    slots = ss.pending_slots("s1", s, [], TODAY)
    got = {(p.date.isoformat(), p.type.value) for p in slots}
    assert got == {("2026-11-23", "online"), ("2026-11-26", "online"),
                   ("2026-11-28", "offline"), ("2026-11-30", "online")}
    filled = ss.pending_slots("s1", s, [lec("a", "2026-11-30")], TODAY)
    assert ("2026-11-30", "online") not in {(p.date.isoformat(), p.type.value) for p in filled}
    # an OFFLINE lecture on a day does not fill the ONLINE slot of the same day
    other = ss.pending_slots("s1", s, [lec("o", "2026-11-30", kind="offline")], TODAY)
    assert ("2026-11-30", "online") in {(p.date.isoformat(), p.type.value) for p in other}


def test_pending_slots_dismissed_start_date_and_lookback():
    s = subj(dismissed_slots=["2026-11-23:online"])
    assert "2026-11-23" not in {p.date.isoformat() for p in ss.pending_slots("s1", s, [], TODAY)}
    late = subj(start_date="2026-12-01")           # nothing before the start date
    assert [p.date for p in ss.pending_slots("s1", late, [], TODAY)] == []
    old = subj(start_date="2020-01-01", upload_days=[0])
    dates = [p.date for p in ss.pending_slots("s1", old, [], TODAY)]
    assert min(dates) >= date(2026, 11, 18)         # 14-day lookback, no endless nagging


def test_today_flag_on_slot():
    s = subj(upload_days=[2])                      # Wednesday = today
    slots = ss.pending_slots("s1", s, [], TODAY)
    assert any(p.is_today for p in slots)


def test_build_today_orders_overdue_first_and_skips_future():
    s = subj()
    old_offline = lec("o", "2026-11-26", kind="offline")      # due Sat Nov 28 -> overdue
    cur = lec("c", "2026-12-01", number=3)                   # due Thu Dec 3 -> not overdue
    future = lec("f", "2026-12-07", number=9)                # not started yet
    out = ss.build_today(TODAY, [s], {"s1": [old_offline, cur, future]})
    kinds = [(t.lecture_id, t.kind, t.overdue) for t in out.tasks]
    assert kinds[0] == ("o", "homework", True)
    assert ("c", "watch", False) in kinds and ("c", "homework", False) in kinds
    assert all(t.lecture_id != "f" for t in out.tasks)
    assert out.watch_left == 1 and out.homework_left == 2 and out.overdue == 1


def test_today_in_tz_uses_the_students_timezone():
    now = datetime(2026, 12, 2, 22, 30, tzinfo=timezone.utc)   # 00:30 next day in Cairo (UTC+2)
    assert ss.today_in_tz("Africa/Cairo", now) == date(2026, 12, 3)
    assert ss.today_in_tz("America/New_York", now) == date(2026, 12, 2)
    assert ss.today_in_tz("Not/AZone", now) == date(2026, 12, 3)   # falls back to Cairo-like UTC+2


def test_default_titles():
    assert ss.default_title({"number": 4}, "ar") == "محاضرة 4"
    assert ss.default_title({"number": 4, "type": "offline"}, "en") == "Offline lecture 4"
