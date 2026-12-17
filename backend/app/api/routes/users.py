from fastapi import APIRouter, Depends, Request

from app.core.exceptions import MasarkError
from app.core.rate_limit import limiter
from app.core.security import STAFF, CurrentUser, get_current_user
from app.models.user import OnboardingRequest, UserProfile, UserProfileUpdate
from app.services import firestore_service as db
from app.services import (
    access, ai_tasks, class_messages, class_reports, class_work, classroom, community, explain_style, moderation,
    notification_service, papers, partner_orders, partners, points, reminders, schools,
)

router = APIRouter(prefix="/users", tags=["users"])


def _ensure_schedule(uid: str, profile: dict) -> None:
    """Profiles created before reminders existed (or migrated) get their first reminder time."""
    if access.role_of(profile) != "student":
        return  # the daily study reminder is for students
    if profile.get("notifications_enabled", True) and not profile.get("next_daily_at"):
        db.set_user_fields(uid, reminders.schedule_fields(profile))


@router.get("/me", response_model=UserProfile)
@limiter.limit("60/minute")
def get_me(request: Request, user: CurrentUser = Depends(get_current_user)):
    profile = db.get_user(user.uid) or {}
    _ensure_schedule(user.uid, profile)
    return UserProfile(
        uid=user.uid,
        email=user.email,
        full_name=profile.get("full_name", ""),
        photo_url=profile.get("photo_url"),
        age=profile.get("age", 0),
        phone_number=profile.get("phone_number", ""),
        academic_level=profile.get("academic_level", "secondary"),
        academic_year=profile.get("academic_year", "year_1"),
        availability=profile.get("availability", {}),
        theme=profile.get("theme", "light"),
        language=profile.get("language", "ar"),
        explain_lang=explain_style.choice(profile),
        fcm_tokens=profile.get("fcm_tokens", []),
        reminder_time=profile.get("reminder_time", "18:00"),
        timezone=profile.get("timezone", "Africa/Cairo"),
        notifications_enabled=profile.get("notifications_enabled", True),
        plan_morning_time=profile.get("plan_morning_time"),
        onboarding_completed=profile.get("onboarding_completed", False),
        created_at=profile.get("created_at"),
        updated_at=profile.get("updated_at"),
    )


@router.post("/me/onboarding")
@limiter.limit("10/minute")
def complete_onboarding(
    payload: OnboardingRequest,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    data = payload.model_dump()
    data["onboarding_completed"] = True
    data["schema_version"] = 2
    data["email"] = user.email
    existing = db.get_user(user.uid) or {}
    if access.role_of(existing) != "student":
        raise MasarkError("This is a parent / teacher account. Use the Masark dashboard, or another e-mail for a student.",
                          status_code=409)
    data["role"] = "student"
    data.update(reminders.schedule_fields({**existing, **data}))  # default 6 PM reminder from day one
    db.create_or_update_user(user.uid, data)
    return {"detail": "onboarding saved"}


@router.patch("/me")
@limiter.limit("30/minute")
def update_profile(
    payload: UserProfileUpdate,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    sent = payload.model_dump(exclude_unset=True)
    # an explicit null is meaningful only for plan_morning_time (it switches the morning push off)
    updates = {k: v for k, v in sent.items() if v is not None or k == "plan_morning_time"}
    if any(k in updates for k in ("reminder_time", "timezone", "notifications_enabled", "plan_morning_time")):
        merged = {**(db.get_user(user.uid) or {}), **updates}
        updates.update(reminders.schedule_fields(merged))  # recompute when the next reminder is due
    if updates:
        db.create_or_update_user(user.uid, updates)
        if any(k in updates for k in ("full_name", "academic_level", "academic_year", "photo_url")):
            if "full_name" in updates:
                classroom.rename(user.uid, updates["full_name"])
            points.refresh_card(user.uid)  # the public leaderboard card shows name + grade
    return {"detail": "profile updated"}


@router.post("/me/fcm-token")
@limiter.limit("10/minute")
def register_fcm_token(
    request: Request,
    token: str,
    user: CurrentUser = Depends(get_current_user),
):
    db.add_fcm_token(user.uid, token)
    _ensure_schedule(user.uid, db.get_user(user.uid) or {})
    return {"detail": "token registered"}


@router.post("/me/test-notification")
@limiter.limit("3/minute")
def send_test_notification(request: Request, user: CurrentUser = Depends(get_current_user)):
    """Settings screen button: "send me a test notification" so the student can check push works."""
    profile = db.get_user(user.uid) or {}
    tokens = profile.get("fcm_tokens") or []
    en = profile.get("language") == "en"
    delivered = notification_service.send_to_user(
        user.uid, tokens,
        "Masark" if en else "مسارك",
        "Notifications are working 🎉" if en else "التنبيهات شغالة تمام 🎉",
        {"type": "test", "route": "/home"},
    )
    return {"delivered": delivered, "devices": len(tokens)}


@router.get("/me/inbox")
@limiter.limit("60/minute")
def inbox(request: Request, user: CurrentUser = Depends(get_current_user)):
    """Everything Masark told this user lately, also what never rang."""
    return notification_service.inbox(user.uid)


@router.post("/me/inbox/seen")
@limiter.limit("30/minute")
def inbox_seen(request: Request, user: CurrentUser = Depends(get_current_user)):
    notification_service.seen(user.uid)
    return {"detail": "ok"}


@router.get("/me/notify")
@limiter.limit("60/minute")
def notify_settings(request: Request, user: CurrentUser = Depends(get_current_user)):
    """Which groups may ring the phone. The groups depend on the role (parents: PUT /family/settings)."""
    return notification_service.settings(db.get_user(user.uid) or {})


@router.put("/me/notify")
@limiter.limit("30/minute")
def set_notify(body: dict[str, bool], request: Request, user: CurrentUser = Depends(get_current_user)):
    return notification_service.save_settings(user.uid, body)


@router.delete("/me/fcm-token")
@limiter.limit("10/minute")
def unregister_fcm_token(request: Request, token: str, user: CurrentUser = Depends(get_current_user)):
    """Call on sign-out so this phone stops receiving the previous account's reminders."""
    db.remove_fcm_tokens(user.uid, [token])
    return {"detail": "token removed"}


@router.delete("/me")
@limiter.limit("3/hour")
def delete_account(request: Request, user: CurrentUser = Depends(get_current_user)):
    """Permanently delete the account and all its data (required by the App Store and
    Google Play: in-app account deletion). When the same e-mail also has an account on the other side
    (student / dashboard), that one stays, and so does the login."""
    from firebase_admin import auth as fb_auth

    # community posts / files / comments / votes, leaderboard cards and blocks live outside users/{uid}
    profile = db.get_user(user.uid) or {}
    community.erase_user(user.uid, points.grade_key(profile))
    points.erase(user.uid)
    moderation.erase(user.uid)
    class_work.erase(user.uid)
    class_messages.erase(user.uid)
    ai_tasks.erase(user.uid)
    class_reports.erase(user.uid)
    partners.erase(user.uid)
    partner_orders.erase(user.uid)
    schools.erase(user.uid)
    classroom.erase(user.uid)  # last of the class data: the others need the memberships
    access.erase(user.uid)
    papers.erase(user.uid)  # the photos; the rest is under users/{uid}
    db.delete_user_data(user.uid)
    other = user.login if user.uid != user.login else user.login + STAFF
    kept = db.get_user(other) or {}
    if kept.get("onboarding_completed") or kept.get("role"):
        return {"detail": "account deleted"}
    if kept:
        db.delete_user_data(other)  # only opened once, never set up
    try:
        fb_auth.delete_user(user.login)
    except fb_auth.UserNotFoundError:
        pass
    return {"detail": "account deleted"}