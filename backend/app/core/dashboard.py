"""Serves the built web pages (the /dashboard project) on the API's own address, so they need no CORS and no second host.

  /teacher   teachers        /school   a school's administrators        /owner   the owner of Masark approves schools

One build; the address decides which door opens (dashboard/src/App.tsx). /dashboard, the address from before, goes to
/teacher; its scripts and pictures stay there. The image build puts it in ./dashboard; without it (plain `uvicorn`)
nothing is mounted. Parents have no web page: they use the app."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from starlette.staticfiles import StaticFiles

DIST = Path(__file__).resolve().parents[2] / "dashboard"
DOORS = ("teacher", "school", "owner")


class _Files(StaticFiles):
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        # file names under assets/ change with their content
        r.headers["Cache-Control"] = "public, max-age=31536000, immutable" if path.startswith("assets") else "no-cache"
        return r


def mount(app: FastAPI, dist: Path = DIST) -> None:
    page = dist / "index.html"
    if not page.is_file():
        return

    def door():
        return FileResponse(page, headers={"Cache-Control": "no-cache"})  # the page itself must always be fresh

    def before():
        return RedirectResponse("/teacher", headers={"Cache-Control": "no-cache"})

    for d in DOORS:
        for path in (f"/{d}", f"/{d}/"):
            app.add_api_route(path, door, methods=["GET", "HEAD"], include_in_schema=False)
    for path in ("/dashboard", "/dashboard/"):
        app.add_api_route(path, before, methods=["GET", "HEAD"], include_in_schema=False)
    app.mount("/dashboard", _Files(directory=dist), name="dashboard")
