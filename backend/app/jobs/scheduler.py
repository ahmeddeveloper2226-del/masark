"""
Background reminders (APScheduler, in-process; every 15 minutes).

Two kinds of push, both scheduled per student in THEIR timezone:

  daily         at reminder_time (default 18:00). With an AI plan for the week it leads with what
                remains of TODAY'S plan; without one it lists unwatched lectures, undone homework,
                overdue items and lectures not added yet. Nothing left -> no push.
  plan_morning  optional (plan_morning_time, off by default): heads-up of what today's plan holds.

How it stays cheap and safe
  * Firestore is asked for "users whose next_*_at <= now" (see services/reminders.py): the cost
    follows the reminders actually due, not the number of students.
  * The next time is advanced BEFORE sending: a crash can lose one reminder but never repeat it.
  * A reminder missed by more than 2 hours (server was down) is skipped, not sent late.
  * A per-day claim in notifications_log makes duplicates impossible even with 2 instances.
  * One student's failure never blocks the rest.

To drive it from Cloud Scheduler instead (e.g. scale-to-zero hosting), set SCHEDULER_ENABLED=false
and call POST /api/v1/admin/jobs/run-reminders every 15 minutes with the X-Admin-Key header.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import structlog
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.jobs import backup
from app.services import firestore_service as db
from app.services import notification_service, reminders
from app.services.planner.today_view import plan_today_view
from app.services.progress_service import _week_bounds
from app.services.schedule_service import build_today

log = structlog.get_logger()

scheduler = BackgroundScheduler(timezone="UTC")

TICK_MINUTES = 15
CLASS_TICK_MINUTES = 5
BATCH = 200
MAX_PER_TICK = 2000  # safety cap per kind per tick

# profile field that holds the time setting, its default, and the next-due field
_KINDS = {
    "daily": ("next_daily_at", "reminder_time", "18:00"),
    "plan_morning": ("next_plan_morning_at", "plan_morning_time", "08:00"),
}


def _today_state(uid: str, profile: dict, today: date):
    subjects = db.list_enrollments(uid)
    by_subject = {s["id"]: [] for s in subjects}
    for lec in db.list_all_lectures_for_user(uid, subjects):
        by_subject[lec["enrollment_id"]].append(lec)
    summary = build_today(today, subjects, by_subject, language=profile.get("language", "ar"))
    plan = db.get_study_plan(uid, _week_bounds(today)[0].isoformat())
    return summary, plan_today_view(plan, today)


def _compose(kind: str, uid: str, profile: dict, today: date):
    language = profile.get("language", "ar")
    if kind == "plan_morning":
        plan = db.get_study_plan(uid, _week_bounds(today)[0].isoformat())
        return notification_service.compose_plan_morning(language, plan_today_view(plan, today))
    summary, plan_today = _today_state(uid, profile, today)
    return notification_service.compose_daily(
        language, watch=summary.watch_left, homework=summary.homework_left,
        overdue=summary.overdue, slots=summary.pending_slots, plan_today=plan_today,
    )


def handle_due_user(uid: str, profile: dict, kind: str, now_utc: datetime) -> int:
    """Process one student whose `kind` reminder is due. Returns pushes delivered."""
    field, time_field, default = _KINDS[kind]
    due_at = profile[field]
    # 1. advance first: at-most-once delivery
    nxt = reminders.next_occurrence(profile.get("timezone"), profile.get(time_field), now_utc, default)
    db.set_user_fields(uid, {field: nxt})
    # 2. decide whether to send at all
    if reminders.is_stale(due_at, now_utc):
        log.info("reminder.skipped_stale", uid=uid, kind=kind)
        return 0
    tokens = profile.get("fcm_tokens") or []
    if not tokens or not profile.get("notifications_enabled", True):
        return 0
    local_day = reminders.local_date_iso(profile, now_utc)
    if not db.claim_notification(uid, f"{local_day}:{kind}"):
        return 0
    text = _compose(kind, uid, profile, date.fromisoformat(local_day))
    if not text:
        return 0
    title, body, route = text
    return notification_service.send_to_user(
        uid, tokens, title, body, {"type": kind, "route": route, "date": local_day},
    )


def reminder_tick(now_utc: datetime | None = None) -> int:
    now_utc = now_utc or datetime.now(timezone.utc)
    sent = 0
    for kind, (field, _, _) in _KINDS.items():
        seen: set[str] = set()
        while len(seen) < MAX_PER_TICK:
            batch = [(u, p) for u, p in db.list_users_due(field, now_utc, BATCH)]
            fresh = [(u, p) for u, p in batch if u not in seen]
            if not fresh:
                break  # nothing due, or only students we could not advance (never loop forever)
            for uid, profile in fresh:
                seen.add(uid)
                try:
                    sent += handle_due_user(uid, profile, kind, now_utc)
                except Exception:  # noqa: BLE001 - one student's failure must not stop the rest
                    log.warning("reminder.failed", uid=uid, kind=kind, exc_info=True)
    log.info("reminder.tick_done", sent=sent)
    return sent


def classroom_tick() -> None:
    """What teachers scheduled: start, remind, end, and marking and papers that waited for the AI."""
    from app.services import ai_tasks, class_work, papers, teacher_training
    for job in (class_work.tick, ai_tasks.tick, papers.tick, teacher_training.tick, notification_service.release):
        try:
            job()
        except Exception:  # noqa: BLE001
            log.warning("classroom.tick_failed", job=job.__module__, exc_info=True)


def family_tick() -> None:
    """Every evening, what parents should know about their children (services/family.py)."""
    from app.services import family
    family.tick()
    family.students_tick()
    from app.services import partners, school_requests
    partners.tick()
    school_requests.tick()


def books_tick() -> None:
    """At night a few more lessons of the school books are read, while no student needs the AI."""
    if 1 <= datetime.now(scheduler.timezone).hour <= 6:
        from app.services import books
        books.read_some()


def start_scheduler() -> None:
    scheduler.add_job(
        books_tick, IntervalTrigger(minutes=40),
        id="books_tick", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=600,
    )
    scheduler.add_job(
        classroom_tick, IntervalTrigger(minutes=CLASS_TICK_MINUTES),
        id="classroom_tick", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=120,
    )
    scheduler.add_job(
        reminder_tick, IntervalTrigger(minutes=TICK_MINUTES),
        id="reminder_tick", replace_existing=True, max_instances=1, coalesce=True,
        misfire_grace_time=300,
    )
    scheduler.add_job(  # every hour; each child is looked at once, in their own evening
        family_tick, IntervalTrigger(hours=1), next_run_time=datetime.now(scheduler.timezone) + timedelta(minutes=5),
        id="family_tick", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=900,
    )
    scheduler.add_job(  # looks every hour, makes one copy a day: the laptop is not always on at night
        backup.run, IntervalTrigger(hours=1), next_run_time=datetime.now(scheduler.timezone) + timedelta(minutes=2),
        id="backup", replace_existing=True, max_instances=1, coalesce=True, misfire_grace_time=3600,
    )
    scheduler.start()
    log.info("scheduler.started")


def stop_scheduler() -> None:
    scheduler.shutdown(wait=False)
