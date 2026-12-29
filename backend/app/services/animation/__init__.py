"""Animations that explain (see stage.py for how one is made, choose.py for how one is chosen)."""
from __future__ import annotations

from . import captions, figures, film as f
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


def build(spec: dict, deep: bool = False, style: str = "ar") -> dict:
    """{kind, params, say} -> the finished animation. Raises ValueError like stage().
    `deep`: for the player of three dimensions (app/stage); without it, or for a scene that has only a flat picture, a program of stage.py."""
    by_hand = spec.get("kind") == "ready"
    if by_hand:          # a film made by hand is kept by its name: it gets better when the film does
        p = spec.get("params") or {}
        if p.get("name") not in ready.shelf():
            raise ValueError("no such film")
        style = str(p.get("style") or style)
        spec = ready.spec(p["name"], style, deep, p.get("angle"))
    say = [" ".join(str(x or "").split()) for x in spec.get("say") or [] if not isinstance(x, (dict, list))]
    kind, params = str(spec.get("kind")), spec.get("params")
    if kind in figures.GEOMETRY:
        if not deep:
            raise ValueError("this one has no flat picture")
        return figures.program(kind, params, {}, say, style)
    made = stage(kind, params, say)
    if not say and by_hand:
        say = captions.from_labels(kind, params, style) if kind == "sentence" else captions.write(kind, params, made.facts, style)
        made = stage(kind, params, say)
    return (figures.program(kind, params, made.facts, say, style) if deep else None) or made.program()
