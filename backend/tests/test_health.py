from fastapi.testclient import TestClient


def test_health_endpoint():
    from app.main import app
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_protected_route_requires_auth():
    from app.main import app
    client = TestClient(app)
    resp = client.get("/api/v1/users/me")
    assert resp.status_code == 401


def test_store_pages_are_public(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setenv("SUPPORT_EMAIL", "help@example.com")
    c = TestClient(app)
    for path in ("/privacy", "/delete-account"):
        r = c.get(path)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        assert "help@example.com" in r.text and "Masark" in r.text
