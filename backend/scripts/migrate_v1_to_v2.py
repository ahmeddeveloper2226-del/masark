"""
Migrate Firestore data from Masark v1 (scraped platform lectures) to v2 (weekly schedule +
watch/homework tasks).  Safe by default: DRY RUN unless --apply is given.  Idempotent: users
already on schema_version 2 are skipped.  Every user's data is written to a JSON backup
BEFORE anything changes.

    python -m scripts.migrate_v1_to_v2                      # dry run, prints what would change
    python -m scripts.migrate_v1_to_v2 --apply              # do it
    python -m scripts.migrate_v1_to_v2 --apply --only UID   # one user

What changes
  user      availability.off_days: Saturday=0 numbering  ->  Monday=0 (what the backend always
            assumed); reminder_time=18:00, timezone=Africa/Cairo, notifications_enabled=true, next_daily_at scheduled
  subject   upload_days inferred from the weekdays your lectures were uploaded on (days that
            hold >= 25% of the lectures, at most 3) - CHECK THESE in the app and edit if wrong;
            offline_days=[]; start_date; scraping fields removed
  lecture   number (renumbered by date then old order), lecture_date (YYYY-MM-DD), type=online,
            watch_done = old is_completed, homework_done = old homework_done (None -> False),
            url kept; old fields (is_completed, order, uploaded_on) removed
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

from google.cloud import firestore

LEGACY_SUBJECT_FIELDS = ["platform", "teacher_or_pack_id", "teacher_or_pack_url", "source_mode", "last_synced_at"]
LEGACY_LECTURE_FIELDS = ["is_completed", "order", "uploaded_on", "lecture_url", "external_id"]


def convert_off_day(old: int) -> int:
    """v1 UI numbered days Saturday=0..Friday=6; v2 uses Monday=0..Sunday=6."""
    return (int(old) + 5) % 7


def _to_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def infer_upload_days(dates: list[date]) -> list[int]:
    if len(dates) < 2:
        return []
    counts = Counter(d.weekday() for d in dates)
    days = [wd for wd, n in counts.most_common(3) if n / len(dates) >= 0.25]
    return sorted(days)


def migrate_lectures(old: list[dict], fallback: date) -> list[tuple[str, dict, list[str]]]:
    """-> [(lecture_id, new_fields, fields_to_delete)] numbered by date then old order."""
    def key(l):
        return (_to_date(l.get("uploaded_on") or l.get("lecture_date")) or fallback, l.get("order", 0), l["id"])
    out = []
    for i, l in enumerate(sorted(old, key=key), start=1):
        d = _to_date(l.get("uploaded_on") or l.get("lecture_date")) or _to_date(l.get("created_at")) or fallback
        done = bool(l.get("is_completed"))
        fields = {
            "type": "online",
            "number": i,
            "lecture_date": d.isoformat(),
            "title": l.get("title") or None,
            "url": l.get("url") or l.get("lecture_url"),
            "duration_min": None,
            "homework_min": None,
            "watch_done": done,
            "homework_done": bool(l.get("homework_done")),
            "schema_version": 2,
        }
        out.append((l["id"], fields, [f for f in LEGACY_LECTURE_FIELDS if f in l]))
    return out


def run(apply: bool, only: str | None, backup_dir: Path) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.core.firebase import get_db
    from app.services.reminders import schedule_fields
    from app.services.schedule_service import lecture_completed

    db = get_db()
    backup_dir.mkdir(parents=True, exist_ok=True)
    users = [db.collection("users").document(only).get()] if only else list(db.collection("users").stream())
    today = datetime.now(timezone.utc).date()

    for udoc in users:
        if not udoc.exists:
            print(f"! user {only} not found")
            continue
        uid, profile = udoc.id, udoc.to_dict() or {}
        if profile.get("schema_version") == 2:
            print(f"- {uid}: already v2, skipped")
            continue

        subjects = []
        for s in udoc.reference.collection("subjects").stream():
            lecs = []
            for l in s.reference.collection("lectures").stream():
                d = l.to_dict(); d["id"] = l.id; lecs.append(d)
            subjects.append((s, s.to_dict(), lecs))

        backup = {"user": profile, "subjects": [{"id": s.id, **sd, "lectures": lecs} for s, sd, lecs in subjects]}
        (backup_dir / f"{uid}.json").write_text(json.dumps(backup, default=str, ensure_ascii=False, indent=1), encoding="utf-8")

        avail = dict(profile.get("availability") or {})
        if "off_days" in avail:
            avail["off_days"] = sorted({convert_off_day(d) for d in avail["off_days"]})
        user_update = {
            "availability": avail, "reminder_time": profile.get("reminder_time", "18:00"),
            "timezone": profile.get("timezone", "Africa/Cairo"),
            "notifications_enabled": profile.get("notifications_enabled", True), "schema_version": 2,
        }
        user_update.update(schedule_fields({**profile, **user_update}))   # first daily reminder (default 18:00)
        print(f"* {uid}: {len(subjects)} subject(s), off_days {profile.get('availability', {}).get('off_days')} -> {avail.get('off_days')}")

        plan = []
        for s, sd, lecs in subjects:
            new = migrate_lectures(lecs, today)
            dates = [_to_date(f["lecture_date"]) for _, f, _ in new]
            upload_days = infer_upload_days([d for d in dates if d])
            start = min((d for d in dates if d), default=today)
            total = len(new)
            done = sum(1 for _, f, _ in new if lecture_completed(f))
            subj_update = {
                "upload_days": upload_days, "offline_days": [], "start_date": start.isoformat(),
                "dismissed_slots": [], "total_lectures": total, "completed_lectures": done, "schema_version": 2,
            }
            print(f"    {sd.get('subject_name')}: {total} lectures, {done} complete, upload_days={upload_days} (inferred)")
            plan.append((s, subj_update, new))

        if not apply:
            continue
        batch = db.batch(); n = 0
        def flush():
            nonlocal batch, n
            if n:
                batch.commit(); batch = db.batch(); n = 0
        batch.set(udoc.reference, user_update, merge=True); n += 1
        for s, subj_update, new in plan:
            batch.update(s.reference, {**subj_update, **{f: firestore.DELETE_FIELD for f in LEGACY_SUBJECT_FIELDS}}); n += 1
            for lid, fields, legacy in new:
                ref = s.reference.collection("lectures").document(lid)
                batch.update(ref, {**fields, **{f: firestore.DELETE_FIELD for f in legacy}}); n += 1
                if n >= 400:
                    flush()
        flush()
        print(f"  ok {uid}: migrated (backup: {backup_dir / (uid + '.json')})")

    if not apply:
        print("\nDRY RUN - nothing was changed. Re-run with --apply to migrate.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", help="migrate a single uid")
    ap.add_argument("--backup-dir", default="migration_backup")
    a = ap.parse_args()
    run(a.apply, a.only, Path(a.backup_dir))
