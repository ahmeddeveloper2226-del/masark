# Launching Masark on iPhone (App Store)

The iOS project is ready in `mobile/ios/` (bundle ID **com.masark.app**, iPhone, iOS 15+).
iPhone apps can only be built and uploaded **from a Mac**, so the steps below are done there.
Everything that could be prepared on Windows already is: the Xcode project, app icon, launch
screen, permissions texts, push-notification and Sign in with Apple capabilities, Apple's privacy
manifest, the native code (PDF picker, notification settings) and the App Store rules for the
community (report, block, word filter, community rules).

---

## What you need

| | |
|---|---|
| Apple Developer Program account | $99 / year, https://developer.apple.com/programs/ (enrolment can take 1-2 days) |
| A Mac | macOS 14+ with **Xcode 16+** (App Store), and an iPhone for testing (optional, the Simulator works too) |
| Flutter on the Mac | https://docs.flutter.dev/get-started/install/macos (then `flutter doctor`) |
| CocoaPods | `sudo gem install cocoapods` (or `brew install cocoapods`) |
| The backend on **https** | Apple blocks plain `http` to internet servers. Put the backend on a server with a domain + SSL (see "Backend" below) |

---

## 1. Apple Developer: the App ID (once)

1. https://developer.apple.com/account -> **Certificates, Identifiers & Profiles** -> **Identifiers** -> **+** -> App IDs -> App.
2. Bundle ID (Explicit): `com.masark.app`, description "Masark".
3. Capabilities: tick **Push Notifications** and **Sign In with Apple**. Save.

## 2. Push notifications key (once)

1. Same page -> **Keys** -> **+** -> name "Masark APNs", tick **Apple Push Notifications service (APNs)** -> Continue -> Register.
2. **Download** the `.p8` file (only possible once: keep it safe) and note the **Key ID** and your **Team ID** (top right of the page).
3. Firebase console -> project **masark-38cee** -> Project settings -> **Cloud Messaging** -> Apple app configuration ->
   **APNs Authentication Key** -> Upload the `.p8`, enter Key ID and Team ID.

## 3. Firebase: add the iPhone app (once)

1. Firebase console -> Project settings -> General -> **Add app** -> **iOS**.
2. Bundle ID `com.masark.app`, nickname "Masark iOS". App Store ID can stay empty for now.
3. **Download `GoogleService-Info.plist`** and put it in `mobile/ios/Runner/`
   (it is git-ignored, like `google-services.json` on Android).
4. Authentication -> Sign-in method:
   - **Google**: already on. (After adding the iOS app, download GoogleService-Info.plist again if it has no `CLIENT_ID`.)
   - **Apple**: turn it **on** (no extra fields needed for the iPhone app).

## 4. On the Mac: first build

```bash
git clone https://github.com/ahmeddeveloper2226-del/masark.git
cd masark/mobile
# copy GoogleService-Info.plist into ios/Runner/ first
bash ios/setup_ios.sh          # fills Google Sign-In ids into Info.plist, flutter pub get, pod install
open ios/Runner.xcworkspace    # always the .xcworkspace, not the .xcodeproj
```

In Xcode: select **Runner** (blue icon) -> target **Runner** -> **Signing & Capabilities**:
- tick **Automatically manage signing**, choose your **Team**;
- check that **Push Notifications** and **Sign in with Apple** are listed (they come from `Runner.entitlements`).

Run on a phone or the Simulator (push notifications need a real iPhone):

```bash
flutter run --release --dart-define=API_BASE_URL=https://YOUR-SERVER/api/v1
```

Test: sign in with Google and with Apple, add a subject, tick a lecture, test notifications
(Profile -> test notification), open the 3D skeleton and the map, share a post with photos and a PDF.

## 5. App Store Connect: the app page (once)

https://appstoreconnect.apple.com -> **Apps** -> **+** -> New App:
- Platform iOS, name **مسارك - Masark** (or any free name), primary language Arabic, bundle ID `com.masark.app`, SKU `masark-ios`.

Fill in:
- **Privacy Policy URL** (required): a page saying what is collected (name, e-mail, study data,
  community posts and photos), why (the app's features), that nothing is sold or used for ads, and how
  to delete the account (in the app: Profile -> Delete account).
- **Support URL** (required): a page or contact address for students.
- **App Privacy** (data collection): Contact info (name, e-mail), User content (photos, posts,
  other content), Identifiers (user ID); all *linked to the user*, *not used for tracking*, purpose *App functionality*.
- **Age rating**: answer the questionnaire; because students post content (the community), say yes to
  "user-generated content" — the report / block / word filter / rules are already in the app.
- **App Review information**: a **demo account** (e-mail + password of a test student with a subject
  and a few lectures) so the reviewer can sign in, and a note:
  *"Study planner for Egyptian secondary students. Community: posts are limited to the student's grade,
  can be reported (3 reports hide a post), authors can be blocked, abusive words are filtered."*
- Screenshots: 6.9" (iPhone 16 Pro Max) and 6.5" sizes — take them in the Simulator (Cmd+S).

## 6. Upload a build

```bash
cd masark/mobile
flutter build ipa --release --dart-define=API_BASE_URL=https://YOUR-SERVER/api/v1
```

Then either open `build/ios/archive/Runner.xcarchive` in Xcode -> **Distribute App** -> App Store Connect,
or use the **Transporter** app with `build/ios/ipa/*.ipa`.

The build appears in App Store Connect -> **TestFlight** after ~15 minutes: install it on your iPhone
with the TestFlight app to check it, then add it to the version and **Submit for Review**.

Each new upload needs a higher build number: raise `version:` in `mobile/pubspec.yaml`
(e.g. `1.0.0+2`, or `1.0.1+3`).

---

## Backend (needed for both stores)

The app talks to `API_BASE_URL`, by default the public **https** address `https://masark.weghtk.dpdns.org/api/v1`
(the backend on the owner's PC through a Cloudflare tunnel, see `docs/INTERNET_AND_QR_HANDOFF.md`).
To move it to a dedicated server later:
1. Run the same Docker setup (`docker compose up -d --build`) on a server (any VPS).
2. Point a domain at it and put HTTPS in front (Caddy or nginx + Let's Encrypt), forwarding to port 8001.
3. Copy `backend/.env` and `backend/secrets/` to the server (never commit them).
4. Build both apps with `--dart-define=API_BASE_URL=https://your-domain/api/v1`.
5. After publishing, set `PLAY_STORE_URL` / `APP_STORE_URL` in the backend `.env`
   (used by the "update required" screen).

Community photos/PDFs live in the Docker volume `uploads` on that server; back it up, or move
`backend/app/services/file_store.py` to cloud storage later (only that file changes).

## What is iPhone-specific in the code

| File | What it does |
|---|---|
| `ios/Runner/Info.plist` | Arabic app name, permission texts (photos, camera), push in background, local-network exception for the built-in 3D/map server, Google Sign-In ids |
| `ios/Runner/Runner.entitlements` | Push Notifications + Sign in with Apple |
| `ios/Runner/PrivacyInfo.xcprivacy` | Apple privacy manifest (no tracking; data used for app features) |
| `ios/Runner/MasarkNativePlugin.swift` | PDF picker (Files app) and notification permission / settings, same channels as Android's `MainActivity.kt` |
| `ios/Runner/AppDelegate.swift` | registers the plugin and lets Firebase show notifications |
| `ios/Podfile` | iOS 15 minimum for every library |
| `ios/setup_ios.sh` | one-time setup on the Mac |
