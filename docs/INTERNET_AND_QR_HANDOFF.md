# Masark on the internet + install QR code — handoff (2026-12-10)


## Result
- Public address: **https://masark.weghtk.dpdns.org** (`/health`, `/api/v1/...`, `/privacy`, `/delete-account` all
  answer from the internet).
- Install link for phones: **https://masark.weghtk.dpdns.org/get** → downloads the Android app.
- QR card: `downloads/qr-masark.png` (Masark colours, app icon in the middle, opens the link above).
- Android app built for the public address: `downloads/masark.apk` (62.6 MB, release, signed with the upload key in
  `mobile/android/key.properties`).

## How it reaches the internet (important)
- The domain `weghtk.dpdns.org` and the Cloudflare account belong to the owner. Masark rides on the **Weghtk
  Cloudflare tunnel** (tunnel name `weghtk`), which runs as the `weghtk-cloudflared-1` container of the Weghtk
  project (`E:\Weghtk\deploy`).
- In Cloudflare > **Networking > Tunnels > weghtk > Routes** a Published application route was added:
  `masark.weghtk.dpdns.org` → `http://host.docker.internal:8001`
  (`host.docker.internal` = this PC as seen from a container; 8001 = the port Masark's compose publishes).
- Consequences:
  - Masark is online only while **both** the `masark-api` container and Weghtk's containers run (the tunnel is
    Weghtk's). If Weghtk is stopped (`compose.ps1 down` in Weghtk), Masark goes offline too.
  - **Never start a cloudflared for Masark with the Weghtk tunnel's token.** Two connectors on one tunnel make
    Cloudflare split visitors between them at random, breaking both apps.
- `backend/.env` had `CLOUDFLARE_TUNNEL_TOKEN=` set to the **Weghtk** tunnel's token (a copy mix-up). That line is
  now commented out with a note; it is not used by anything.
- There is also an unused tunnel named **`masark`** in Cloudflare (created by the owner, inactive, no routes). If
  Masark should be independent of Weghtk later: put **that** tunnel's token in `backend/.env`, add a `cloudflared`
  service to Masark's `docker-compose.yml` (`cloudflare/cloudflared`, `tunnel --no-autoupdate run`,
  `TUNNEL_TOKEN` env) on the same network as `api`, move the route to that tunnel with the service
  `http://api:8000`, and delete the route from the `weghtk` tunnel. The owner copies the token himself (it is a
  secret; do not read it out of the dashboard).

## Changes in the Masark repo (uncommitted)
| File | Change |
|---|---|
| `backend/app/api/routes/downloads.py` (new) | Public, no login: `GET /get` → 302 to `/get/android`; `GET /get/android` serves `/app/downloads/masark.apk` (`application/vnd.android.package-archive`, `no-cache`), 404 Arabic page if the file is missing. Not in the OpenAPI schema. |
| `backend/app/main.py` | imports `downloads` and `app.include_router(downloads.router)` next to `legal.router` (no prefix). |
| `docker-compose.yml` | volume `./downloads:/app/downloads:ro`; header comment explains the public address and the tunnel. |
| `.gitignore` | `downloads/*.apk` (the APK is not committed; `qr-masark.png` may be). |
| `scripts/make_qr.py` (new) | `python scripts/make_qr.py [domain]` writes `downloads/qr-masark.png` (needs `pip install qrcode pillow`). |
| `backend/README.md` | new section "On the internet and the install QR code". |
| `backend/.env` | the stray Weghtk tunnel token commented out (file is git-ignored). |
| `downloads/` (new folder) | `masark.apk`, `qr-masark.png`. |

The owner's untracked `docs/MARKETING_BRIEF.md` was not touched.

## Publishing a new app version (the QR code never changes)
```
cd E:\masark\mobile
flutter build apk --release --target-platform android-arm,android-arm64 -P directDownload=1 --dart-define=API_BASE_URL=https://masark.weghtk.dpdns.org/api/v1
copy build\app\outputs\flutter-apk\app-release.apk ..\downloads\masark.apk
```
Raise `version:` in `mobile/pubspec.yaml` first so phones see a newer build. `mobile/lib/core/config.dart` still
defaults `API_BASE_URL` to `http://192.168.1.7:8001/api/v1` (Wi-Fi testing): any build for real users must pass the
`--dart-define` above (the published APK was checked: it contains the public address, not the Wi-Fi one).

## Worth doing next (not done)
- `backend/.env`: `PLAY_STORE_URL` is empty. Until the app is on Google Play, `https://masark.weghtk.dpdns.org/get`
  could be the update link, so the app's update prompt (`/app/config`) opens the new APK. Then raise
  `LATEST_APP_VERSION_ANDROID` / `MIN_APP_VERSION_ANDROID` when publishing.
- `ENVIRONMENT=development` and `ALLOWED_HOSTS=*` in `backend/.env`: for real users consider `production` and
  `ALLOWED_HOSTS=masark.weghtk.dpdns.org,localhost` (keep whatever the phone-on-Wi-Fi testing still needs).
- Downloads go through the owner's home upload speed (a 60 MB APK can take 1–2 minutes on a phone).
- The owner's PC drive C: is often nearly full; Android builds then crash ("Gradle build daemon disappeared"). Free
  a few GB on C: before building.

## Checked
From the internet: `/health` 200, `/api/v1/app/config` 200, `/privacy` 200, `/get` 302 → full APK download
(65,677,801 bytes, correct content type). Weghtk at `app.weghtk.dpdns.org` kept working. Not yet installed on a
phone from the QR code.
