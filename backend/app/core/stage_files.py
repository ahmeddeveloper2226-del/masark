"""The player of the animations in three dimensions (app/stage): one page, shown inside the app and inside the dashboard.

It stands on the server, so a better film or a better picture reaches every phone without a new version of the app. The files are
asked for under a name made of their content: they are kept for a year, and a change is a new name.
"""
import hashlib
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

DIR = Path(__file__).resolve().parents[1] / "stage"


def version() -> str:
    h = hashlib.sha256()
    for p in sorted(DIR.rglob("*")):
        if p.is_file():
            h.update(p.name.encode() + p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


class _Files(StaticFiles):
    async def get_response(self, path, scope):
        if not path.endswith(".js"):
            raise HTTPException(404)
        r = await super().get_response(path, scope)
        r.headers["Content-Type"] = "text/javascript; charset=utf-8"
        r.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return r


def mount(app: FastAPI) -> None:
    now = version()
    # every part is asked for at once: one after the other they would each wait for the way to the server
    parts = "".join(f'<link rel="modulepreload" href="/stage/VERSION/{p.relative_to(DIR).as_posix()}">' for p in sorted(DIR.rglob("*.js")))
    page = (DIR / "player.html").read_text("utf-8").replace("PARTS", parts).replace("VERSION", now)

    @app.api_route("/stage/player", methods=["GET", "HEAD"], include_in_schema=False)
    def player():
        return HTMLResponse(page, headers={"Cache-Control": "no-cache"})

    app.mount(f"/stage/{now}", _Files(directory=DIR), name="stage")
