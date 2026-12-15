"""The web dashboard is served next to the API, and is simply absent when it was not built."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import dashboard


def test_served_with_the_right_caching(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>hi</p>")
    (tmp_path / "assets" / "a.js").write_text("1")
    app = FastAPI()
    dashboard.mount(app, tmp_path)
    c = TestClient(app)
    page = c.get("/dashboard")  # follows the redirect to /dashboard/
    assert page.text == "<p>hi</p>" and page.headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/dashboard/assets/a.js").headers["cache-control"]
    assert c.get("/dashboard/../main.py").status_code == 404


def test_not_built_means_not_mounted(tmp_path):
    app = FastAPI()
    dashboard.mount(app, tmp_path)
    assert TestClient(app).get("/dashboard/").status_code == 404
