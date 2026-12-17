"""
Push notifications via Firebase Cloud Messaging for the Android and iOS apps, and the inbox that keeps them.

Dead/expired device tokens reported by FCM are removed from the user's profile so
the token list never grows with old phones.

`tell` is the one way to tell somebody something. It is always kept in their inbox; whether the phone rings follows
how important it is:
  urgent   a deadline or an exam that starts: rings at once
  normal   rings between 8:00 and 22:00 in the user's own time; what comes at night waits and comes as ONE push in the morning
  low      never rings, only in the inbox (somebody found your post helpful)
and the groups the user switched off (GROUPS, different for students and teachers) never ring.

  users/{uid}/inbox/{id}    kind, group, level, title, body, route, seen, at
  held_pushes/{uid}         what waits for the morning: {n, title, body, route}
"""
from __future__ import annotations

from datetime import datetime, timedelta

import structlog
from firebase_admin import messaging

from app.services import firestore_service as db
from app.services.docstore import new_id, now_utc, store
from app.services.reminders import _tz

log = structlog.get_logger()

# kind -> the group the user can switch off
KINDS = {"class_work": "work", "schedule": "work", "ai_task": "sessions", "marked": "results", "paper": "results", "report": "results",
         "message": "messages", "answer": "community", "community": "community", "moderation": "community", "badge": "community", "partner": "results",
         "family": "family", "school": "messages", "training": "sessions"}
GROUPS = {"student": ("work", "sessions", "results", "messages", "community"), "teacher": ("sessions", "results", "messages", "community")}
DAY_FROM, DAY_UNTIL = 8, 22
KEPT = 60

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


def tell(uid: str, ar: tuple[str, str], en: tuple[str, str], kind: str, route: str = "/classes", level: str = "normal",
         key: str | None = None) -> int:
    """Tell a user something, in their language. `key`: told once only. Never raises: the thing it tells about already
    happened. Returns the phones that rang now."""
    try:
        profile = db.get_user(uid) or {}
        title, body = en if profile.get("language") == "en" else ar
        body = body[:200]
        group = KINDS.get(kind, kind)
        if group != "family":  # parents have their own list (services/family.py)
            doc = {"kind": kind, "group": group, "level": level, "title": title, "body": body, "route": route, "seen": False, "at": now_utc()}
            if not store.create(f"users/{uid}/inbox/{key or new_id()}", doc):
                return 0
        tokens = profile.get("fcm_tokens") or []
        if level == "low" or not tokens or not profile.get("notifications_enabled", True) or not wants(profile, group):
            return 0
        if level == "normal" and not _awake(profile):
            store.increment(f"held_pushes/{uid}", {"n": 1}, extra={"title": title, "body": body, "route": route})
            return 0
        return send_to_user(uid, tokens, title, body, {"type": kind, "route": route})
    except Exception:  # noqa: BLE001
        log.warning("notify.failed", kind=kind, exc_info=True)
        return 0


def _awake(profile: dict, now: datetime | None = None) -> bool:
    return DAY_FROM <= (now or now_utc()).astimezone(_tz(profile.get("timezone"))).hour < DAY_UNTIL


def release(now: datetime | None = None) -> int:
    """In the morning: what came at night, as one push."""
    sent = 0
    for h in store.list("held_pushes"):
        profile = db.get_user(h["id"]) or {}
        if profile and not _awake(profile, now):
            continue
        store.delete(f"held_pushes/{h['id']}")
        tokens, n = profile.get("fcm_tokens") or [], int(h.get("n") or 0)
        if not tokens or not profile.get("notifications_enabled", True) or n < 1:
            continue
        title, body, route = h["title"], h["body"], h["route"]
        if n > 1:
            en = profile.get("language") == "en"
            title, body, route = (f"{n} new notifications" if en else f"عندك {n} تنبيهات جديدة"), f"{title}: {body}"[:200], "/inbox"
        sent += send_to_user(h["id"], tokens, title, body, {"type": "held", "route": route})
    return sent


# ----------------------------------------------------------------------------- the inbox + what may ring
def inbox(uid: str) -> dict:
    rows = store.list(f"users/{uid}/inbox", order_by="at", descending=True, limit=KEPT)
    return {"items": [{k: r.get(k) for k in ("id", "kind", "group", "level", "title", "body", "route", "seen", "at")} for r in rows],
            "unseen": sum(not r.get("seen") for r in rows)}


def seen(uid: str) -> None:
    old = now_utc() - timedelta(days=60)
    for r in store.list(f"users/{uid}/inbox", order_by="at", descending=True, limit=200):
        if r["at"] < old:
            store.delete(f"users/{uid}/inbox/{r['id']}")
        elif not r.get("seen"):
            store.set(f"users/{uid}/inbox/{r['id']}", {"seen": True}, merge=True)


def wants(profile: dict, group: str) -> bool:
    return bool((profile.get("notify") or {}).get(group, True))


def settings(profile: dict) -> dict[str, bool]:
    return {g: wants(profile, g) for g in GROUPS.get(profile.get("role") or "student", ())}


def save_settings(uid: str, changes: dict[str, bool]) -> dict[str, bool]:
    profile = db.get_user(uid) or {}
    new = {**settings(profile), **{k: bool(v) for k, v in changes.items() if k in settings(profile)}}
    db.create_or_update_user(uid, {"notify": new})
    return new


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
