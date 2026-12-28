"""The stage an animation is built on.

An animation is a small program: things (circles, boxes, lines, words) and, for each, how its place, size, light and so on
change over time, cut into steps with one sentence each. It is made here once; the app (mobile/lib/widgets/animation.dart) and
the dashboard (dashboard/src/Animation.tsx) only play it, so a new kind of animation needs no new app.

  {v, w, h, d: seconds, steps: [{t, say}], items: [{k, ...how it looks, a: {property: [[time, value, ease], ...]}}]}

  k: c circle · r box · p line through points · t words · flow dots running along a line · wave · gas particles in a box
  properties that move: x y o(pacity) s(cale) rt (degrees) d(rawn part of a line 0..1) w h r m (gas: 0 solid, 1 liquid, 2 gas)
  ease: "" smooth · l steady · o fast then slow · b with a little bounce
  colours are names; both players know them: ink soft line panel brand mint sun rose violet sky good bad
"""
from __future__ import annotations

import re

W, H = 360, 230
VERSION = 1


def label(v, n: int = 40) -> str:
    """A short text for the stage: no marks of the chat, a fraction on one line."""
    t = re.sub(r"[`*$#\\{}]", "", str(v if v is not None else "")).strip()
    t = re.sub(r"\(([^()/]{1,12})\)/\(([^()/]{1,12})\)", lambda m: f"{_atom(m[1])}/{_atom(m[2])}", t)
    t = " ".join(t.split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def _atom(t: str) -> str:
    return t if re.fullmatch(r"[\w.²³]+", t.strip()) else f"({t})"


_POWER = str.maketrans("0123456789-+n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿ")


def pretty(t: str) -> str:
    """3t^2-4*t -> 3t² − 4t"""
    t = re.sub(r"\^\(?([-+]?\d+|n)\)?", lambda m: m[1].translate(_POWER), str(t).split("=")[-1].replace("**", "^"))
    t = re.sub(r"(?<=[\d)])\s*\*\s*(?=[A-Za-z(])", "", t).replace("*", "×").replace("sqrt", "√")
    return label(re.sub(r"(?<=[\w)⁰-⁹²³¹])\s*([+\-−])\s*(?=[\w(√])", lambda m: f" {'−' if m[1] in '-−' else '+'} ", t), 26)


def num(v: float) -> str:
    """4.0 -> 4, 2.3333 -> 2.33, -3 -> −3"""
    r = round(float(v), 2)
    t = str(int(r)) if r == int(r) else f"{r:g}"
    return t.replace("-", "−")


class Item:
    def __init__(self, stage: "Stage", kind: str, look: dict):
        self.born, self.seen = stage.t, look.get("o", 1)  # how clearly it is seen once it is there
        self.stage, self.d, self.now, self.a = stage, {"k": kind, **look}, {"o": 1, "s": 1, "rt": 0, "d": 1, **look}, {}
        stage.items.append(self)

    def set(self, delay: float = 0, **to) -> "Item":
        """At once, `delay` seconds into this step."""
        return self.to(delay, 0, **to)

    def to(self, delay: float = 0, dur: float = 0.7, ease: str = "", **to) -> "Item":
        start = self.stage.t + delay
        for p, v in to.items():
            keys = self.a.setdefault(p, [])
            if not keys or keys[-1][0] < start:
                keys.append([start, self.now.get(p, 0)])
            keys.append([start + dur, v, ease] if ease else [start + dur, v])
            self.now[p] = v
        self.stage.end = max(self.stage.end, start + dur)
        return self

    # --- coming and going
    def fade(self, delay: float = 0, dur: float = 0.5) -> "Item":
        self.now["o"] = 0
        return self.to(delay, dur, o=self.seen)

    def pop(self, delay: float = 0, dur: float = 0.55) -> "Item":
        self.now.update(o=0, s=0.4)
        return self.to(delay, dur * 0.6, o=self.seen).to(delay, dur, "b", s=1)

    def rise(self, delay: float = 0, dur: float = 0.6, by: float = 14) -> "Item":
        y = self.now["y"]
        self.now.update(o=0, y=y + by)
        return self.to(delay, dur, "o", o=self.seen, y=y)

    def draw(self, delay: float = 0, dur: float = 0.9, ease: str = "") -> "Item":
        self.now["d"] = 0
        return self.to(delay, dur, ease, d=1)

    def hide(self, delay: float = 0, dur: float = 0.4) -> "Item":
        return self.to(delay, dur, o=0)

    def back(self, n: int = 0) -> "Item":
        """Behind everything but the first n things."""
        self.stage.items.remove(self)
        self.stage.items.insert(n, self)
        return self

    def pulse(self, delay: float = 0, times: int = 2, by: float = 1.18) -> "Item":
        for i in range(times):
            self.to(delay + i * 0.6, 0.3, s=by).to(delay + i * 0.6 + 0.3, 0.3, s=1)
        return self

    def sway(self, **loops) -> "Item":
        """A little life that never stops: property=(how much, seconds, start 0..1)."""
        self.d["l"] = {p: list(v) for p, v in loops.items()}
        return self

    def json(self) -> dict:
        r = lambda v: round(v, 3) if isinstance(v, float) else v  # noqa: E731
        out = {k: ([[r(a), r(b)] for a, b in v] if k == "pts" else r(v)) for k, v in self.d.items() if v is not None}
        if self.born and "o" not in self.a:  # it does not exist before its step
            self.a["o"] = [[self.born, 0], [self.born, 1]]
        if self.a:
            out["a"] = {p: [[r(x) for x in key] for key in keys] for p, keys in self.a.items()}
        return out


class Stage:
    def __init__(self, say: list[str] | None = None, h: int = H):
        self.items: list[Item] = []
        self.steps: list[dict] = []
        self.t = self.end = 0.0
        self.h, self.say = h, list(say or [])
        self.facts: dict = {}  # results the sentences need (captions.py)

    def step(self) -> int:
        """Begins the next step, when everything before it has moved and could be read."""
        if self.steps:
            words = len(self.steps[-1]["say"].split())
            self.t = round(max(self.end + 0.5, self.t + (1.0 + words * 0.36 if words else 0)), 3)
            self.end = self.t
        n = len(self.steps)
        self.steps.append({"t": self.t, "say": self.say[n] if n < len(self.say) else ""})
        return n

    # --- things
    def circle(self, x, y, r, f="brand", **k) -> Item:
        return Item(self, "c", {"x": x, "y": y, "r": r, "f": f, **k})

    def box(self, x, y, w, h, f="brand", q=8, **k) -> Item:
        return Item(self, "r", {"x": x, "y": y, "w": w, "h": h, "f": f, "q": q, **k})

    def path(self, pts, c="brand", sw=3, **k) -> Item:
        """x, y move the whole line; h=1 puts an arrow head at its end; f fills it."""
        return Item(self, "p", {"x": 0, "y": 0, "pts": [list(p) for p in pts], "c": c, "sw": sw, **k})

    def arrow(self, x1, y1, x2, y2, c="sun", sw=4, **k) -> Item:
        return self.path([(x1, y1), (x2, y2)], c, sw, h=1, **k)

    def text(self, x, y, t, z=14, c="ink", b=1, mw=None, **k) -> Item:
        return Item(self, "t", {"x": x, "y": y, "t": t, "z": z, "c": c, "b": b, "mw": mw or 340, **k})

    def flow(self, pts, n=6, sp=40, r=3.2, c="sun", **k) -> Item:
        return Item(self, "flow", {"x": 0, "y": 0, "pts": [list(p) for p in pts], "n": n, "sp": sp, "r": r, "c": c, **k})

    def program(self) -> dict:
        words = len(self.steps[-1]["say"].split()) if self.steps else 0
        d = round(max(self.end + 0.8, self.t + 1.2 + words * 0.36), 2)
        return {"v": VERSION, "w": W, "h": self.h, "d": d, "steps": self.steps, "items": [i.json() for i in self.items]}
