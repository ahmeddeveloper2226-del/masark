"""
What a teacher orders from a partner (Sahahly) on the dashboard:

  materials    a homework, a mock exam, or classified past-paper questions on some topics. What is delivered becomes an
               ordinary DRAFT of the class (services/class_work.py): the teacher checks it, changes it and sends it. Nothing
               a partner made ever reaches a student by itself
  assistants   a team that follows students up, answers their questions in office hours and helps to run the class. While it
               works, the teacher sees the team, and the students of the class see when and where they can ask

Each of the two is offered only when it is named in PARTNER_<NAME>_SERVICES, so they can start on different days.

What leaves Masark is exactly what the teacher typed in the order, with the subject, the school year, the topics and the
number of students; for assistants also the teacher's name and the phone number typed for this. Never a student.

  partner_orders/{id}    partner, teacher, class_id, service, kind, spec, state, message, files, works, team, created_at
  state: sent -> accepted -> working -> delivered | active -> ended;  or declined (by them), cancelled (by the teacher)
"""
from __future__ import annotations

import re

from app.core.config import get_settings
from app.core.exceptions import MasarkError, NotFoundError
from app.services import class_work, classroom, file_store, mathtext, moderation, notification_service, partners
from app.services.docstore import new_id, now_utc, store

SERVICES = ("materials", "assistants")
KINDS = {"materials": ("homework", "exam", "classified"), "assistants": ("assistants",)}
TASKS = ("follow_up", "questions", "marking", "parents", "operations")
OPEN = ("sent", "accepted", "working", "active")
MOVES = {  # what the partner may say next
    "sent": ("accepted", "working", "declined"), "accepted": ("working", "declined"), "working": ("declined",),
    "delivered": (), "active": ("ended",), "ended": (), "declined": (), "cancelled": (),
}
MAX_OPEN = 20


def offered(partner: str, service: str) -> bool:
    on = getattr(get_settings(), f"PARTNER_{partner.upper()}_SERVICES", "")
    return partners.enabled(partner) and service in {x.strip() for x in on.split(",")}


def _o(oid: str) -> str:
    return f"partner_orders/{oid}"


# ----------------------------------------------------------------------------- the teacher
def create(teacher: str, partner: str, cls: dict, service: str, spec: dict) -> dict:
    if not offered(partner, service):
        raise NotFoundError("Not available")
    mine = store.list("partner_orders", where=("teacher", teacher))
    if sum(o["state"] in OPEN for o in mine) >= MAX_OPEN:
        raise MasarkError("You have many open orders. Wait for some of them first.", status_code=422)
    if service == "assistants" and any(o["service"] == service and o["class_id"] == cls["id"] and o["state"] in OPEN for o in mine):
        raise MasarkError("You already asked for assistants for this class.", status_code=409)
    out = {"notes": mathtext.clean(spec.get("notes"), 1500)}
    if service == "materials":
        known = class_work._known(teacher, cls["subject_slug"])
        topics = [t for t in dict.fromkeys(spec.get("topics") or []) if t in known][:10]
        if not topics and not out["notes"]:
            raise MasarkError("Choose a topic, or write what you need.", status_code=422)
        kind = spec["kind"] if spec.get("kind") in KINDS[service] else "homework"
        out |= {"topics": topics, "topic_names": [known[t] for t in topics], "questions": spec.get("questions"), "difficulty": spec.get("difficulty") or "mixed",
                "needed_by": spec["needed_by"].isoformat() if spec.get("needed_by") else None}
    else:
        tasks, phone = [t for t in TASKS if t in (spec.get("tasks") or [])], re.sub(r"[^\d+]", "", spec.get("phone") or "")
        if not tasks:
            raise MasarkError("Choose what the assistants should do.", status_code=422)
        if not re.fullmatch(r"\+?\d{8,15}", phone):
            raise MasarkError("Write a phone number they can reach you on.", status_code=422)
        kind = "assistants"
        out |= {"tasks": tasks, "phone": phone, "hours": mathtext.clean(spec.get("hours"), 300), "from": spec["start"].isoformat() if spec.get("start") else None,
                "teacher_name": classroom.teacher_name(teacher)}
    oid = "ord_" + new_id()
    store.set(_o(oid), {
        "partner": partner, "teacher": teacher, "class_id": cls["id"], "service": service, "kind": kind, "spec": out, "state": "sent", "message": "",
        "subject": cls["subject_slug"], "grade": cls.get("grade") or "", "language": class_work.question_language(cls), "students": len(classroom.members(cls["id"])),
        "files": [], "works": [], "team": None, "created_at": now_utc(), "updated_at": now_utc()})
    return store.get(_o(oid))


def overview(teacher: str, cid: str, partner: str) -> dict:
    """For the class page: what can be ordered now, and my orders for this class."""
    classroom.get_class(teacher, cid)
    on = {s: offered(partner, s) for s in SERVICES}
    rows = [o for o in store.list("partner_orders", where=("teacher", teacher)) if o["class_id"] == cid and o["partner"] == partner]
    rows.sort(key=lambda o: o["created_at"], reverse=True)
    return {"name": partners.PARTNERS[partner], **on, "orders": [{
        **{k: o[k] for k in ("id", "service", "kind", "state", "message", "team", "works", "created_at", "updated_at")},
        "spec": {k: v for k, v in o["spec"].items() if k != "teacher_name"}} for o in rows[:60]]}


def _mine(teacher: str, oid: str) -> dict:
    o = store.get(_o(oid)) if "/" not in oid else None
    if not o or o["teacher"] != teacher:
        raise NotFoundError("Not found")
    return o


def cancel(teacher: str, oid: str) -> None:
    o = _mine(teacher, oid)
    if o["state"] not in OPEN:
        raise MasarkError("This order is closed already.", status_code=409)
    _close(o, "ended" if o["state"] == "active" else "cancelled")


def _close(o: dict, state: str) -> None:
    for f in o.get("files") or []:  # what was sent but never became a draft
        file_store.remove(f["id"])
    spec = {k: v for k, v in o["spec"].items() if k not in ("phone", "teacher_name")}  # needed no longer
    store.set(_o(o["id"]), {**{k: v for k, v in o.items() if k != "id"}, "spec": spec, "state": state, "files": [], "team": None, "updated_at": now_utc()})


# ----------------------------------------------------------------------------- the partner
def _out(o: dict) -> dict:
    return {"order": o["id"], "service": o["service"], "kind": o["kind"], "state": o["state"], "subject": o["subject"], "school_year": o["grade"],
            "language": o["language"], "students": o["students"], "created_at": o["created_at"], "updated_at": o["updated_at"], **o["spec"]}


def listing(partner: str, state: str | None) -> list[dict]:
    rows = store.list("partner_orders", where=("partner", partner))
    rows = [o for o in rows if (o["state"] == state if state else o["state"] in OPEN)]
    return [_out(o) for o in sorted(rows, key=lambda o: o["created_at"])[:200]]


def theirs(partner: str, oid: str) -> dict:
    o = store.get(_o(oid)) if "/" not in oid else None
    if not o or o["partner"] != partner:
        raise NotFoundError("Order not found")
    return o


def move(partner: str, oid: str, state: str | None, message: str | None) -> dict:
    o = theirs(partner, oid)
    if state and state != o["state"]:
        if state not in MOVES[o["state"]]:
            raise MasarkError(f"An order that is {o['state']} cannot become {state}.", status_code=409)
        if state in ("declined", "ended"):
            _close(o, state)
        else:
            store.set(_o(oid), {"state": state, "updated_at": now_utc()}, merge=True)
    if message is not None:
        text = mathtext.clean(message, 600)
        moderation.check_text(text)
        store.set(_o(oid), {"message": text, "updated_at": now_utc()}, merge=True)
    now = theirs(partner, oid)
    if state and state != o["state"]:
        ar = {"accepted": "قبلوا طلبك", "working": "بدأوا في طلبك", "declined": "اعتذروا عن طلبك", "ended": "خدمة المساعدين انتهت"}[state]
        en = {"accepted": "accepted your order", "working": "started on your order", "declined": "declined your order", "ended": "ended the assistants service"}[state]
        _tell(now, ar, en, now["message"])
    return _out(now)


def _tell(o: dict, ar: str, en: str, body: str = "") -> None:
    name, cls = partners.PARTNERS[o["partner"]], (store.get(f"classes/{o['class_id']}") or {}).get("name") or ""
    notification_service.tell(o["teacher"], (f"{name['ar']}: {ar}", body or cls), (f"{name['en']} {en}", body or cls), "partner", route="/")


def _live(partner: str, oid: str, service: str) -> dict:
    o = theirs(partner, oid)
    if o["service"] != service:
        raise MasarkError(f"This is not an order of {service}.", status_code=422)
    if o["state"] in ("declined", "cancelled", "ended"):
        raise partners.Gone()
    return o


def add_file(partner: str, oid: str, data: bytes, name: str) -> dict:
    """A PDF or a picture, before the delivery that uses it."""
    o = _live(partner, oid, "materials")
    if len(o["files"]) >= class_work.MAX_FILES:
        raise MasarkError(f"At most {class_work.MAX_FILES} files.", status_code=422)
    f = file_store.save(o["teacher"], data, name, f"{now_utc():%Y-%m-%d}")
    file_store.attach(f["id"], f"order:{oid}")
    files = [*o["files"], {k: f[k] for k in ("id", "type", "name", "size")}]
    store.set(_o(oid), {"files": files, "updated_at": now_utc()}, merge=True)
    return {"order": oid, "files": [x["name"] for x in files]}


def deliver(partner: str, oid: str, body: dict) -> dict:
    """The files that were sent and these questions become a new draft of the class. Delivered again: another draft, the
    first one may already be in the teacher's hands."""
    o = _live(partner, oid, "materials")
    if not body.get("questions") and not o["files"]:
        raise MasarkError("Send at least one question, or a file first.", status_code=422)
    cls = classroom.get_class(o["teacher"], o["class_id"])
    subject, unknown, questions = cls["subject_slug"], [], []
    known = set(class_work._known(o["teacher"], subject))
    for q in body.get("questions") or []:
        ids = partners.topics_for(partner, subject, q["topic"], q["question"]) if q.get("topic") else []
        if q.get("topic") and not ids:
            unknown.append(q["topic"])
        questions.append(class_work.clean_question({
            "type": q["type"], "q": q["question"], "choices": q.get("choices") or [], "answer": q.get("answer"), "scheme": q.get("points"), "marks": q.get("marks"),
            "difficulty": q.get("difficulty"), "topic_id": next((t for t in ids if t in known), o["spec"]["topics"][0] if len(o["spec"]["topics"]) == 1 else None)}, known))
    note = mathtext.clean(body.get("note"), 1000)
    moderation.check_text(body["title"], note)
    w = class_work.create(o["teacher"], cls, {"kind": "exam" if o["kind"] == "exam" else "homework", "title": mathtext.clean(body["title"], 120)})
    store.set(f"class_work/{w['id']}", {"questions": questions, "note": note, "files": o["files"], "from_partner": partner,
                                        **({"file_marks": float(body["total"])} if body.get("total") else {}),
                                        **({"file_topic": o["spec"]["topics"][0]} if len(o["spec"]["topics"]) == 1 else {}),
                                        **({"minutes": body["minutes"]} if body.get("minutes") and o["kind"] == "exam" else {})}, merge=True)
    for f in o["files"]:
        file_store.attach(f["id"], f"work:{w['id']}")
    store.set(_o(oid), {"state": "delivered", "files": [], "works": [*o["works"], w["id"]], "updated_at": now_utc()}, merge=True)
    _tell(o, "بعتوا اللي طلبته، راجعه وابعته لطلابك", "delivered your order: check it, then send it", body["title"])
    incomplete = sum(not q["answer"] for q in questions)
    return {"order": oid, "state": "delivered", "questions": len(questions), "files": len(o["files"]), "unknown_topics": list(dict.fromkeys(unknown)),
            "warnings": [f"{incomplete} questions came without a usable answer; the teacher has to add it before sending"] if incomplete else []}


def set_team(partner: str, oid: str, body: dict) -> dict:
    """Who works with the teacher, when students can ask, and where. The service runs from now on."""
    o = _live(partner, oid, "assistants")
    contact = body["contact"].strip()
    if not re.fullmatch(r"\+?\d{8,15}|https://[^\s]{4,200}", contact):
        raise MasarkError("contact must be a phone number in digits or an https:// address.", status_code=422)
    team = {"assistants": [{"name": mathtext.clean(a["name"], 60), "role": mathtext.clean(a.get("role"), 80)} for a in body["assistants"]],
            "office_hours": [{"day": h["day"], "from": h["from_"], "to": h["to"]} for h in body["office_hours"]], "contact": contact}
    moderation.check_text(*(a["name"] + " " + a["role"] for a in team["assistants"]))
    first = o["state"] != "active"
    store.set(_o(oid), {**{k: v for k, v in o.items() if k != "id"}, "team": team, "state": "active", "updated_at": now_utc()})
    if first:
        _tell(o, "فريق المساعدين جاهز", "assistants team is ready")
    return {"order": oid, "state": "active"}


# ----------------------------------------------------------------------------- the students of the class + the end
def support_of(cid: str) -> list[dict]:
    """When and where the students of a class can ask its assistants."""
    return [{"partner": partners.PARTNERS[o["partner"]], "assistants": [a["name"] for a in o["team"]["assistants"]], "office_hours": o["team"]["office_hours"],
             "contact": o["team"]["contact"]}
            for o in store.list("partner_orders", where=("class_id", cid)) if o["state"] == "active" and o.get("team") and offered(o["partner"], "assistants")]


def class_gone(cid: str) -> None:
    for o in store.list("partner_orders", where=("class_id", cid)):
        if o["state"] in OPEN:
            _close(o, "ended" if o["state"] == "active" else "cancelled")


def erase(teacher: str) -> None:
    for o in store.list("partner_orders", where=("teacher", teacher)):
        if o["state"] in OPEN:
            _close(o, "cancelled")  # the partner sees that it is over, and nothing of who it was
        store.set(_o(o["id"]), {"teacher": None, "class_id": None, "message": "", "works": [], "spec": {"notes": "", "topics": [], "topic_names": []}}, merge=True)

