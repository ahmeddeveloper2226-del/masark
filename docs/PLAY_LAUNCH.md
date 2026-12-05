# Launching Masark on Google Play

Checked against Google Play's current requirements:

| Requirement | Status |
|---|---|
| Target the latest Android (API 35+) | ✅ targets API 36 (Flutter default), minimum Android 6 (API 23) |
| Android App Bundle (.aab) | ✅ `flutter build appbundle` builds it |
| 16 KB memory pages (Android 15+) | ✅ every native library is 16 KB-aligned (checked in the built bundle) |
| Signed with your own upload key | ⚠️ **you** create it once: `tools\make_upload_key.ps1` (step 1) |
| No plain http in store builds | ✅ an https build allows http only for the app's own 3D/map server on 127.0.0.1 |
| Permissions | ✅ only internet, notifications (asked at runtime) and push messaging. No location, contacts, photo/media access (photos are picked with the system picker) or advertising ID |
| Account deletion in the app | ✅ My account → Delete account: removes the account and **all** data, community posts and files included |
| Account deletion on the web | ✅ `https://YOUR-SERVER/delete-account` |
| Privacy policy (store listing + in the app) | ✅ `https://YOUR-SERVER/privacy`, linked from My account |
| User-generated content policy | ✅ community rules agreed before posting, word filter, report (3 reports hide a post), block users |
| Sign-in for reviewers | ⚠️ give a demo account in Play Console (step 5) |

---

## 0. Before anything: the backend on https

Play reviewers (and every student) need the backend on the internet with **https** — see "Backend" in
[IOS_LAUNCH.md](IOS_LAUNCH.md). In `backend/.env` set:
```
SUPPORT_EMAIL=your-support-address@example.com
```
(shown on the privacy and account-deletion pages; restart the backend after changing it).

## 1. The upload key (once)

```powershell
cd E:\masark\mobile
powershell -ExecutionPolicy Bypass -File tools\make_upload_key.ps1
```
It asks you for a password and creates `android\upload-keystore.jks` + `android\key.properties`
(both git-ignored). **Back up both files and the password** — every future update must be signed with them.

## 2. Build the bundle

Raise the version in `mobile/pubspec.yaml` for every upload (`version: 1.0.0+1` → `1.0.1+2` …; the number after
`+` must always go up), then:
```powershell
cd E:\masark\mobile
flutter build appbundle --release --dart-define=API_BASE_URL=https://YOUR-SERVER/api/v1
```
Result: `build\app\outputs\bundle\release\app-release.aab`.
If the build prints *"key.properties not found … signed with the DEBUG key"*, step 1 is missing.

## 3. Google sign-in on the Play build (once)

Google Play re-signs the app with its own key, so Google Sign-In needs that key's fingerprint too:
Play Console → your app → **Test and release → Setup → App signing** → copy the **SHA-1** and **SHA-256** of
the *App signing key certificate* (and of the *Upload key certificate*) → Firebase console → Project settings →
your Android app → **Add fingerprint** for each. Download the new `google-services.json` into `mobile/android/app/`.
(Without this, "Continue with Google" fails only in the version downloaded from Play.)

## 4. Play Console: create the app

https://play.google.com/console → **Create app**: name **مسارك - Masark**, default language Arabic, App, Free.

**Store listing**: short + full description (Arabic and English), the 512×512 icon
(`mobile/assets/icon/app_icon.png`), a 1024×500 feature graphic, and at least 2 phone screenshots.

**App content** (all required):
- **Privacy policy**: `https://YOUR-SERVER/privacy`
- **App access**: "All or some functionality is restricted" → add the demo account's e-mail and password.
- **Ads**: No ads.
- **Content rating**: fill the questionnaire. Category *Education*. Answer **yes** to "users can interact /
  share content" — the app has reporting, blocking, a word filter and community rules.
- **Target audience**: choose **13–15, 16–17, 18+**. (If you also tick *under 13*, Google's Families policy
  applies with extra rules; the students are preparatory/secondary, so 13+ fits.)
- **Data safety** — answer like this:
  - Data is encrypted in transit: **Yes**. Users can request deletion: **Yes** (`https://YOUR-SERVER/delete-account`).
  - Collected, *not shared*, *not optional* unless marked:
    - Personal info → **Name**, **Email address** (account management, app functionality); **Phone number** (optional).
    - Photos and videos → **Photos** (app functionality — community posts, optional).
    - Files and docs → **Files and docs** (app functionality — PDFs in the community, optional).
    - App activity → **Other user-generated content** (notes, explanations, posts, comments: app functionality).
    - App info and performance → none. Device or other IDs → **Device or other IDs** (the push-notification token: app functionality).
  - Shared with third parties: **No** (Firebase and the AI provider process data on the app's behalf, which counts as a service provider, not sharing).
- **Account deletion**: web link `https://YOUR-SERVER/delete-account`.
- **Government / financial / health / news**: No.

## 5. Testing, then production

- New **personal** developer accounts must run a **closed test with at least 12 testers for 14 days** before
  they can publish to production. Upload the .aab to *Closed testing*, add the testers' Gmail addresses, share
  the opt-in link, and keep them installed for 14 days.
- Organisation accounts can go straight to *Production* (an *Internal testing* run first is still a good idea).
- Then **Production → Create release** → upload the .aab → release notes → **Send for review**
  (first review usually takes a few days).

After it's live, put the Play link in `backend/.env` as `PLAY_STORE_URL=` (used by the "please update" screen).
