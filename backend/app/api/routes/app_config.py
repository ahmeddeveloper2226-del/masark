"""Public (no login) info the mobile app reads at launch: force-update and maintenance switches."""
from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.core.rate_limit import limiter

router = APIRouter(prefix="/app", tags=["app"])


@router.get("/config")
@limiter.limit("60/minute")
def get_app_config(request: Request):
    """The app compares its own version with `min_app_version[platform]`: lower -> block with an
    "update required" screen that opens `store_url[platform]`; lower than `latest_app_version` ->
    optional "update available". `maintenance: true` -> show `maintenance_message` instead of the app."""
    s = get_settings()
    return {
        "app_name": s.APP_NAME,
        "app_name_ar": s.APP_NAME_AR,
        "bundle_id": s.APP_BUNDLE_ID,
        "api_version": request.app.version,
        "min_app_version": {"android": s.MIN_APP_VERSION_ANDROID, "ios": s.MIN_APP_VERSION_IOS},
        "latest_app_version": {"android": s.LATEST_APP_VERSION_ANDROID, "ios": s.LATEST_APP_VERSION_IOS},
        "store_url": {"android": s.PLAY_STORE_URL, "ios": s.APP_STORE_URL},
        "maintenance": s.MAINTENANCE_MODE,
        "maintenance_message": s.MAINTENANCE_MESSAGE,
    }
