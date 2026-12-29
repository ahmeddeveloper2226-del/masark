"""Animations that explain (see stage.py for how one is made, choose.py for how one is chosen)."""
from __future__ import annotations

from . import film as f
from . import ready
from . import scenes_maths as m
from . import scenes_world as w

SCENES = {x.__name__: x for x in (
    f.film, m.graph, m.scale, m.numberline, m.parts, m.rectangle, m.triangle, m.machine, m.bars, m.equation, m.motion, m.projectile, m.forces, m.vectors, m.wave,
    m.circuit, m.lens, w.atom, w.bond, w.reaction, w.particles, w.diffusion, w.cross, w.orbit, w.cycle, w.chain, w.timeline, w.compare, w.tree,
    w.sentence)}


def stage(kind: str, params: dict, say: list[str] | None = None):
    """The scene itself. Raises ValueError when the numbers make no sense."""
    make = SCENES.get(kind)
    if not make or not isinstance(params, dict):
        raise ValueError("unknown animation")
    try:
        if any(isinstance(params.get(k), str) for k in ("steps", "stages", "branches", "events", "words", "items", "moves", "lines", "forces", "resistors")):
            raise ValueError("a list was expected")
        return make(params, say or [])
    except (KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError, OverflowError, StopIteration) as exc:
        raise ValueError(f"cannot be drawn: {exc!r}") from exc


def build(spec: dict) -> dict:
    """{kind, params, say} -> the finished animation. Raises ValueError like stage()."""
    if spec.get("kind") == "ready":          # a film made by hand is kept by its name: it gets better when the film does
        p = spec.get("params") or {}
        if p.get("name") not in ready.shelf():
            raise ValueError("no such film")
        spec = ready.spec(p["name"], str(p.get("style") or "ar"))
    say = [" ".join(str(x or "").split()) for x in spec.get("say") or [] if not isinstance(x, (dict, list))]
    return stage(str(spec.get("kind")), spec.get("params"), say).program()
