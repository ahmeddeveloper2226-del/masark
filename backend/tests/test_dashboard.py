"""The web pages are served next to the API, each kind of person at their own address; simply absent when not built."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import dashboard


def test_every_door_and_the_right_caching(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>hi</p>")
    (tmp_path / "assets" / "a.js").write_text("1")
    app = FastAPI()
    dashboard.mount(app, tmp_path)
    c = TestClient(app)
    for path in ("/teacher", "/teacher/", "/school", "/owner"):
        page = c.get(path)
        assert page.text == "<p>hi</p>" and page.headers["cache-control"] == "no-cache", path
    for path in ("/dashboard", "/dashboard/"):  # the address from before
        r = c.get(path, follow_redirects=False)
        assert r.status_code == 307 and r.headers["location"] == "/teacher"
    assert "immutable" in c.get("/dashboard/assets/a.js").headers["cache-control"]
    assert c.get("/dashboard/../main.py").status_code == 404
    assert c.get("/parent").status_code == 404


def test_not_built_means_not_mounted(tmp_path):
    app = FastAPI()
    dashboard.mount(app, tmp_path)
    for path in ("/dashboard/", "/teacher", "/school", "/owner"):
        assert TestClient(app).get(path).status_code == 404
