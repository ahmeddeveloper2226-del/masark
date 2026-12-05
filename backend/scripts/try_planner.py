"""
Try the real AI planner on sample data. Needs only your Groq key (no Firestore, no server).

    export GROQ_API_KEY=...                       # Windows PowerShell:  $env:GROQ_API_KEY="..."
    python -m scripts.try_planner
    python -m scripts.try_planner "عندي امتحان فيزياء الخميس وعايز أركز عليها"
    python -m scripts.try_planner "مش هقدر أذاكر بكرة"

Prints which model answered (120b, or 20b if the strong one is out of credits), the plan day by day,
the warnings, and the AI texts. Run it a few times with different notes before trusting it.
"""
import os
import sys
from datetime import date, timedelta

os.environ.setdefault("SECRET_KEY", "x" * 32)
os.environ.setdefault("ENVIRONMENT", "development")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.planner.service import build_plan  # noqa: E402
from app.services.progress_service import _week_bounds  # noqa: E402


def main(note: str | None) -> None:
    today = date.today()
    ws, we = _week_bounds(today)
    # Sample student: 2h on weekdays, 3h on Fri/Sat, Sunday off. Day numbers: 0=Mon .. 6=Sun.
    profile = {"full_name": "Ahmed", "academic_level": "secondary", "language": "ar",
               "availability": {"weekday_hours": 2, "weekend_hours": 3, "off_days": [6]}}
    subjects = [
        {"id": "e1", "subject_slug": "physics", "subject_name": "Physics", "upload_days": [0, 3], "offline_days": [],
         "start_date": (today - timedelta(days=21)).isoformat(), "difficulty": 4},
        {"id": "e2", "subject_slug": "math", "subject_name": "Math", "upload_days": [1], "offline_days": [5],
         "start_date": (today - timedelta(days=21)).isoformat()},
        {"id": "e3", "subject_slug": "arabic", "subject_name": "Arabic", "upload_days": [], "offline_days": [2],
         "start_date": (today - timedelta(days=21)).isoformat()},
    ]

    def lec(i, n, kind, days_ago, **kw):
        return {"id": i, "number": n, "type": kind, "lecture_date": (today - timedelta(days=days_ago)).isoformat(),
                "title": kw.pop("title", None), "watch_done": False if kind == "online" else None,
                "homework_done": False, **kw}

    lectures = {
        "e1": [lec("p1", 1, "online", 12, watch_done=True, homework_done=True, duration_min=50),
               lec("p2", 2, "online", 8, duration_min=60, homework_min=40, title="Newton's laws"),
               lec("p3", 3, "online", 4, duration_min=45), lec("p4", 4, "online", 1, duration_min=55)],
        "e2": [lec("m1", 1, "online", 9, duration_min=70), lec("m2", 2, "offline", 6), lec("m3", 3, "online", 2)],
        "e3": [lec("a1", 1, "offline", 7), lec("a2", 2, "offline", 0)],
    }
    plan = build_plan(uid="demo", profile=profile, today=today, week_start=ws, week_end=we, subjects=subjects,
                      lectures_by_subject=lectures, existing=None, extra_notes=note)

    print(f"\nmodel used: {plan['model_used']}   generated_by: {plan['generated_by']}")
    print("note given:", note or "(none: the AI is only used to explain the plan)")
    print("\nSUMMARY (ar):", plan["summary_ar"], "\nSUMMARY (en):", plan["summary_en"])
    for day in sorted({t['day'] for t in plan["tasks"]}):
        ts = [t for t in plan["tasks"] if t["day"] == day]
        print(f"\n{day}  ({sum(t['estimated_minutes'] for t in ts)} min)  budget notes: {plan['day_notes'].get(day, {}).get('ar', '')}")
        for t in ts:
            tag = f"  [{t['reason']}]" if t.get("reason") else ""
            print(f"   - {t['subject_name']:8} {t['kind']:9} {t['estimated_minutes']:3} min  {t['lecture_title']}{tag}")
    for w in plan["warnings"]:
        print("\n! warning:", w["en"])
    print(f"\nnot scheduled this week: {len(plan['unscheduled'])} tasks ({plan['overload_minutes']} min)")


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or None)
