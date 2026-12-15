"""Serves the built web dashboard (the /dashboard project) on the API's own address, so it needs no CORS
and no second host. The image build puts it in ./dashboard; without it (plain `uvicorn`) nothing is mounted."""
from pathlib import Path

from fastapi import FastAPI
from starlette.staticfiles import StaticFiles

DIST = Path(__file__).resolve().parents[2] / "dashboard"


class _Dashboard(StaticFiles):
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        # file names under assets/ change with their content; the page itself must always be fresh
        r.headers["Cache-Control"] = "public, max-age=31536000, immutable" if path.startswith("assets") else "no-cache"
        return r


def mount(app: FastAPI, dist: Path = DIST) -> None:
    if (dist / "index.html").is_file():
        app.mount("/dashboard", _Dashboard(directory=dist, html=True), name="dashboard")
