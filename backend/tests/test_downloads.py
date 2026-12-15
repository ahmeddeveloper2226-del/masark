"""The install link behind the QR code."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def apk(monkeypatch, tmp_path):
    from app.api.routes import downloads
    f = tmp_path / "masark.apk"
    monkeypatch.setattr(downloads, "APK", f)
    return f


def test_link_follows_the_published_file(apk):
    from app.main import app
    c = TestClient(app, follow_redirects=False)
    assert c.get("/get").status_code == 404
    apk.write_bytes(b"one")
    first = c.get("/get")
    assert first.status_code == 302 and first.headers["cache-control"] == "no-store"
    r = c.get(first.headers["location"])
    assert r.content == b"one" and "public" in r.headers["cache-control"]
    assert "masark.apk" in r.headers["content-disposition"]
    apk.write_bytes(b"version two")
    second = c.get("/get/android").headers["location"]
    assert second != first.headers["location"] and c.get(second).content == b"version two"
    old = c.get(first.headers["location"])  # an old link never serves (or caches) the wrong version
    assert old.status_code == 302 and old.headers["location"] == second and old.headers["cache-control"] == "no-store"
