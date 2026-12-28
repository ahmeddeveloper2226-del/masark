"""A school asks to use Masark, and only the owner of Masark answers."""
from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.core.security import CurrentUser, get_current_user
from app.services import school_requests, schools
from app.services.docstore import now_utc, store
from tests.test_api_v2 import api  # noqa: F401
from tests.test_learning_community import as_user, world  # noqa: F401
from tests.test_schools import campus  # noqa: F401
from tests.test_study_help import help_  # noqa: F401
from tests.test_teacher_platform import P, ok, school  # noqa: F401

TELL = school_requests.tell_owner
FORM = {"school": "Nile  School", "city": "Tanta", "person": "Mrs Hoda", "job": "Principal", "phone": "٠١٠ 1234-5678"}


def sign(email, verified=True, uid="own"):
    from app.main import app
    app.dependency_overrides[get_current_user] = lambda: CurrentUser({"uid": uid, "email": email, "email_verified": verified}, staff=True)


@pytest.fixture
def desk(api, monkeypatch):  # noqa: F811
    from app.core.rate_limit import limiter
    limiter.reset()
    monkeypatch.setenv("OWNER_EMAILS", " Boss@Masark.test, ")
    get_settings.cache_clear()
    api.told = []
    monkeypatch.setattr(school_requests, "tell_owner", lambda r: api.told.append(r["school"]))
    sign("boss@masark.test")
    yield api
    limiter.reset()


def ask(s, ip="1.1.1.1", **kw):
    return s.post(f"{P}/school-requests", json={**FORM, **kw}, headers={"cf-connecting-ip": ip})


def test_ask_without_an_account_and_approve(desk):
    from app.main import app
    app.dependency_overrides.pop(get_current_user)
    assert ok(ask(desk), 201) == {"detail": "received"} and desk.told == ["Nile School"]
    assert desk.get(f"{P}/owner/schools").status_code == 401
    sign("boss@masark.test")
    r = ok(desk.get(f"{P}/owner/schools"))["waiting"][0]
    assert r["school"] == "Nile School" and r["phone"] == "01012345678"
    s = ok(desk.post(f"{P}/owner/school-requests/{r['id']}/approve"))
    assert s["name"] == "Nile School" and s["contact"]["person"] == "Mrs Hoda" and len(s["code"]["code"]) == 8 and s["admins"] == 0
    assert desk.post(f"{P}/owner/school-requests/{r['id']}/approve").status_code == 404
    now = ok(desk.get(f"{P}/owner/schools"))
    assert not now["waiting"] and len(now["schools"]) == 1
    desk.fake.users["a1"] = {"language": "en"}
    as_user(desk, "a1")
    assert ok(desk.post(f"{P}/school/join", json={"code": s["code"]["code"], "full_name": "Mrs Hoda"}))["role"] == "admin"
    sign("boss@masark.test")
    s = ok(desk.get(f"{P}/owner/schools"))["schools"][0]
    assert s["admins"] == 1 and s["code"] is None


def test_approving_again_after_a_failure_makes_one_school(desk):
    r = school_requests.ask(FORM)
    schools.create("Nile School", sid="sch_" + r["id"][:12])
    ok(desk.post(f"{P}/owner/school-requests/{r['id']}/approve"))
    assert len(store.list("schools")) == 1 and not store.list("school_requests")


@pytest.mark.parametrize("email,verified", [("boss@masark.test", False), ("other@masark.test", True), (None, True), ("", True)])
def test_nobody_else_gets_in(desk, email, verified):
    rid = school_requests.ask(FORM)["id"]
    sign(email, verified)
    assert ok(desk.post(f"{P}/auth/session"))["owner"] is False
    for method, path, body in (("get", "schools", None), ("post", "schools", {"name": "Mine"}), ("post", f"school-requests/{rid}/approve", None),
                               ("post", f"school-requests/{rid}/refuse", None), ("post", "schools/x/code", None), ("put", "schools/x/paused", {"on": True})):
        assert getattr(desk, method)(f"{P}/owner/{path}", **({"json": body} if body else {})).status_code == 404
    assert store.list("school_requests")[0]["status"] == "new" and not store.list("schools")


def test_no_owner_when_the_setting_is_empty(desk, monkeypatch):
    monkeypatch.setenv("OWNER_EMAILS", " , ")
    get_settings.cache_clear()
    sign("")
    assert desk.get(f"{P}/owner/schools").status_code == 404


def test_what_is_not_accepted(desk):
    for i, bad in enumerate(({"phone": "call me now"}, {"phone": "123 456"}, {"phone": "0101234567²"}, {"phone": "0101234567x"}, {"school": "   a   "}, {"city": "  . "[:2]}, {"person": ""})):
        assert ask(desk, ip=f"2.2.2.{i}", **bad).status_code == 422, bad
    ok(ask(desk, ip="3.3.3.3", website="http://spam"), 201)             # a program: it hears "received", nothing is kept
    assert not store.list("school_requests") and not desk.told
    for i in range(5):
        ok(ask(desk, ip=f"4.4.4.{i}"), 201)
    assert len(store.list("school_requests")) == school_requests.MAX_PER_PHONE == len(desk.told)


def test_one_visitor_cannot_flood(desk):
    codes = [ask(desk, ip="5.5.5.5", phone=f"0100000000{i}").status_code for i in range(6)]
    assert codes == [201] * 5 + [429]
    assert ask(desk, ip="5.5.5.6").status_code == 201


def test_refuse_change_your_mind_and_forget(desk):
    a, b, c = (school_requests.ask({**FORM, "phone": f"0100000000{i}"})["id"] for i in range(3))
    for rid in (a, b):
        ok(desk.post(f"{P}/owner/school-requests/{rid}/refuse"))
    assert len(ok(desk.get(f"{P}/owner/schools"))["refused"]) == 2
    ok(desk.post(f"{P}/owner/school-requests/{a}/approve"))
    school_requests.tick()
    assert {r["id"] for r in store.list("school_requests")} == {b, c}
    store.set(f"school_requests/{b}", {"decided_at": now_utc() - timedelta(days=31)}, merge=True)
    store.set(f"school_requests/{c}", {"created_at": now_utc() - timedelta(days=91)}, merge=True)
    school_requests.tick()
    assert not store.list("school_requests")


def test_a_new_code_ends_the_one_before(desk):
    s = ok(desk.post(f"{P}/owner/schools", json={"name": "Delta School", "city": "Mansoura"}), 201)
    n = ok(desk.post(f"{P}/owner/schools/{s['id']}/code"))
    assert n["code"]["code"] != s["code"]["code"] and len(store.list("school_codes")) == 1
    assert desk.post(f"{P}/owner/schools/nope/code").status_code == 404


def test_pause(campus, monkeypatch):  # noqa: F811
    s = campus
    monkeypatch.setenv("OWNER_EMAILS", "boss@masark.test")
    get_settings.cache_clear()
    as_user(s, "a1")
    code = ok(s.post(f"{P}/school/codes", json={"role": "teacher", "departments": []}), 201)["code"]
    sign("boss@masark.test")
    row = ok(s.get(f"{P}/owner/schools"))["schools"][0]
    assert (row["admins"], row["staff"], row["classes"], row["students"], row["paused"]) == (1, 4, 2, 4, False)
    assert ok(s.put(f"{P}/owner/schools/{s.sid}/paused", json={"on": True}))["paused"] is True
    assert s.post(f"{P}/owner/schools/{s.sid}/code").status_code == 409
    as_user(s, "a1")
    assert ok(s.get(f"{P}/school/me"))["paused"] is True
    for path in ("overview", "students", "staff", f"classes/{s.cls}", "actions", "trainings", "needs"):
        assert s.get(f"{P}/school/{path}").status_code == 403, path
    s.fake.users["t9"] = {"language": "en", "full_name": "New", "role": "teacher"}
    as_user(s, "t9")
    assert s.post(f"{P}/school/join", json={"code": code}).status_code == 403
    as_user(s, "t1")                                                                      # the teacher works on as before
    ok(s.get(f"{P}/teacher/classes/{s.cls}"))
    ok(s.put(f"{P}/teacher/classes/{s.cls}/school", json={"on": False}))
    assert s.put(f"{P}/teacher/classes/{s.cls}/school", json={"on": True}).status_code == 403
    sign("boss@masark.test")
    ok(s.put(f"{P}/owner/schools/{s.sid}/paused", json={"on": False}))
    as_user(s, "a1")
    ok(s.get(f"{P}/school/overview"))


def test_the_owner_is_told_on_the_phone(monkeypatch):
    from firebase_admin import auth as fb_auth
    monkeypatch.setenv("OWNER_EMAILS", "boss@masark.test,gone@masark.test")
    get_settings.cache_clear()
    told = []

    class U:
        uid = "phone"

    def find(email):
        if email.startswith("gone"):
            raise fb_auth.UserNotFoundError("no")
        return U
    monkeypatch.setattr(fb_auth, "get_user_by_email", find)
    monkeypatch.setattr(school_requests.notification_service, "tell", lambda uid, ar, en, *a, **k: told.append((uid, en[1])))
    TELL({"school": "Nile", "city": "Tanta"})
    assert told == [("phone", "Nile, Tanta. Open your link for approving schools.")]
