# Masark backend v2

FastAPI + Firestore + Firebase Auth (Google / Apple / email) + FCM push + Groq AI.
No scraping: the student defines the weekly schedule and adds lectures themselves.

## Run in Docker (recommended)
From the repository root (needs `backend/.env` and `backend/secrets/firebase-service-account.json`):
```
docker compose up -d --build     # build + start (also after code changes)
docker compose logs -f api       # logs
docker compose down              # stop
```
The API is at `http://<PC IP>:8001/api/v1` (`/health` for a quick check). `.env` and `secrets/` are mounted
read-only at run time and are never copied into the image or committed.

## On the internet and the install QR code
- `https://masark.weghtk.dpdns.org` reaches this backend through the Weghtk Cloudflare tunnel (route
  `masark.weghtk.dpdns.org` -> `http://host.docker.internal:8001`, set in Cloudflare > Networking > Tunnels > weghtk >
  Routes). Weghtk's containers must be running for it.
- The app for phones is built with that address:
  `flutter build apk --release --dart-define=API_BASE_URL=https://masark.weghtk.dpdns.org/api/v1` (in `mobile/`),
  then copy `mobile/build/app/outputs/flutter-apk/app-release.apk` to `downloads/masark.apk`.
- Install link `https://masark.weghtk.dpdns.org/get` (routes `/get`, `/get/android` in `app/api/routes/downloads.py`);
  QR card `downloads/qr-masark.png` (`python scripts/make_qr.py`). A new APK only replaces the file: the code never changes.

## Run without Docker
```
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # fill SECRET_KEY, GROQ_API_KEY (new key!), Firebase path
uvicorn app.main:app --reload
pytest -q                   # 88 tests, no network needed
python -m scripts.try_planner "عندي امتحان فيزياء الخميس"   # try the REAL AI planner (needs GROQ_API_KEY)
```

## For the Flutter app
- **Contract:** `docs/openapi.json` (regenerate with `python -m scripts.export_openapi`). In dev, `/docs` shows it live.
- **Sign-in:** Google, Apple and email happen in the app with the Firebase SDK. The app sends the Firebase ID token as
  `Authorization: Bearer <token>`; right after sign-in call `POST /auth/session` (returns `onboarding_completed`, plus `name`,
  `photo_url`, `provider` to pre-fill onboarding; Apple may give no email/name). Sign-out: `DELETE /users/me/fcm-token`, then sign out locally. Do NOT call `POST /auth/logout` from the app: it revokes the student's sessions on ALL devices.
- **Launch check:** `GET /app/config` (public): force-update (`min_app_version`), optional update (`latest_app_version`),
  `maintenance`. Edit these through env vars, no redeploy of the app needed.
- **Subjects:** `GET /subjects/catalog` lists the 14 curriculum subjects (names ar/en, colour, icon, `tool`: calculator / skeleton / geomap).
  `POST /subjects` takes either a catalog `subject_slug` or a custom `subject_name` (slug generated).
- **Weekdays:** 0=Monday .. 6=Sunday. **Dates:** `YYYY-MM-DD`. **Times:** `HH:MM` local.
- **Push:** Android channel id `masark_reminders`; the push `data` has `type`, `route` (`/plan` or `/home`), `date`.

## Model
- **Weekdays are 0=Monday .. 6=Sunday everywhere.** The apps may show weeks from Saturday but send these numbers.
- **Subject**: `upload_days[]` (online lecture days), `offline_days[]` (recurring in-person days), `start_date`.
- **Lecture**: `type` online|offline, `number`, optional `title`, `lecture_date`, optional `url`, `duration_min`, `homework_min`.
  - online -> tasks: **watch** + **homework**; offline -> **homework only**.
  - `homework_due` = the next lecture's date (next scheduled weekday or next existing lecture, whichever is first).
  - `is_completed` when every task is done; `is_overdue` when not completed and past `homework_due`.
- **Pending slot**: a scheduled day (last 14 days, from `start_date`) with no lecture yet. Fill it by creating a lecture
  for that date/type, or dismiss it. Lectures can also be added manually with any date (both ways, same endpoint).

## API (prefix /api/v1, Bearer Firebase ID token)
| Method | Path | Purpose |
|---|---|---|
| GET/POST | /subjects | list / add subject |
| PATCH/DELETE | /subjects/{id} | edit schedule / remove |
| GET/POST | /subjects/{id}/lectures | list / add lecture (online or offline) |
| PATCH/DELETE | /subjects/{id}/lectures/{lid} | edit, tick `watch_done`/`homework_done` / delete |
| POST | /subjects/{id}/slots/dismiss | "no lecture that day" |
| GET | /slots/pending | all empty scheduled days |
| GET | /home/today | what is left: watch, homework, overdue, pending slots |
| GET | /home/calendar, /home/progress | calendar months/weeks and progress |
| PATCH | /users/me | `reminder_time` "HH:MM", `plan_morning_time` (nullable), `timezone`, `notifications_enabled`, theme, language |
| POST/DELETE | /users/me/fcm-token?token= | register / remove device token (call DELETE on sign-out) |
| POST | /users/me/test-notification | send a test push to this student's devices |
| DELETE | /users/me | delete account + all data (store requirement) |
| GET | /study-plan/current | this week's plan (or null) |
| POST | /study-plan/generate | `{force, extra_notes}`: build / rebuild this week's plan |
| PATCH | /study-plan/tasks/{id}?is_done= | tick a plan task (also ticks the lecture) |
| unchanged | AI chat (coach, Q&A), lecture notes/explain | |

## Reminders (Phase 3)
Two kinds of push, scheduled per student in their own timezone (DST-safe):

| Type | When | Content |
|---|---|---|
| `daily` | `reminder_time` (default 18:00, student-chosen) | **With an AI plan for the week:** what remains of TODAY's plan (count, minutes, first 3 items) + overdue homework, tasks left over from earlier days, lectures not added yet. **Without a plan:** unwatched lectures, undone homework, overdue, lectures to add. Nothing left, or today's plan finished with nothing actionable left: no push. |
| `plan_morning` | `plan_morning_time` (optional, off by default) | Heads-up of what today's plan holds. Only sent when the plan has tasks today. |

Each push carries `data: {type, route, date}`; `route` is `/plan` or `/home` so the app opens the right screen on tap.
Settings (PATCH /users/me): `reminder_time`, `timezone`, `notifications_enabled`, `plan_morning_time` (null switches it off).
`POST /users/me/test-notification` powers a "send me a test" button in settings.

How it stays cheap and safe: each profile stores `next_daily_at` / `next_plan_morning_at` (UTC); every 15 minutes the job
asks Firestore only for users whose time is due. The next time is advanced BEFORE sending (a crash can lose a reminder,
never repeat it); a reminder missed by more than 2 hours is skipped; a per-day claim blocks duplicates across instances;
one student's failure never blocks the rest; dead device tokens are pruned.
Android channel id the app must create: `masark_reminders`.

Cloud Scheduler instead of the in-process job: `SCHEDULER_ENABLED=false`, then every 15 minutes
`POST /api/v1/admin/jobs/run-reminders` with header `X-Admin-Key: <SECRET_KEY>`.

## Migrating v1 data
```
python -m scripts.migrate_v1_to_v2                 # dry run
python -m scripts.migrate_v1_to_v2 --apply         # backs up each user to migration_backup/ first
```
Check the inferred `upload_days` of each subject afterwards. Off days are converted from the v1 Saturday=0 numbering.

## Deploy checklist
Set `ENVIRONMENT=production`, `ALLOWED_HOSTS=<your api host>`, a Redis `RATE_LIMIT_STORAGE_URI` if >1 instance,
deploy `firestore.rules` and `firestore.indexes.json`, keep ONE instance (or set `SCHEDULER_ENABLED=false` and drive
`POST /api/v1/admin/jobs/run-reminders` from Cloud Scheduler).

## The AI planner (Phase 2)
Code schedules, AI understands and explains. The AI never picks dates, lectures or minutes.

1. **Candidates**: every unfinished lecture becomes `watch` and/or `homework` items (offline = homework only), with
   minutes from the lecture's `duration_min` / `homework_min`, else the subject's average, else 45 / 30.
2. **AI stage 1** (only if the student wrote `extra_notes`): turns the note into validated hints (subject weights
   0.5-3, exam dates, blocked days, minute limits). Wrong subjects, absurd dates or numbers are dropped in code.
3. **Engine** (`planner/engine.py`, pure code) enforces: daily hours budget, off days, nothing before its lecture
   exists, homework after its watch, lectures in order, overdue first then nearest deadline, exam boost, no single
   subject hogging a day. Time is reserved for lectures that will still be uploaded this week. What does not fit is
   returned as `unscheduled` + `overload_minutes` + warnings, never silently dropped.
4. **AI stage 2**: writes the Egyptian-Arabic/English summary and a tip per day from the finished plan's facts only.
   If the AI fails, templates are used. The plan is always valid.
5. **Replan** keeps everything already ticked (same ids), re-plans the rest. Ticking a plan task ticks the lecture and
   vice versa.

Models: `GROQ_MODEL_PRO` (default `openai/gpt-oss-120b`) first; on no credits / quota / rate limit / outage it falls
back to `GROQ_MODEL` (`openai/gpt-oss-20b`). A bad API key is reported, not hidden. The plan stores `model_used`.
Chats (coach, Q&A, explain chat) stay on the cheap model; lecture summaries use the strong one.

Weekend budget applies to Friday + Saturday. Weeks start Saturday. Plans cover today to Friday.

## Anti-hallucination (AI grounding)
The AI used to make things up when helping with a study plan. Now:
- **Plan text is fact-checked** (`app/services/grounding.py`). Every number in the AI summary / day tips must
  come from the facts the code gave it (minutes, counts, dates, or their hour forms), and it may only name subjects
  that are really in the plan (a day tip: only that day's subjects, plus subjects with an exam coming). Arabic-Indic
  digits and Egyptian spellings ("الكيميا", "بالفيزياء") are understood. A text that fails is replaced by an accurate
  template, so the student never sees an invented lecture, number or subject. Done tasks are no longer sent to the AI,
  durations are pre-formatted in both languages, and the template no longer says "النهاردة" on every day.
- **The coach is grounded** (`app/services/coach_context.py`). Every coach turn gets a code-computed snapshot of the
  student's real subjects, unfinished lectures (most urgent first), this week's plan and today's part of it. The coach
  is told never to invent data and never to write its own timetable: for "اعملي خطة" it explains what the data shows
  and the response carries `action: "plan"`, which the app turns into a "Open my plan" button (the real planner).
- Coach and subject Q&A now use the strong model first (cheap one as fallback); the subject tutor is told to say
  "not sure" rather than invent formulas, dates or exam questions.

New AI routes: `GET/DELETE /ai/procrastination` (saved coach chat + suggestions / clear it),
`GET/DELETE /ai/subject-qa/{slug}`. `POST /ai/procrastination` now also returns `action`.
Regenerate `docs/openapi.json` with `python -m scripts.export_openapi` (not done in this change).

## Known limits
- Reminders and the Firestore "due users" query are tested against an in-memory stand-in, not real Firestore/FCM. On first
  deploy: run `POST /users/me/test-notification` from a real phone, and check the Firestore console if the query asks for an index.
- Prompts were verified with fake model outputs only; run `scripts/try_planner.py` with the real key and review the output.
- A plan covers the current week only; work that does not fit rolls into next week's plan.
- The plan does not auto-rebuild when a lecture is added; the app should offer "update plan" (force=true).
