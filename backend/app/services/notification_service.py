"""
Push notifications via Firebase Cloud Messaging for the Android and iOS apps.

Dead/expired device tokens reported by FCM are removed from the user's profile so
the token list never grows with old phones.
"""
from __future__ import annotations

import structlog
from firebase_admin import messaging

from app.services import firestore_service as db

log = structlog.get_logger()

_DEAD_CODES = {"UNREGISTERED", "INVALID_ARGUMENT", "SENDER_ID_MISMATCH"}


def send_to_user(uid: str, tokens: list[str], title: str, body: str, data: dict | None = None) -> int:
    """Send one notification to every device of a user. Returns the number delivered."""
    if not tokens:
        return 0
    message = messaging.MulticastMessage(
        notification=messaging.Notification(title=title, body=body),
        data={k: str(v) for k, v in (data or {}).items()},
        tokens=tokens,
        android=messaging.AndroidConfig(
            priority="high",
            notification=messaging.AndroidNotification(channel_id="masark_reminders"),
        ),
        apns=messaging.APNSConfig(payload=messaging.APNSPayload(aps=messaging.Aps(sound="default"))),
    )
    try:
        response = messaging.send_each_for_multicast(message)
    except Exception:  # noqa: BLE001
        log.error("fcm.send_failed", exc_info=True)
        return 0

    dead = []
    for token, r in zip(tokens, response.responses):
        if not r.success:
            code = getattr(r.exception, "code", "") or ""
            if str(code).upper() in _DEAD_CODES:
                dead.append(token)
    if dead:
        log.info("fcm.pruning_dead_tokens", uid=uid, count=len(dead))
        try:
            db.remove_fcm_tokens(uid, dead)
        except Exception:  # noqa: BLE001
            log.warning("fcm.prune_failed", exc_info=True)
    return response.success_count


def tell(uid: str, ar: tuple[str, str], en: tuple[str, str], kind: str, route: str = "/classes") -> int:
    """One push in the user's language, if they want pushes. Never raises: the thing it tells about already happened."""
    try:
        profile = db.get_user(uid) or {}
        tokens = profile.get("fcm_tokens") or []
        if not tokens or not profile.get("notifications_enabled", True):
            return 0
        title, body = en if profile.get("language") == "en" else ar
        return send_to_user(uid, tokens, title, body[:200], {"type": kind, "route": route})
    except Exception:  # noqa: BLE001
        log.warning("notify.failed", kind=kind, exc_info=True)
        return 0


def daily_summary_text(language: str, watch: int, homework: int, overdue: int, slots: int) -> tuple[str, str] | None:
    """Title/body of the daily "what's left" reminder; None when there is nothing to remind."""
    if watch + homework + slots == 0:
        return None
    if language == "en":
        parts = []
        if watch:
            parts.append(f"{watch} lecture{'s' if watch != 1 else ''} to watch")
        if homework:
            parts.append(f"{homework} homework")
        if slots:
            parts.append(f"{slots} lecture{'s' if slots != 1 else ''} to add")
        body = "Left: " + ", ".join(parts) + "."
        if overdue:
            body += f" {overdue} overdue."
        return "Masark reminder", body
    parts = []
    if watch:
        parts.append(f"{watch} محاضرة للمشاهدة")
    if homework:
        parts.append(f"{homework} واجب")
    if slots:
        parts.append(f"{slots} محاضرة لسه متضافتش")
    body = "فاضل عليك: " + "، ".join(parts)
    if overdue:
        body += f" ({overdue} متأخر)"
    return "تذكير مسارك", body + " 💪"


# --------------------------------------------------------------------- #
# Plan-aware texts. Each returns (title, body, route) or None when there is nothing worth a push.
# `route` tells the app which screen to open when the notification is tapped.
# --------------------------------------------------------------------- #

_KIND_AR = {"watch": "مشاهدة", "homework": "واجب", "training": "تدريب", "recheck": "اختبار قصير"}
_KIND_EN = {"watch": "watch", "homework": "homework", "training": "training", "recheck": "re-check"}
_MAX_ITEMS = 3


def format_minutes(minutes: int, language: str) -> str:
    h, m = divmod(max(int(minutes), 0), 60)
    if language == "en":
        return f"{h}h {m:02d}m" if h and m else (f"{h}h" if h else f"{m}m")
    if not h:
        return f"{m} دقيقة"
    hours = "ساعة" if h == 1 else "ساعتين" if h == 2 else f"{h} ساعات" if h <= 10 else f"{h} ساعة"
    return f"{hours} و{m} دقيقة" if m else hours


def _items_text(tasks: list[dict], language: str) -> str:
    kinds = _KIND_EN if language == "en" else _KIND_AR
    parts = [f"{t.get('subject_name', '')} {kinds.get(t.get('kind') or '', '')}".strip() for t in tasks[:_MAX_ITEMS]]
    extra = len(tasks) - _MAX_ITEMS
    sep = ", " if language == "en" else "، "
    text = sep.join(parts)
    return f"{text} +{extra}" if extra > 0 else text


def _extras(language: str, overdue: int, missed: int, slots: int) -> str:
    out = []
    if language == "en":
        if overdue: out.append(f"{overdue} overdue")
        if missed: out.append(f"{missed} left from earlier days")
        if slots: out.append(f"{slots} lecture{'s' if slots != 1 else ''} to add")
        return (" • " + " • ".join(out)) if out else ""
    if overdue: out.append(f"{overdue} واجب متأخر")
    if missed: out.append(f"{missed} من الأيام اللي فاتت")
    if slots: out.append(f"{slots} محاضرة لسه متضافتش")
    return (" • " + " • ".join(out)) if out else ""


def compose_daily(language: str, *, watch: int, homework: int, overdue: int, slots: int,
                  plan_today: dict | None) -> tuple[str, str, str] | None:
    """The daily "what's left" push. With an AI plan it leads with what remains of TODAY'S plan;
    after the plan is finished only actionable leftovers (overdue homework, lectures to add) are
    mentioned: nagging about work the plan deliberately moved to later would be counter-productive."""
    en = language == "en"
    if plan_today and plan_today["left_count"] > 0:
        n, mins = plan_today["left_count"], format_minutes(plan_today["left_minutes"], language)
        items = _items_text(plan_today["left"], language)
        extras = _extras(language, overdue, plan_today["missed_count"], slots)
        if en:
            return "Today's plan", f"{n} task{'s' if n != 1 else ''} left (about {mins}): {items}{extras}", "/plan"
        return "خطة النهاردة", f"فاضل {n} مهمة (حوالي {mins}): {items}{extras} 💪", "/plan"
    if plan_today:  # today's plan is finished
        extras = _extras(language, overdue, 0, slots)
        if not extras:
            return None
        return (("Plan done 👏", "You finished today's plan." + extras, "/home") if en
                else ("خلصت خطة النهاردة 👏", "برافو عليك." + extras, "/home"))
    text = daily_summary_text(language, watch, homework, overdue, slots)
    return (text[0], text[1], "/home") if text else None


def compose_plan_morning(language: str, plan_today: dict | None) -> tuple[str, str, str] | None:
    """Optional morning heads-up: what today's AI plan holds."""
    if not plan_today or plan_today["left_count"] == 0:
        return None
    n, mins = plan_today["left_count"], format_minutes(plan_today["left_minutes"], language)
    items = _items_text(plan_today["left"], language)
    extras = _extras(language, 0, plan_today["missed_count"], 0)
    if language == "en":
        return "Good morning", f"Today: {n} task{'s' if n != 1 else ''} (about {mins}): {items}{extras}", "/plan"
    return "صباح الخير", f"النهاردة {n} مهمة (حوالي {mins}): {items}{extras}", "/plan"
