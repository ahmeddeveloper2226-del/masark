"""
Auth routes.

Actual sign-in (Google, Apple, or email/password) happens entirely in the
APP via the Firebase SDK — the backend never sees passwords or Apple/Google
credentials. Once the app has a Firebase ID token it calls /auth/session to:
  - verify the token is valid (any provider: the backend only checks the Firebase token),
  - create the user's Firestore profile stub on first sign-in,
  - return whether onboarding is still needed, plus the name/photo the provider gave
    (to pre-fill onboarding). Apple may give no email, or a private-relay address,
    and no name after the first sign-in: both are optional here.

/auth/logout revokes the user's Firebase refresh tokens server-side, which
is the correct way to force sign-out everywhere (the frontend's local
`signOut()` alone would not do that).
"""

from fastapi import APIRouter, Depends, Request
from firebase_admin import auth as fb_auth

from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.services import firestore_service as db
from app.services import school_requests

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/session")
@limiter.limit("20/minute")
def bootstrap_session(request: Request, user: CurrentUser = Depends(get_current_user)):
    profile = db.get_user(user.uid)
    name = (user.claims.get("name") or "").strip() or None
    photo = user.claims.get("picture") or None
    provider = (user.claims.get("firebase") or {}).get("sign_in_provider")  # google.com | apple.com | password
    if profile is None:
        profile = db.create_or_update_user(user.uid, {
            "uid": user.uid,
            "email": user.email,
            "photo_url": photo,
            "onboarding_completed": False,
            "theme": "light",
            "language": "ar",
            "fcm_tokens": [],
        })
    return {
        "uid": user.uid,
        "email": user.email,
        "onboarding_completed": bool(profile.get("onboarding_completed")),
        "role": profile.get("role"),  # None until chosen (the app makes it "student" at onboarding)
        "theme": profile.get("theme", "light"),
        "language": profile.get("language", "ar"),
        "name": profile.get("full_name") or name,
        "photo_url": profile.get("photo_url") or photo,
        "provider": provider,
        "owner": school_requests.is_owner(user),  # of Masark: sees the Schools page on the dashboard
    }


@router.post("/logout")
@limiter.limit("20/minute")
def logout(request: Request, user: CurrentUser = Depends(get_current_user)):
    fb_auth.revoke_refresh_tokens(user.login)
    return {"detail": "signed out everywhere"}