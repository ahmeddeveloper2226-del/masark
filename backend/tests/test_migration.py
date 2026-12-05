from datetime import date, datetime, timezone

from scripts.migrate_v1_to_v2 import convert_off_day, infer_upload_days, migrate_lectures


def test_off_day_conversion_saturday_zero_to_monday_zero():
    # v1 UI: Sat=0 Sun=1 Mon=2 Tue=3 Wed=4 Thu=5 Fri=6  ->  v2: Mon=0 ... Sat=5 Sun=6
    assert [convert_off_day(i) for i in range(7)] == [5, 6, 0, 1, 2, 3, 4]


def test_infer_upload_days():
    mondays = [date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 16), date(2026, 11, 23)]
    thursdays = [date(2026, 11, 5), date(2026, 11, 12)]
    odd = [date(2026, 11, 18)]
    assert infer_upload_days(mondays + thursdays + odd) == [0, 3]   # Wed has 1/7 < 25%
    assert infer_upload_days([date(2026, 11, 2)]) == []


def test_migrate_lectures_numbers_by_date_and_maps_status():
    old = [
        {"id": "b", "title": "Second", "uploaded_on": datetime(2026, 11, 9, tzinfo=timezone.utc), "order": 5,
         "is_completed": True, "homework_done": None, "url": "https://x/2"},
        {"id": "a", "title": "First", "uploaded_on": datetime(2026, 11, 2, tzinfo=timezone.utc), "order": 9,
         "is_completed": True, "homework_done": True},
        {"id": "c", "title": "", "uploaded_on": None, "created_at": datetime(2026, 11, 16, tzinfo=timezone.utc), "order": 1},
    ]
    res = {lid: (f, legacy) for lid, f, legacy in migrate_lectures(old, date(2026, 12, 1))}
    assert res["a"][0]["number"] == 1 and res["b"][0]["number"] == 2 and res["c"][0]["number"] == 3
    assert res["a"][0]["watch_done"] is True and res["a"][0]["homework_done"] is True
    assert res["b"][0]["homework_done"] is False            # None (unknown) becomes not done
    assert res["b"][0]["url"] == "https://x/2" and res["c"][0]["title"] is None
    assert res["c"][0]["lecture_date"] == "2026-11-16"
    assert {"is_completed", "order", "uploaded_on"} <= set(res["b"][1])
