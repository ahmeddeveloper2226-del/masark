"""
Install links for the QR code (no login):

  GET /get            -> /get/android
  GET /get/android    the Android app (downloads/masark.apk, mounted read-only by docker-compose.yml)

The QR code points at https://<API host>/get and never changes: publishing a new APK only replaces the file.
"""
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

router = APIRouter(tags=["downloads"], include_in_schema=False)

APK = Path("/app/downloads/masark.apk")


@router.get("/get")
def get_app() -> RedirectResponse:
    return RedirectResponse("/get/android", status_code=302)


@router.get("/get/android", response_model=None)
def get_android() -> FileResponse | HTMLResponse:
    if not APK.is_file():
        return HTMLResponse('<!doctype html><meta charset="utf-8"><p dir="rtl">التطبيق غير متاح للتحميل الآن، '
                            "جرّب بعد قليل.</p>", status_code=404)
    return FileResponse(APK, media_type="application/vnd.android.package-archive", filename="masark.apk",
                        headers={"Cache-Control": "no-cache"})
