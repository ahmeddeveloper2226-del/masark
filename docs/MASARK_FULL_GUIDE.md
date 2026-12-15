# Masark (مسارك) — the complete guide

> Everything about the app in one place: what it is, every screen and feature and what it does, how points and AI
> work, privacy and safety, the technology, the API, how to run, test and launch it, and its current state.

---

## Contents
1. [What Masark is](#1-what-masark-is)
2. [Who it is for and the problems it solves](#2-who-it-is-for-and-the-problems-it-solves)
3. [The app at a glance (navigation)](#3-the-app-at-a-glance-navigation)
4. [Every feature, screen by screen](#4-every-feature-screen-by-screen)
5. [Points, ranks and the leaderboard](#5-points-ranks-and-the-leaderboard)
6. [How the AI is used (and kept honest)](#6-how-the-ai-is-used-and-kept-honest)
7. [Notifications](#7-notifications)
8. [Offline mode](#8-offline-mode)
9. [Community safety and moderation](#9-community-safety-and-moderation)
10. [Privacy, data and account deletion](#10-privacy-data-and-account-deletion)
11. [Design and experience](#11-design-and-experience)
12. [Technology](#12-technology)
13. [Project structure](#13-project-structure)
14. [Backend API (all endpoints)](#14-backend-api-all-endpoints)
15. [Where the data is stored](#15-where-the-data-is-stored)
16. [Running it (development)](#16-running-it-development)
17. [Tests](#17-tests)
18. [Launching: Google Play and App Store](#18-launching-google-play-and-app-store)
19. [Current state, limits and next steps](#19-current-state-limits-and-next-steps)
20. [Glossary (Arabic ↔ English names in the app)](#20-glossary-arabic--english-names-in-the-app)

---

## 1. What Masark is
**Masark** (مسارك, "your path") is a study companion for Egyptian preparatory and secondary students.
The student adds their subjects and the days their lectures come out (online lectures and in-person classes).
Masark then:
- tracks every lecture and its homework, and asks about new lectures on the right days;
- builds a realistic weekly study plan spread evenly over the week;
- helps the student **understand** each lecture (explain it to an AI study partner, then get quizzed on it);
- helps them **remember** it (spaced reviews, practice on weak spots);
- rescues them when they fall behind (a calm catch-up plan);
- connects them with their classmates (a community to share summaries, a weekly vote, a leaderboard).

Free, no ads, no tracking. Arabic first (right-to-left) and English. Light and dark mode.
Platforms: **Android** (ready for Google Play) and **iPhone** (project ready; needs a Mac to build and publish).

## 2. Who it is for and the problems it solves
**Audience:** students in preparatory (إعدادي) and secondary (ثانوي) school in Egypt, years 1–3, about 12–18 years old.

| Problem | How Masark helps |
|---|---|
| Online lectures and classes pile up; students lose track | Every lecture + homework tracked per subject; reminders on lecture days |
| Plans are missing or unrealistic (everything crammed into a few days) | A computed weekly plan, spread evenly, inside the student's real study hours |
| "Finished" lectures are forgotten by the exam | Explain-and-quiz, spaced reviews, weak-spot practice |
| Falling behind feels hopeless → giving up | A catch-up plan over 5 / 7 / 10 days |
| Studying alone; good summaries scattered in chats | A safe community per school year, weekly best-summary vote, points and ranks |

## 3. The app at a glance (navigation)
- **Opening screen** → **Sign in / Sign up** → **Onboarding** (first time) → the app.
- The app has a floating glass **dock** with 5 tabs:
  1. **Home** (الرئيسية) — today, insights, tools, reviews, catch-up, points.
  2. **Subjects** (المواد) — subject cards → subject page → lectures.
  3. **Plan** (الخطة) — the weekly AI study plan.
  4. **Coach** (المساعد) — AI coach and subject Q&A.
  5. **Community** (المجتمع) — posts, best of the week, leaderboard.
- **My account** (حسابي) opens from the logo (with a small person icon) at the top of Home.

---

## 4. Every feature, screen by screen

### 4.1 Start-up, opening screen and sign-in
- **Start-up / loading screen:** the brand animation — paths draw themselves toward the logo, the logo springs in
  with a glow and rotating rings. While loading, the paths keep "going and coming" instead of a spinner. When the
  student opens the app already signed in, the animation plays once (about 2 seconds).
- **Opening screen:** animated paths and logo, the headline «حوّل المحاضرات المتراكمة إلى مسار واضح ومُنظّم.», the
  three pillars **تنظيم / تحليل / تقدّم** (organise / analyse / progress), a replay button, a language switch, and
  "Continue to sign in".
- **Sign-in screen:** sign in, create account, or reset a forgotten password with e-mail; **Continue with Google**;
  **Sign in with Apple** on iPhone. Password strength meter on sign-up. Language switch.
- **Server checks at start-up:** a *maintenance* screen when the backend is in maintenance mode, and an
  *update required* screen when the installed version is below the minimum (with a link to the store).

### 4.2 Onboarding (first time only)
- Name, age, phone number (optional), school stage (prep / secondary) and year (1–3).
- **Study time:** hours on weekdays, hours on the weekend, and days off — used by the plans.
- **Subjects:** pick from the curriculum or type a custom one; set the online-upload days and in-person days for each;
  say **how many lectures already exist** and **how many are finished**, so Masark starts from where the student is.

### 4.3 Home (الرئيسية)
- **Greeting** with the number of things left today.
- **Progress card:** overall progress (donut) and counts.
- **Motivating quote of the day** (Quran verses / quotes) — tap to open "Motivate me".
- **Catch-up card:** appears when the student is behind ("Fallen behind? We'll get you back"), or shows the progress
  of an active catch-up plan.
- **Today's review (مراجعة اليوم):** lectures due for spaced review, with a "Review" button each.
  If finished lectures have no notes and no test yet, a card says they are waiting for notes.
- **Points card:** rank medal, points, progress to the next rank, rank in the school year → opens the leaderboard.
- **This week's plan card:** what today's plan holds → opens the Plan tab.
- **Study insights:** current **streak** (days in a row), **this week vs last week**, **on-time rate**, and a
  **14-day activity chart** (tap a day to see its number).
- **Tools grid:** Calendar, Motivate me, Calculator, 3D skeleton, World map, Weak spots, Ask the assistant.
- **"Any new lectures?"** — on a subject's lecture day, asks whether the lecture came out: *Add lecture* or *No lecture*.
  Grouped by subject.
- **What's left for you:** today's tasks **grouped by subject**; each lecture shows its watch / homework ticks,
  due date (overdue in red), and the **Notes** and **Test yourself** buttons.
- **Progress by subject** bars.
- Pull down to refresh.

### 4.4 Subjects (المواد)
- **Subject tiles** (same design as the website): colour gradient, floating glass icon badge, percentage pill,
  big faint watermark icon, name, "done of total", animated progress bar; "3D", "MAP" or "fx" tag on Biology,
  Geography and Math; a dashed **Add a subject** tile. Tiles pop in one after another.
- **Add / edit subject:** pick from the catalog or custom name; online-upload days; in-person days; exam date;
  (when adding) existing and finished lectures.
- **Subject page:**
  - schedule summary, edit / delete the subject;
  - **Add lecture** (online or in-person, date, lesson name, link, duration, homework minutes);
  - **Weak spots of this subject** button (when there are any);
  - **Ask the assistant** about this subject; the subject's tool (calculator / skeleton / map);
  - **lecture cards:** "Lecture 3 · lesson name" (tap the pencil to add / change the lesson name — the number always
    stays), online/in-person and date tags, due date, open the lecture link, delete;
    **Mark lecture done** (watched + homework in one tap, tap again to undo), separate **Watched** and
    **Homework done** chips, **Notes & rules** and **Test yourself** buttons (a dot shows saved content), and a hint
    when a finished lecture has nothing to review yet.

### 4.5 Notes & rules (per lecture)
- Two text areas — notes and rules/formulas — saved automatically when closing. Used later by spaced reviews.

### 4.6 Test yourself (اختبر فهمك) — explain, then get quizzed
1. The app says: *to make sure you really understood the lecture, explain it.*
2. The student **explains the lecture to the AI** in their own words; the AI answers like a classmate, asks follow-up
   questions and corrects mistakes, until the student says they finished.
3. **Start the test:** the AI writes 3–5 questions **only from what the student explained** (and the corrections).
4. Each answer is graded **correct / almost / not quite** with a short correction; a progress bar shows question n of N.
5. The score is computed by the app (correct = 1, almost = ½). **Passing (≥ 50%) marks the lecture done everywhere**
   (watched + homework, the plan, the subject counts). Missed questions become **weak spots**.
6. **Lecture summary** and **test again** are available after the test. The whole chat is saved per lecture.

### 4.7 Weekly study plan (الخطة)
- **Generate** with an optional note ("physics exam Thursday", "busy Monday"); **regenerate** any time
  (ticked tasks are kept).
- How the schedule is made (by code, not by the AI):
  - only lectures that exist, never before their date; overdue work first, then nearest deadlines;
  - homework always after watching; within a subject, earlier lectures first; no subject hogs a day;
  - inside the student's hours per day (weekday / weekend / days off), with time kept for lectures not uploaded yet;
  - **spread evenly**: each study day gets its fair share of the week's work (usually 1–2 lectures a day),
    only work due *that same day* may go over the share;
  - what doesn't fit is listed honestly ("doesn't fit this week") — never dropped.
- **Week strip** (tap a day; smooth cross-fade), summary with progress, **tasks grouped by subject** with badges
  (overdue / late / due soon / exam), estimated minutes, AI tip of the day, warnings (overload, exam risk, late homework).
- Ticking a plan task ticks the lecture everywhere, and the other way round.

### 4.8 Spaced review (المراجعة)
- Every finished lecture comes back after **1, 3, 7, 14, 30, 60 days**.
- A review = **3 questions from the student's own notes and explanation**, graded like the test.
- Score ≥ 80% → longer gap; 50–80% → same gap; < 50% → back to tomorrow.
- At most 6 reviews a day (most overdue / weakest first).
- Only lectures with notes or a "Test yourself" chat are reviewed; the others are counted and the app asks the student
  to add notes or test themselves.
- Points only for reviews that were due (no farming).

### 4.9 Weak spots (نقاط ضعفي)
- Every wrong or half-right answer (tests and reviews) is saved with the question, the student's answer and the correction.
- Filter by subject; **Practise** (answer again → graded) — right twice in a row = **fixed** (+points);
  **I know it now** dismisses it.

### 4.10 Catch-up plan (خطة اللحاق)
- Appears when the student has ≥ 3 overdue items or ≥ 2.5 hours of overdue work.
- Shows how much is overdue, the work in minutes and the oldest item; choose **5, 7 or 10 days**.
- The overdue work (oldest first) is spread **evenly** over those days, inside the student's hours, keeping ~30% of each
  day free for new lectures. If it truly doesn't fit, the plan gets longer and says so.
- Day cards with ticks (same ticks as everywhere), a progress ring, "Today" highlighted; finishing it all = +50 points;
  rebuild or cancel any time. Built by code only (no AI).

### 4.11 Coach (المساعد)
- **Study coach:** a chat that knows the student's real situation (subjects, what's left, overdue work, plan) and helps
  with procrastination and motivation without inventing facts; can suggest opening the plan.
- **Subject Q&A:** pick a subject and ask questions about it. Both chats are saved and can be reset.

### 4.12 Community (المجتمع) — one per school year
- **Posts:** search, filter by subject (your subjects first), type (summary / explanation), newest / most helpful, "my posts".
- **Post card:** author with rank medal, time, subject and type, lesson name, text preview, **photos** (grid, full-screen
  viewer with swipe and zoom), **PDFs** (open), and actions **Helpful** (مفيد), **Comments**, **Vote**.
- **Share a summary:** choose summary or explanation, subject, lesson name, text, and up to 8 attachments —
  photos from the gallery, the camera, or a PDF — uploaded with progress, then publish (+15 points).
- **Post page:** full post, comments (write / delete), report, block the author, delete your own post.
- **Best of the week:** one vote per subject per week (can be moved; not for your own post); a live race per subject
  (top 3 with vote bars), "voting closes in N days", **last week's winners** (gold badge on the post, +60 points)
  and the **hall of fame**.
- **Leaderboard** (see section 5).
- Safety: see section 9.

### 4.13 Tools
- **3D skeleton** (Biology): rotate, zoom, tap bones (Arabic + Latin names, facts), regions, quiz mode, search.
- **World map** (Geography): flat map or globe; countries, capitals, cities, rivers, lakes, seas, mountains, deserts;
  layers; quiz mode; search. (Both are the website's tools running inside the app, optimised for phones.)
- **Scientific calculator** (Math): functions, degrees / radians, powers, roots, factorial, and a quadratic solver.
- **Calendar:** all lectures by month and week, per subject, coloured by done / overdue.
- **Motivate me:** motivating quotes and verses.

### 4.14 My account (حسابي)
- Profile and **study time** (weekday / weekend hours, days off).
- Language (Arabic / English) and theme (system / light / dark).
- **Reminders:** notifications on/off, daily reminder time, optional morning "today's plan" reminder,
  **send a test notification**, and a warning with **Open settings** if notifications are blocked on the phone.
- **Privacy policy** and **Account & data deletion** links.
- **Log out** and **Delete account** (deletes everything).

---

## 5. Points, ranks and the leaderboard
| Action | Points |
|---|---|
| A lecture fully done (watched + homework) | +10 |
| Test yourself (first finished test of a lecture) | +4 per correct answer (+2 per "almost"), up to +20 |
| A spaced review that was due | +6 (+4 more if ≥ 80%) |
| A weak spot fixed | +5 |
| A whole catch-up plan finished | +50 |
| A post shared | +15 |
| Someone marked your post helpful | +2 |
| Someone voted for your post | +3 |
| Best of the week in a subject | +60 |

- **Ranks** (by all-time points): Seed 0 · Explorer 100 · Achiever 300 · Star 700 · Expert 1500 · Master 3000 · Legend 6000
  (بذرة، مستكشف، مجتهد، نجم، خبير، أستاذ، أسطورة), each with its own medal and colours.
- **Leaderboards:** my school year or everyone × this week or all time; podium for the top 3; your own place even if
  you're outside the list. Weeks run Saturday → Friday.
- **Fair:** every award happens once and is taken back if undone (un-ticking a lecture, deleting a post).
- **Privacy:** names shown as first name + initial; anyone can **hide** themselves (they keep their place, unseen).

## 6. How the AI is used (and kept honest)
- Model provider: **Groq** (gpt-oss-120b, falling back to gpt-oss-20b).
- Used for: the plan's explanation and daily tips, understanding the student's plan note, the coach, subject Q&A,
  the explain chat, quiz questions and grading, lecture summaries, review questions.
- **Not** used for: placing tasks on days (plan and catch-up are computed), scores (computed), points, deadlines.
- **Grounding:** numbers and subject names in AI text are checked against the real data; anything invented is replaced
  by a safe template. The coach receives the student's real numbers. Quiz and review questions come only from the
  student's own explanation and notes. If the AI is down, every feature still works (plans are still built).

## 7. Notifications
- **Daily reminder** at the student's time (default 18:00) with what's left today (or today's plan); nothing to do →
  no push. Optional **morning plan reminder**. Missed reminders (server off > 2 h) are skipped, never sent late;
  never duplicated.
- Android: a high-priority "Study reminders" channel with the app's icon; notifications also show while the app is open.
  iPhone: push via APNs.
- The phone token is registered with retries (slow internet), re-tried when returning to the app; blocked
  notifications are detected with a shortcut to settings.

## 8. Offline mode
- The last answer of every screen is saved on the phone (per account): Home, subjects, lectures, plan, calendar...
- Ticks made offline (lecture watched / homework / plan task) are queued, shown immediately everywhere, and sent in
  order when the connection is back ("N changes will sync" → "synced ✓").
- A slim banner shows when offline. AI features, posting and uploads need internet.

## 9. Community safety and moderation
- Community **rules** must be accepted once before the first post or comment (no insults, bullying, inappropriate
  content or personal data).
- **Word filter** (Arabic and English) refuses insulting / sexual words in posts and comments.
- **Report:** 3 different students reporting a post hide it automatically.
- **Block:** blocking a student hides their posts and comments from you and yours from them.
- Posts are only visible inside the same school year. File uploads are checked by their real content
  (only JPG / PNG / WebP photos up to 8 MB and PDFs up to 20 MB), with daily limits (12 posts, 60 uploads).

## 10. Privacy, data and account deletion
- Collected: account (name, e-mail, photo from Google/Apple), study profile (stage, year, study hours, optional phone),
  study data (subjects, lectures, plan, notes, chats, tests, reviews, points), community content (posts, photos, PDFs,
  comments, votes, reports), and a notification token.
- Used only to run the app. **No ads, no tracking, never sold.** Services: Google Firebase (sign-in, database,
  notifications) and Groq (AI processing).
- **Delete account** in the app removes everything: the account, all study data, and the student's community posts,
  files, comments, helpful marks, votes, leaderboard entries and blocks.
- Public pages served by the backend: **`/privacy`** (privacy policy) and **`/delete-account`** (how to delete,
  including by e-mail), in Arabic and English; linked from My account.

## 11. Design and experience
- Brand: deep teal (#073E47) and turquoise (#14B8A2 / #0D9488); logo = an "M" made of a winding road with a graduation cap.
- Fonts: Cairo (Arabic) and Plus Jakarta Sans (English).
- Aurora-path background (drifting colour plumes, glowing routes with running lights), glass cards, smooth
  animations (cascading cards, spring buttons, sliding dock pill, cross-fading tabs and days).
- Performance: no live blur under cards, background animation pauses while scrolling, phones asked for 90/120 Hz,
  3D skeleton draws only when something changes, map pans with a snapshot while dragging.

## 12. Technology
| Part | Technology |
|---|---|
| App | Flutter 3.44 (Dart), Riverpod, Dio, Firebase Auth / Messaging, google_sign_in, sign_in_with_apple, webview_flutter, image_picker, flutter_svg, shared_preferences, google_fonts |
| Native code | Android `MainActivity.kt` (notification channel, foreground notifications, PDF picker, 90/120 Hz); iOS `MasarkNativePlugin.swift` (PDF picker, notification settings) |
| Backend | Python 3.12, FastAPI, Pydantic, slowapi (rate limits), APScheduler (reminders), structlog |
| Database | Google Firestore |
| AI | Groq (gpt-oss-120b / 20b) |
| Files | Community photos / PDFs on disk in a Docker volume (`uploads`) |
| Running | Docker Compose (container `masark-api`, port 8001 → 8000) |
| Web tools | The website's 3D skeleton (three.js) and world map (canvas), served to a WebView from a tiny server inside the app on 127.0.0.1 |

Rules enforced in code: weekly plan engine (`backend/app/services/planner/engine.py`), catch-up (`catch_up.py`),
spaced review (`reviews.py`), weak spots (`weak_spots.py`), points (`points.py`), community (`community.py`),
moderation (`moderation.py`), grounding of AI text (`grounding.py`).

## 13. Project structure
```
masark/
├─ backend/                 FastAPI app (Docker)
│  ├─ app/api/routes/       ai, app_config, auth, community, learning, legal, lecture_study, lectures,
│  │                        notifications, study_plan, subjects, users
│  ├─ app/services/         planner/, catch_up, reviews, weak_spots, points, community, moderation,
│  │                        file_store, docstore, groq_service, grounding, notification_service, reminders, ...
│  ├─ app/jobs/scheduler.py reminder job (every 15 min)
│  ├─ tests/                128 tests
│  ├─ .env, secrets/        (not in git)
│  └─ Dockerfile
├─ mobile/                  Flutter app
│  ├─ lib/features/         auth, boot, home, subjects, plan, coach, community, review, weak_spots, catch_up,
│  │                        lecture_tools, onboarding, profile, shell, tools
│  ├─ lib/core/             api (client + offline store), l10n (Arabic/English), theme, notifications, web
│  ├─ lib/state/            providers (Riverpod)
│  ├─ lib/widgets/          shared widgets (glass card, dock, path stage, subject tile icons, ...)
│  ├─ assets/web/           website files for the 3D skeleton and map
│  ├─ android/, ios/        native projects
│  ├─ tools/                setup_android.ps1, sync_web_tools.ps1, make_upload_key.ps1
│  └─ test/                 30 tests
├─ docs/                    PLAY_LAUNCH.md, IOS_LAUNCH.md, MARKETING_BRIEF.md, this guide
└─ docker-compose.yml
```

## 14. Backend API (all endpoints)
All under `/api/v1` and require a Firebase sign-in token, except where noted.

| Area | Endpoints |
|---|---|
| Health & public | `GET /health` · `GET /privacy` · `GET /delete-account` · `GET /api/v1/app/config` (maintenance, minimum versions, store links) |
| Auth & profile | `POST /auth/session` · `POST /auth/logout` · `GET/PATCH/DELETE /users/me` · `POST /users/me/onboarding` · `POST/DELETE /users/me/fcm-token` · `POST /users/me/test-notification` |
| Subjects | `GET /subjects/catalog` · `GET/POST /subjects` · `PATCH/DELETE /subjects/{id}` · `POST /subjects/{id}/slots/dismiss` · `GET /slots/pending` |
| Lectures | `GET/POST /subjects/{id}/lectures` · `PATCH/DELETE /subjects/{id}/lectures/{lid}` |
| Home | `GET /home/today` · `GET /home/progress` · `GET /home/calendar` |
| Lecture study | `GET/PUT .../lectures/{lid}/notes` · `GET/POST/DELETE .../explain` · `POST .../explain/quiz` · `POST .../explain/summary` |
| Plan | `GET /study-plan/current` · `POST /study-plan/generate` · `PATCH /study-plan/tasks/{task_id}` |
| AI coach | `GET/POST/DELETE /ai/procrastination` · `POST /ai/subject-qa` · `GET/DELETE /ai/subject-qa/{slug}` |
| Review | `GET /reviews/due` · `POST .../lectures/{lid}/review/questions` · `.../review/grade` · `.../review/complete` |
| Weak spots | `GET /weak-spots` · `POST /weak-spots/{id}/answer` · `DELETE /weak-spots/{id}` |
| Catch-up | `GET/POST/DELETE /catch-up` |
| Points | `GET /me/points` · `PATCH /me/leaderboard` · `GET /leaderboard?scope=grade|all&period=week|all` |
| Community | `GET /community/subjects` · `GET/POST /community/posts` · `GET/DELETE /community/posts/{id}` · `POST .../helpful` · `POST .../vote` · `POST .../report` · `GET/POST .../comments` · `DELETE .../comments/{cid}` · `GET /community/best` · `POST/DELETE /community/users/{uid}/block` · `POST /community/files` · `GET /community/files/{id}` (public by unguessable id) |
| Admin | `POST /admin/jobs/run-reminders` (needs the admin key header) |

Interactive docs while developing: `http://<server>:8001/docs`.

## 15. Where the data is stored
- **Firestore** — `users/{uid}` (profile) with sub-collections: `subjects` → `lectures`, `study_plans`, `lecture_notes`,
  `lecture_explain`, chats, `points_log`, `weak_spots`, `catch_up`, `blocked`, daily counters, `notifications_log`.
  Shared collections: `leaderboard`, `leaderboard_weeks`, `community/{grade}/posts` (+ `comments`, `helpful`),
  `community/{grade}/votes`, `community/{grade}/winners`, `uploads`, `blocks`.
- **Disk (Docker volume `uploads`)** — community photos and PDFs.
- **The phone** — language, theme, offline copies of screens, the offline queue, "community rules accepted".

## 16. Running it (development)
- **Backend:** Docker Desktop running → from the repo root: `docker compose up -d --build`.
  Needs `backend/.env` and `backend/secrets/firebase-service-account.json` (never committed).
  API on `http://<PC IP>:8001/api/v1`.
- **App:** Flutter is at `E:\flutter_windows_3.44.4-stable`; from `mobile/`: `flutter run` (debug) or
  `flutter run --release`. The app's default server is the public `https://masark.weghtk.dpdns.org/api/v1`
  (the backend on the PC, published through a Cloudflare tunnel), so installed apps work from anywhere while the PC,
  `masark-api` and Weghtk's containers are running. To test against the PC directly on the same Wi-Fi:
  `--dart-define=API_BASE_URL=http://<PC IP>:8001/api/v1`.
- **Share the app:** `https://masark.weghtk.dpdns.org/get` downloads the latest APK (QR card in `downloads/qr-masark.png`).

## 17. Tests
- Backend: **128 tests** (plans, spreading, grounding, reviews, weak spots, catch-up, points anti-cheating, community,
  votes, moderation, uploads, account deletion, store pages) — run inside Docker:
  `docker run --rm -v E:\masark\backend:/src -w /src --user root -e SECRET_KEY=test -e GROQ_API_KEY=test masark-api:latest python -m pytest -q`
- App: **30 tests** (translations, dates, calculator, models, insights, grouping, offline queue) — `flutter test`.
- `flutter analyze` is clean.

## 18. Launching: Google Play and App Store
- **Google Play** — see `docs/PLAY_LAUNCH.md`: create the upload key (`tools/make_upload_key.ps1`), backend on https,
  `flutter build appbundle --release --dart-define=API_BASE_URL=https://…`, add Play's signing fingerprints to Firebase,
  fill the Play Console forms (data safety answers included), closed test with 12 testers for 14 days for new personal accounts.
  Already compliant: target API 36, App Bundle, 16 KB pages, minimal permissions, https-only store builds, in-app +
  web account deletion, privacy policy, user-content safety.
- **App Store** — see `docs/IOS_LAUNCH.md`: Apple Developer account, App ID with Push + Sign in with Apple, APNs key in
  Firebase, `GoogleService-Info.plist`, then on a Mac `bash ios/setup_ios.sh`, Xcode signing, `flutter build ipa`,
  App Store Connect (privacy URL, support URL, demo account, screenshots).

## 19. Current state, limits and next steps
- **Works today** on Android phones anywhere, through `https://masark.weghtk.dpdns.org` (while the PC is on).
- **Before the public launch:** set `SUPPORT_EMAIL`, register the upload key's fingerprints in Firebase (Google sign-in),
  create the Play upload key, build and test the iPhone version on a Mac.
- **Community files** are stored on the server's disk — back up the `uploads` volume, or move to cloud storage later
  (only `file_store.py` changes; the Firebase project has no Storage bucket yet).
- The best-of vote is **weekly** (no monthly vote).
- The reminder scheduler runs inside the backend (one instance); for many servers, switch to Cloud Scheduler
  (`SCHEDULER_ENABLED=false` + the admin endpoint).

## 20. Glossary (Arabic ↔ English names in the app)
| Arabic | English |
|---|---|
| مسارك | Masark |
| الرئيسية · المواد · الخطة · المساعد · المجتمع · حسابي | Home · Subjects · Plan · Coach · Community · My account |
| المطلوب منك | What's left for you |
| نزلت محاضرة جديدة؟ | Any new lectures? |
| خلصت المحاضرة (مشاهدة + واجب) | Mark lecture done (watched + homework) |
| ملاحظات وقواعد | Notes & rules |
| اختبر فهمك | Test yourself |
| مراجعة اليوم | Today's review |
| نقاط ضعفي | Weak spots |
| خطة اللحاق | Catch-up plan |
| مجتمع دفعتك · ملخص · شرح · مفيد · صوّت · أفضل الأسبوع · لوحة الشرف · المتصدرين | Your class community · Summary · Explanation · Helpful · Vote · Best of the week · Hall of fame · Leaderboard |
| بذرة · مستكشف · مجتهد · نجم · خبير · أستاذ · أسطورة | Seed · Explorer · Achiever · Star · Expert · Master · Legend |
| حفّزني | Motivate me |
| الهيكل العظمي 3D · خريطة العالم · الآلة الحاسبة · التقويم | 3D skeleton · World map · Calculator · Calendar |
