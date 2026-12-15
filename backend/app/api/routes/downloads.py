"""
Install links for the QR code (no login):

  GET /get                      -> the file of the version published now
  GET /get/android              the same (older links)
  GET /get/masark-<mark>.apk    the Android app (downloads/masark.apk, mounted read-only by docker-compose.yml)

The QR code points at https://<API host>/get and never changes: publishing a new APK only replaces the file.

<mark> changes with the file, so Cloudflare may keep its own copy of each version: after the first download
from a place, the next ones don't go through this server's slow upload, and nobody gets an old version.
"""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

router = APIRouter(tags=["downloads"], include_in_schema=False)

APK = Path("/app/downloads/masark.apk")


def _mark() -> str:
    st = APK.stat()
    return f"{int(st.st_mtime):x}{st.st_size:x}"


@router.get("/get", response_model=None)
@router.get("/get/android", response_model=None)
def get_app() -> RedirectResponse | HTMLResponse:
    if not APK.is_file():
        return HTMLResponse('<!doctype html><meta charset="utf-8"><p dir="rtl">التطبيق غير متاح للتحميل الآن، '
                            "جرّب بعد قليل.</p>", status_code=404)
    return RedirectResponse(f"/get/masark-{_mark()}.apk", status_code=302, headers={"Cache-Control": "no-store"})


@router.get("/get/masark-{mark}.apk", response_model=None)
def get_apk(mark: str) -> FileResponse | RedirectResponse | HTMLResponse:
    if not APK.is_file() or mark != _mark():  # an old link: go to the version published now
        return get_app()
    return FileResponse(APK, media_type="application/vnd.android.package-archive", filename="masark.apk",
                        headers={"Cache-Control": "public, max-age=2592000, immutable"})
