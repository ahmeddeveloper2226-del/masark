# Masark (مسارك) — Flutter app

Android first (you build on Windows). iPhone later: needs a Mac or a cloud build service.

## What is in this phase
Design system (your website's turquoise/aurora/glass look, Cairo font, light + dark, Arabic RTL + English),
sign-in (Google, email/password, Apple on iPhone), onboarding (4 steps), Home (progress, "any new lectures?" cards,
today's tasks you tick off), Subjects (add from the catalog or custom, weekly schedule, lectures with watch/homework),
Profile (language, theme, reminder time, test notification, sign out, delete account), push notifications.

## Phase 2 (everything from the website)
- **Plan tab**: this week's plan from the backend planner. Week strip (Sat..Fri), tick tasks (ticks the lecture too),
  reason badges (overdue / due soon / exam), AI summary + day tips (fact-checked on the server), warnings, work that
  does not fit, "Update plan" with an optional note ("Physics exam on Thursday").
- **Coach tab**: grounded study coach (sees your real subjects, lectures and plan; for plan requests it shows an
  "Open my plan" button instead of inventing one) + "Ask a subject" tutor per subject. Chats are saved.
- **Lecture tools** on every lecture card: Notes & rules (auto-saved on close) and "Got it? Explain" (teach the AI
  classmate, then Finish & summarize).
- **Home**: today's-plan card, tools (Calendar, Motivate me, Calculator, Ask the coach), progress per subject,
  verse/quote of the day.
- **Calendar** (months -> weeks -> lectures), **Motivate me** (verses + quotes, changes every 3 minutes, your stats),
  **Calculator** (scientific, DEG/RAD, Ans, history, quadratic solver; also on the Math subject page).
- **Profile**: study hours / off days (what the planner uses) and the optional morning plan reminder.
- **3D skeleton** (Biology) and **world map** (Geography): the website's own tools, run unchanged in a WebView
  (Home -> Tools, or the subject page). See below.

## 3D skeleton + world map (WebView)
Why a WebView and not a native rewrite: both tools are large, tested Three.js / d3-geo programs (procedural 3D
bones, orbit camera, bone cards, quizzes; globe + flat map, layers, search, quizzes, Natural Earth data). Flutter
has no mature 3D engine, so a rewrite would take weeks and still look worse. The WebView runs the exact same code
as the website, works offline, and every fix on the website reaches the app with one sync.

How it works: the files are bundled under `assets/web/` and served by a tiny server inside the app on
`http://127.0.0.1:<random port>` (`lib/core/web/local_asset_server.dart`), because Android blocks ES modules,
import maps and `fetch()` on `file://` pages. The app's entry pages are `assets/web/skeleton.html` / `map.html`
+ `assets/web/assets/js/app-tool.js` (theme, language, Android back button closes panels first).

**Once (and whenever the website's tools change), copy the website files in:**
```powershell
powershell -ExecutionPolicy Bypass -File tools\sync_web_tools.ps1
```
It reads `Desktop\for_claudecode\masark.zip` (or `Desktop\masark_web\frontend`; pass `-Source <zip or folder>` for
another place) and warns if a folder is missing from `pubspec.yaml`. Then re-run `tools\setup_android.ps1` once:
it now adds a network security config that allows http to 127.0.0.1 only (needed for release builds).
Without the sync the app still builds; the two tools show a "files missing" message.
iPhone later: add `NSAllowsLocalNetworking` to Info.plist for the localhost server.

## Setup (Windows, once)
```powershell
cd masark            # this folder
powershell -ExecutionPolicy Bypass -File tools\setup_android.ps1 -AllowHttp
flutter pub get
dart run flutter_launcher_icons       # makes the app icon from assets\icon\app_icon.png
flutter analyze                        # should print: No issues found!   (see below if not)
flutter test                           # unit tests
```

## Run
1. Start the backend in Docker, from the repository root: `docker compose up -d --build`
   (it keeps running in Docker Desktop; port 8001).
2. Run the app:
   - Real phone: `flutter run` (default API: https://masark.weghtk.dpdns.org/api/v1, works anywhere).
     Testing against the PC directly on the same Wi-Fi: `flutter run --dart-define=API_BASE_URL=http://<PC IP>:8001/api/v1`
   - If the PC's IP changed (`ipconfig`): `flutter run --dart-define=API_BASE_URL=http://<PC IP>:8001/api/v1`
   - Android emulator: `flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8001/api/v1`

## Google sign-in checklist (the usual reasons it fails)
- Firebase console -> Authentication -> Sign-in method: **Google** and **Email/Password** enabled.
- Firebase console -> your Android app has the **SHA-1** of the key you run with. Debug key:
  `keytool -list -v -keystore $env:USERPROFILE\.android\debug.keystore -alias androiddebugkey -storepass android -keypass android`
  (the SHA-1 in your current google-services.json is the debug one; a **release/Play** build needs its own SHA-1 added.)
- Package name is exactly `com.masark.app` (the setup script prints it).
- Console shows `ApiException: 10` = SHA-1 missing or wrong. `ApiException: 12500` = Google sign-in not enabled / email missing on the project.

## Notes
- Firebase is initialised from code (lib/firebase_options.dart), so the Gradle google-services plugin is not needed.
  Keep google-services.json for reference; it is not read at runtime.
- Never call the backend's /auth/logout from the app: it signs the student out on ALL devices. Sign-out here removes
  this phone's push token and signs out locally.
- Foreground pushes show as a banner; closed-app pushes are shown by Android. The reminder channel
  `masark_reminders` is created by Android on first use of the backend's default; custom channel sound/importance comes later.
- The device timezone is not sent yet: reminders use Africa/Cairo (the backend default) until the profile screen gains a timezone picker.

## If `flutter pub get` or `flutter analyze` complains
I could not compile this project where I wrote it (no Flutter SDK there), only syntax-check it and cross-check
imports, translation keys and parameter names. So expect a few small errors. Paste me the **full output** of
`flutter pub get` and `flutter analyze` and I will fix them in one round.
