"""A film: things in a real place that DO something, so that the idea is seen and not read.

Whoever directs (the AI, or one of us in films.txt) only says what stands where and what it does:

  {"shots": [{"place": "street", "put": {"boy": {"is": "🧒", "at": [2, 5]}, "box": {"is": "block", "at": [4, 5], "name": "mass"}},
              "do": [{"who": "boy", "does": "push", "what": "box", "to": [8, 5]}]}, ...]}

  at, to   [x 0..10 from the left, y 0..6 from the top; 5 stands on the ground], ["on", id], ["in", id], or an id (= beside it)
  is       one emoji, or something drawn here (LOOKS)
  a shot without "place" goes on in the same picture; "zoom": id looks inside that thing: a new picture seen through a magnifier

How it looks and how long it takes is decided here, so every film is tidy, whoever directed it.
"""
from __future__ import annotations

import math
import random
import re

from .stage import W, Item, Stage, label

GROUND = 191
COLOURS = {"red": "rose", "pink": "rose", "blue": "sky", "green": "good", "yellow": "sun", "orange": "sun", "gold": "sun", "purple": "violet", "teal": "brand", "white": "ink",
           "grey": "soft", "gray": "soft", "black": "soft", "brown": "sun", **{c: c for c in ("brand", "mint", "sun", "rose", "violet", "sky", "good", "bad", "soft", "ink")}}
_ON_LIGHT = {"sun", "good", "sky", "mint", "ink", "soft"}
_EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u231A-\u23FF\u2194-\u21AA]")
_TOO_NEW = re.compile("[\U0001FA74\U0001FA75-\U0001FA77\U0001FA7B-\U0001FA7F\U0001FA87-\U0001FA8F\U0001FAA9-\U0001FAAF\U0001FAB7-\U0001FABF\U0001FAC3-\U0001FACF\U0001FAD7-\U0001FAFF\U0001F6DC-\U0001F6DF\U0001F7F0\U0001F979\U0001F9CC]")
_FACES_LEFT = set("🚗🚙🚕🚌🚚🚛🚜🚲🏍🛵🚂🚑🚒🚓🐎🐪🐫🐄🐂🐑🐐🐕🐈🐟🐠🐬🦈🐢🐍🐘🦁🐁🦆🐌🚶🏃⛵🚢🏇🚴🐜🐝🦅")
MOST = {"shots": 6, "put": 7, "do": 6, "stage": 11}


def _px(at) -> tuple[float, float]:
    x, y = (float(v) for v in at)
    return 26 + min(max(x, 0.2), 9.8) * 30.8, 28 + min(max(y, 0.0), 5.6) * 28.6


class Actor:
    """A thing made of one or more items that stay together."""

    def __init__(self, x: float, y: float, w: float, h: float):
        self.x, self.y, self.w, self.h, self.k = x, y, w, h, 1.0
        self.look = self.colour = self.size = None
        self.riders: list[Actor] = []        # what stands on it or in it goes where it goes
        self.lights: list[Item] = []
        self.legs: list[Item] = []
        self.arms: list[Item] = []
        self.parts: list[tuple[Item, float, float]] = []
        self.level: tuple | None = None      # (the item, the height of the inside)
        self.tag: list[tuple[Item, float, float]] = []

    def add(self, item: Item) -> Item:
        self.parts.append((item, item.now["x"] - self.x, item.now["y"] - self.y))
        return item

    def show(self, delay: float) -> "Actor":
        for i, (it, _, _) in enumerate(self.parts):
            it.pop(delay + min(i, 12) * 0.025)
        return self

    def go(self, delay: float, dur: float, x: float, y: float, ease: str = "") -> "Actor":
        if self.legs and abs(x - self.x) > 14:  # it walks
            n = max(2, round(dur / 0.22))
            for i in range(n + 1):
                for j, leg in enumerate(self.legs):
                    leg.to(delay + i * dur / (n + 1), dur / (n + 1), "l", rt=0 if i == n else 26 * (1 if (i + j) % 2 else -1))
        for one in self.riders:
            one.go(delay, dur, one.x + x - self.x, one.y + y - self.y, ease)
        self.x, self.y = x, y
        for it, ox, oy in self.parts + self.tag:
            it.to(delay, dur, ease, x=x + ox * self.k, y=y + oy * self.k)
        return self

    def scale(self, delay: float, dur: float, k: float, ease: str = "b") -> "Actor":
        self.w, self.h, self.k = self.w * k / self.k, self.h * k / self.k, k
        for it, ox, oy in self.parts:
            it.to(delay, dur, ease, s=k, x=self.x + ox * k, y=self.y + oy * k)
        for it, ox, oy in self.tag:
            it.to(delay, dur, x=self.x + ox * k, y=self.y + oy * k)
        return self

    def hide(self, delay: float, dur: float = 0.35) -> "Actor":
        for it, _, _ in self.parts + self.tag:
            it.hide(delay, dur)
        return self

    def reach(self, delay: float, way: int, dur: float) -> None:
        """Both arms go up to something on the right (1) or the left (-1), and down again."""
        for i, arm in enumerate(self.arms):
            rest = arm.now["rt"]
            arm.to(delay, 0.25, rt=-way * (86 + 8 * i)).to(delay + max(0.3, dur), 0.3, rt=rest)

    def round(self, delay: float, dur: float, by: float) -> None:
        """The whole of it turns round its middle."""
        n = max(4, round(abs(by) / 20))
        self.turned = getattr(self, "turned", 0.0)
        for i in range(1, n + 1):
            t = math.radians(self.turned + by * i / n)
            for it, ox, oy in self.parts:
                it.to(delay + (i - 1) * dur / n, dur / n, "l", x=self.x + (ox * math.cos(t) - oy * math.sin(t)) * self.k, y=self.y + (ox * math.sin(t) + oy * math.cos(t)) * self.k,
                      rt=it.now["rt"] + by / n)
        self.turned += by
        self.leaning = getattr(self, "leaning", 0.0) + by
        t = math.radians(by)
        self.parts = [(it, ox * math.cos(t) - oy * math.sin(t), ox * math.sin(t) + oy * math.cos(t)) for it, ox, oy in self.parts]
        self.turned = 0.0

    def shake(self, delay: float, dur: float = 0.6, by: float = 4) -> "Actor":
        n = max(4, round(dur / 0.09))
        for it, ox, _ in self.parts:
            home = self.x + ox * self.k
            for i in range(n):
                it.to(delay + i * dur / n, dur / n, "l", x=home + (by if i % 2 == 0 else -by) * (i < n - 1))
        return self


# ----------------------------------------------------------------------------- what things look like
def _cluster(n: int, step: float) -> list[tuple[float, float]]:
    """n places close together, the middle first."""
    if n == 1:
        return [(0, 0)]
    per = min(n, 4 if n <= 8 else 5 if n <= 10 else 6)
    rows = math.ceil(n / per)
    out = []
    for i in range(n):
        r, c = divmod(i, per)
        here = min(per, n - r * per)
        out.append(((c - (here - 1) / 2) * step, (r - (rows - 1) / 2) * step))
    return out


def _formula(s: Stage, a: Actor, name: str, x: float, y: float, z: float) -> None:
    from .scenes_world import _ATOM_COL, _count
    els = [e for e, k in _count(name).items() for _ in range(k)]
    if len(els) > 12:
        raise ValueError("molecule too big")
    r = (9.5 if len(els) < 6 else 7.5) * z

    def ball(e, bx, by):
        rr = r * (0.8 if e == "H" else 1)
        a.add(s.circle(bx, by, rr, _ATOM_COL.get(e, "sky"), g=1))
        a.add(s.text(bx, by, e, rr * 1.05, "night"))
    if len(els) <= 2:
        for j, e in enumerate(els):
            ball(e, x + (j - (len(els) - 1) / 2) * r * 1.6, y)
        return
    mid = max(set(els), key=lambda e: (e not in ("H",) and els.count(e) == 1, e == "C"))
    rest = els[:]
    rest.remove(mid)
    for j, e in enumerate(rest):
        t = (0.65, math.pi - 0.65)[j] if els.count("H") == 2 and len(rest) == 2 else 2 * math.pi * j / len(rest)
        ball(e, x + r * 1.5 * math.cos(t), y + r * 1.5 * math.sin(t))
    ball(mid, x, y)


def _sign(s, a, x, y, z, col, t):
    a.add(s.circle(x, y, 9.5 * z, col, g=1))
    a.add(s.text(x, y, t, 15 * z, "night"))


def _p(s, a, x, y, pts, c, sw, **k):
    return a.add(s.path(pts, c, sw, x=x, y=y, **k))


def _block(s, a, x, y, z, c):
    a.add(s.box(x, y, 40 * z, 34 * z, c, 6))
    _p(s, a, x, y, [(-20 * z, -6 * z), (20 * z, -6 * z)], "night", 1.5, o=0.35)


def _wall(s, a, x, y, z, c):
    for r in range(5):
        for k in range(2):
            a.add(s.box(x + (k - 0.5) * 13 * z + (3 * z if r % 2 else -3 * z), y + (r - 2) * 15 * z, 12 * z, 13 * z, c, 2))


def _tank(s, a, x, y, z, c, level=0.6):
    w, h = 62 * z, 66 * z
    inner = a.add(s.box(x, y + h / 2 - h * level / 2, w - 6, h * level, c, 5, o=0.75))
    a.level = (inner, h)
    _p(s, a, x, y, [(-w / 2, -h / 2), (-w / 2, h / 2), (w / 2, h / 2), (w / 2, -h / 2)], "ink", 3.5)


def _tube(s, a, x, y, z, c):
    w, h = 210 * z, 44 * z
    a.add(s.box(x, y, w, h, c, 10, o=0.16))
    for d in (-1, 1):
        _p(s, a, x, y, [(-w / 2, d * h / 2), (w / 2, d * h / 2)], c, 5)


def _cell(s, a, x, y, z, c):
    a.add(s.circle(x, y, 34 * z, c, o=0.3))
    a.add(s.circle(x, y, 34 * z, None, c=c, sw=3.5))
    a.add(s.circle(x - 5 * z, y + 3 * z, 11 * z, "violet"))
    for dx, dy in ((14, -13), (17, 10), (-13, -17)):
        a.add(s.circle(x + dx * z, y + dy * z, 3.5 * z, "sun"))


def _membrane(s, a, x, y, z, c):
    for i in range(9):
        a.add(s.box(x, y + (i - 4) * 17 * z, 10 * z, 11 * z, c, 4))


def _kidney(s, a, x, y, z, c):
    a.add(s.path([(x, y - 10 * z), (x + 42 * z, y - 12 * z)], "rose", 5))
    a.add(s.path([(x, y - 1 * z), (x + 42 * z, y - 1 * z)], "sky", 5))
    a.add(s.path([(x + 4 * z, y + 4 * z), (x + 20 * z, y + 14 * z), (x + 22 * z, y + 38 * z)], "sun", 5))
    for dy, r in ((-16, 19), (0, 17), (16, 19)):
        a.add(s.circle(x - (6 if dy else 14) * z, y + dy * z, r * z, "rose"))
    a.add(s.circle(x - 6 * z, y, 8 * z, "sun"))


def _magnet(s, a, x, y, z, c):
    for d, col, t in ((-1, "rose", "N"), (1, "sky", "S")):
        a.add(s.box(x + d * 18 * z, y, 36 * z, 24 * z, col, 4))
        a.add(s.text(x + d * 18 * z, y, t, 14 * z, "night"))


def _lamp(s, a, x, y, z, c):
    a.add(s.circle(x, y - 6 * z, 15 * z, "line", c="soft", sw=2.5))
    a.add(s.box(x, y + 13 * z, 13 * z, 10 * z, "soft", 3))


def _spring(s, a, x, y, z, c):
    _p(s, a, x, y, [(0, -34 * z), *[((12 if i % 2 else -12) * z, (-28 + i * 7) * z) for i in range(9)], (0, 34 * z)], c, 3)


def _stairs(s, a, x, y, z, c):
    for i in range(4):
        h = (i + 1) * 15 * z
        a.add(s.box(x + (i - 1.5) * 26 * z, y + 30 * z - h / 2, 25 * z, h, c, 3))


def _plate(s, a, x, y, z, c, t):
    col = "rose" if t == "+" else "sky"
    a.add(s.box(x, y, 14 * z, 120 * z, col, 5))
    for i in range(4):
        a.add(s.text(x, y + (i - 1.5) * 28 * z, t, 15 * z, "night"))


def _bar(s, a, x, y, z, c, level=0.5):
    h = 92 * z
    a.add(s.box(x, y, 26 * z, h, "line", 7))
    a.level = (a.add(s.box(x, y + h / 2 - h * level / 2, 26 * z, h * level, c, 7)), h)


def _person(s, a, x, y, z, c):
    a.add(s.circle(x, y - 22 * z, 9 * z, "sun"))
    _p(s, a, x, y, [(0, -13 * z), (0, 8 * z)], c, 7 * z)
    _p(s, a, x, y, [(-12 * z, 0), (0, -8 * z), (12 * z, 0)], c, 4 * z)
    _p(s, a, x, y, [(-9 * z, 28 * z), (0, 8 * z), (9 * z, 28 * z)], c, 4.5 * z)


_PEOPLE = re.compile(r"^(?:[👦👧👨👩🧒🧑👴👵🧓🧔👱🧕👳👮👷💂🤴👸👶](?:[🏻-🏿])?(?:\u200d[\u2640\u2642👨👩🏫🎓⚕🌾🍳🔧🏭💼🔬💻🎤🎨✈🚀🚒⚖]\ufe0f?)?\ufe0f?|[😀-🙏🤓🤔🤩🥵🥶😎🧐])$")
_CLOTHES = ("brand", "violet", "rose", "sky", "good", "sun")


def _somebody(s, a, x, y, z, c, face):
    """A person from head to foot; the legs and arms hang on the hip and the shoulder, so they can walk and push."""
    hip, neck = y + 9 * z, y - 7 * z
    legs = [a.add(s.path([(0, 0), (0, 20 * z)], "soft", 6 * z, x=x + d * 4 * z, y=hip)) for d in (-1, 1)]
    a.add(s.box(x, y + 2 * z, 18 * z, 23 * z, c, 7))
    arms = [a.add(s.path([(0, 0), (0, 15 * z)], c, 5 * z, x=x + d * 9 * z, y=neck, rt=-d * 14)) for d in (-1, 1)]
    a.add(s.text(x, y - 20 * z, face, 25 * z, mw=80))
    a.legs, a.arms = legs, arms


_FLAGS = {"🇪🇬": "-rose ink night", "🇫🇷": "|sky ink rose", "🇩🇪": "-night rose sun", "🇮🇹": "|good ink rose", "🇷🇺": "-ink sky rose", "🇾🇪": "-rose ink night", "🇸🇾": "-good ink night",
          "🇮🇶": "-rose ink night", "🇳🇱": "-rose ink sky", "🇦🇹": "-rose ink rose", "🇧🇪": "|night sun rose", "🇮🇪": "|good ink sun", "🇱🇾": "-rose night good", "🇸🇩": "-rose ink night",
          "🇵🇸": "-night ink good", "🇯🇴": "-night ink good", "🇰🇼": "-good ink rose", "🇦🇪": "-good ink night", "🇪🇹": "-good sun rose", "🇭🇺": "-rose ink good", "🇮🇳": "-sun ink good",
          "🇬🇧": "+sky ink rose", "🇹🇷": "*rose ink", "🇹🇳": "*rose ink", "🇩🇿": "*good ink", "🇵🇰": "*good ink", "🇸🇦": "=good ink", "🇯🇵": "o ink rose", "🇨🇳": "o rose sun", "🇲🇦": "o rose good",
          "🇺🇸": "-rose ink rose", "🇪🇸": "-rose sun rose", "🇵🇱": "-ink rose", "🇬🇷": "-sky ink sky", "🇮🇱": "-sky ink sky"}


def _flag(s, a, x, y, z, c, which):
    """Windows has no pictures of flags."""
    how, cols = which[0], which[1:].split()
    w, h = 44 * z, 28 * z
    a.add(s.box(x - w / 2 - 2 * z, y + 9 * z, 3 * z, h + 18 * z, "soft", 1))
    if how in "-|":
        for i, col in enumerate(cols):
            n = len(cols)
            a.add(s.box(x, y - h / 2 + h / n * (i + 0.5), w, h / n, col, 0) if how == "-" else s.box(x - w / 2 + w / n * (i + 0.5), y, w / n, h, col, 0))
        return
    a.add(s.box(x, y, w, h, cols[0], 0))
    if how == "+":
        for col, k in ((cols[1], 7), (cols[2], 3.5)):
            _p(s, a, x, y, [(-w / 2 + 2, -h / 2 + 2), (w / 2 - 2, h / 2 - 2)], col, k * z * 0.6, cap=0)
            _p(s, a, x, y, [(-w / 2 + 2, h / 2 - 2), (w / 2 - 2, -h / 2 + 2)], col, k * z * 0.6, cap=0)
            a.add(s.box(x, y, w, k * 1.3 * z, col, 0))
            a.add(s.box(x, y, k * 1.3 * z, h, col, 0))
    elif how == "*":
        a.add(s.circle(x - 3 * z, y, 9 * z, cols[1]))
        a.add(s.circle(x, y, 7.4 * z, cols[0]))
        a.add(s.circle(x + 6 * z, y, 2.4 * z, cols[1]))
    elif how == "=":
        a.add(s.box(x, y - 3 * z, 26 * z, 6 * z, cols[1], 3))
        a.add(s.box(x, y + 6 * z, 24 * z, 2 * z, cols[1], 1))
    else:
        a.add(s.circle(x, y, 7.5 * z, cols[1]))


def _leaf(s, a, x, y, z, c):
    side = [(56 * z * (t / 12 - 0.5), -25 * z * math.sin(math.pi * t / 12)) for t in range(13)]
    _p(s, a, x, y, [*side, *[(px, -py) for px, py in reversed(side)]], c, 3, f=c, close=1, o=0.85)
    _p(s, a, x, y, [(-28 * z, 0), (28 * z, 0)], "night", 2, o=0.5)
    for i in (-12, 0, 12):
        for d in (-1, 1):
            _p(s, a, x, y, [(i * z, 0), ((i + 9) * z, d * 12 * z)], "night", 1.5, o=0.4)


def _mountain(s, a, x, y, z, c):
    _p(s, a, x, y, [(-48 * z, 38 * z), (-6 * z, -36 * z), (14 * z, -6 * z), (22 * z, -16 * z), (50 * z, 38 * z)], c, 2, f=c, close=1)


def _land(s, a, x, y, z, c):
    _p(s, a, x, y, [(-46 * z, -10 * z), (-30 * z, -30 * z), (4 * z, -27 * z), (22 * z, -34 * z), (46 * z, -12 * z), (40 * z, 14 * z), (18 * z, 30 * z), (-12 * z, 26 * z), (-38 * z, 20 * z)],
       c, 3, f=c, close=1, o=0.8)


def _ground_box(s, a, x, y, z, c):
    a.add(s.box(x, y, 96 * z, 10 * z, c, 4))
    for d in (-1, 1):
        a.add(s.box(x + d * 38 * z, y + 18 * z, 7 * z, 28 * z, c, 2))


def _coil(s, a, x, y, z, c):
    for i in range(6):
        _p(s, a, x, y, [((i * 10 - 25 + 5 * math.cos(t)) * z, 21 * z * math.sin(t)) for t in (2 * math.pi * k / 16 for k in range(17))], c, 2.6)
    _p(s, a, x, y, [(-25 * z, 21 * z), (-40 * z, 21 * z)], c, 2.6)
    _p(s, a, x, y, [(25 * z, 21 * z), (40 * z, 21 * z)], c, 2.6)


def _antibody(s, a, x, y, z, c):
    _p(s, a, x, y, [(0, 15 * z), (0, 0), (-11 * z, -13 * z)], c, 4.5 * z)
    _p(s, a, x, y, [(0, 0), (11 * z, -13 * z)], c, 4.5 * z)


def _angle(s, a, x, y, z, c):
    _p(s, a, x, y, [(30 * z, -26 * z), (-28 * z, 18 * z), (34 * z, 18 * z)], c, 4 * z)


# name: (what it is good for, how it is drawn, width, height, its own colour, how many may stand together)
LOOKS = {
    "ball": ("any round thing", lambda s, a, x, y, z, c: a.add(s.circle(x, y, 13 * z, c, g=1)), 26, 26, "sun", 12),
    "dot": ("particles, seeds, small things in number", lambda s, a, x, y, z, c: a.add(s.circle(x, y, 5.5 * z, c, g=1)), 11, 11, "sky", 12),
    "charge+": ("positive charge, proton", lambda s, a, x, y, z, c: _sign(s, a, x, y, z, "rose", "+"), 19, 19, "rose", 10),
    "charge-": ("electron, negative charge", lambda s, a, x, y, z, c: _sign(s, a, x, y, z, "sky", "−"), 19, 19, "sky", 10),
    "block": ("a body with a mass, a crate", _block, 40, 34, "sun", 4),
    "wall": ("a wall, a barrier", _wall, 30, 75, "rose", 1),
    "tank": ("a container that fills and empties (level 0..1)", _tank, 62, 66, "sky", 1),
    "bar": ("an amount that rises and falls (level 0..1)", _bar, 26, 92, "brand", 1),
    "tube": ("a pipe, a vein, a wire from inside: long, lying", _tube, 210, 44, "rose", 1),
    "cell": ("a living cell", _cell, 68, 68, "mint", 3),
    "membrane": ("a wall with gaps that lets some things through", _membrane, 12, 150, "good", 1),
    "kidney": ("a kidney cut open", _kidney, 78, 76, "rose", 2),
    "magnet": ("a bar magnet, N left", _magnet, 72, 24, "rose", 1),
    "lamp": ("a bulb; glow switches it on", _lamp, 30, 42, "sun", 3),
    "spring": ("a spring that hangs", _spring, 26, 70, "mint", 1),
    "coil": ("a coil of wire", _coil, 82, 46, "sun", 1),
    "plank": ("a straight board: a lever, a ruler, a bridge", lambda s, a, x, y, z, c: a.add(s.box(x, y, 150 * z, 9 * z, c, 4)), 150, 9, "sun", 1),
    "ring": ("an empty circle: a shell of an atom, an orbit, a group, a limit", lambda s, a, x, y, z, c: a.add(s.circle(x, y, 32 * z, None, c=c, sw=2.5)), 64, 64, "soft", 2),
    "frame": ("an empty box to put things in: a part of a whole, a room, a set", lambda s, a, x, y, z, c: a.add(s.box(x, y, 78 * z, 70 * z, None, 10, c=c, sw=3)), 78, 70, "soft", 3),
    "angle": ("an angle", _angle, 64, 46, "sun", 1),
    "antibody": ("an antibody", _antibody, 24, 30, "sun", 6),
    "stairs": ("a staircase up to the right", _stairs, 104, 60, "brand", 1),
    "table": ("a table or shelf to put things on", _ground_box, 96, 46, "soft", 1),
    "plate+": ("a charged plate", lambda s, a, x, y, z, c: _plate(s, a, x, y, z, c, "+"), 16, 120, "rose", 1),
    "plate-": ("a charged plate", lambda s, a, x, y, z, c: _plate(s, a, x, y, z, c, "−"), 16, 120, "sky", 1),
    "person": ("a person as a simple figure, with a colour: groups, sides, classes of people", _person, 30, 60, "brand", 6),
    "leaf": ("a big leaf", _leaf, 58, 50, "good", 1),
    "mountain": ("a mountain", _mountain, 98, 76, "soft", 2),
    "land": ("a country or a piece of land seen from above", _land, 92, 64, "good", 1),
}


_AS_EMOJI = {"money": "💰", "coin": "🪙", "tree": "🌳", "sun": "☀️", "earth": "🌍", "moon": "🌕", "water": "💧", "fire": "🔥", "house": "🏠", "car": "🚗", "book": "📖", "heart": "❤️",
             "cloud": "☁️", "battery": "🔋", "flag": "🚩", "clock": "⏰", "ship": "🚢", "factory": "🏭", "brain": "🧠", "star": "⭐", "electron": "charge-", "proton": "charge+",
             "particle": "dot", "atom": "ball", "molecule": "ball", "box": "block", "arrow": "dot"}


def _colour(v, own: str) -> str:
    return COLOURS.get(str(v or "").lower().strip(), own)


def make(s: Stage, spec: dict, x: float, y: float) -> Actor:
    """The thing itself, not shown yet."""
    what = str(spec.get("is") or "").strip()
    z = {"small": 0.65, "big": 1.55, "huge": 2.1}.get(str(spec.get("size")), 1.0)
    base, _, arg = what.partition(":")
    n = int(spec.get("n") or 1)
    if base in LOOKS:
        _, draw, w, h, own, most = LOOKS[base]
        n = min(max(n, 1), most)
        c = _colour(spec.get("color") or arg, own)
        step = max(w, h if n > 4 else 0) * z * (1.28 if w < 30 else 1.05)
        spots = _cluster(n, step)
        a = Actor(x, y, max(p[0] for p in spots) * 2 + w * z, max(p[1] for p in spots) * 2 + h * z)
        more = {"level": min(max(float(spec["level"]), 0.0), 1.0)} if base in ("tank", "bar") and spec.get("level") is not None else {}
        for dx, dy in spots:
            draw(s, a, x + dx, y + dy, z, c, **more)
        if base in ("dot", "charge+", "charge-") and n > 1:
            for i, (it, _, _) in enumerate(a.parts):
                k = i if base == "dot" else i // 2
                it.sway(x=(1.6, 1.9 + k % 3 * 0.3, k / 7), y=(1.6, 2.2 + k % 4 * 0.25, k / 5))
        return a
    bare = what.replace("\ufe0f", "")
    if bare in _FLAGS:
        a = Actor(x, y, 48 * z, 46 * z)
        _flag(s, a, x, y - 5 * z, z, "", _FLAGS[bare])
        return a
    if re.search("[🇦-🇿]", what):
        raise ValueError("this flag cannot be drawn: take \"person\" or \"land\" with a colour")
    if _PEOPLE.match(what) and n == 1:
        a = Actor(x, y, 34 * z, 66 * z)
        _somebody(s, a, x, y, z, _colour(spec.get("color"), _CLOTHES[sum(map(ord, what)) % len(_CLOTHES)]), what)
        return a
    if base == "card" and arg:  # a symbol, a number, one word: only in films made by hand
        t = arg.replace("_", " ")
        w = max(38 * z, len(t) * 9.4 * z + 20)
        a = Actor(x, y, w, 36 * z)
        c = _colour(spec.get("color"), "brand")
        a.add(s.box(x, y, w, 36 * z, c, 9))
        a.add(s.text(x, y, t, 15 * z, "ink"))
        return a
    if base in ("atom", "molecule") and arg:
        arg = arg.strip().translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))
        n = min(max(n, 1), 6)
        spots = _cluster(n, 44 * z)
        a = Actor(x, y, max(p[0] for p in spots) * 2 + 40 * z, max(p[1] for p in spots) * 2 + 36 * z)
        for dx, dy in spots:
            _formula(s, a, arg, x + dx, y + dy, z * (1.35 if base == "atom" else 1))
        return a
    if _EMOJI.match(what) and not re.search(r"[A-Za-z<>&\u0600-\u06FF]", what) and len(what) <= 8 and not _TOO_NEW.search(what):
        n = min(max(n, 1), 8)
        size = (38 if n == 1 else 27 if n <= 4 else 22) * z
        spots = _cluster(n, size * 1.12)
        a = Actor(x, y, max(p[0] for p in spots) * 2 + size * 1.1, max(p[1] for p in spots) * 2 + size * 1.1)
        for dx, dy in spots:
            a.add(s.text(x + dx, y + dy, what, size, mw=200, **({"flip": True} if spec.get("_flip") else {})))
        return a
    raise ValueError(f"\"is\": {what[:20]!r} is neither one emoji nor one of the drawn things")


# ----------------------------------------------------------------------------- places
def _floor(s, c="line", o=1.0, y=GROUND):
    s.box(W / 2, (y + 236) / 2, W + 20, 236 - y, c, 0, o=o).fade(0, 0.3)


def _cloud(s, x, y, k, d):
    for dx, r in ((-14, 9), (0, 13), (14, 9)):
        s.circle(x + dx * k, y - (3 if dx == 0 else 0), r * k, "soft", o=0.3).fade(d).sway(x=(6, 9, x / 360))


def _stars(s, n=22):
    rnd = random.Random(5)
    for i in range(n):
        s.circle(rnd.uniform(8, 352), rnd.uniform(6, 224), rnd.uniform(0.8, 2), "ink", o=0.5).fade(i * 0.01).sway(s=(0.4, 2 + i % 5 * 0.4, i / 9))


def _street(s):
    rnd = random.Random(2)
    for i in range(7):
        w, h = 44, rnd.choice((58, 74, 92, 66))
        x = 22 + i * 53
        s.box(x, GROUND - h / 2, w, h, "line", 3, o=0.7).fade(0.02 * i, 0.3)
        for r in range(int(h // 24)):
            for k in (-1, 1):
                s.box(x + k * 10, GROUND - h + 15 + r * 20, 8, 9, "sun", 1.5, o=0.22).fade(0.1)
    _floor(s, "soft", 0.35)
    s.path([(0, 213), (360, 213)], "ink", 2.5, dash=1, o=0.45).fade(0.1)


def _home(s):
    _floor(s, "sun", 0.16)
    s.box(300, 62, 62, 62, "sky", 6, o=0.22, c="soft", sw=2).fade(0)
    s.path([(300, 31), (300, 93)], "soft", 2, o=0.7).fade(0)
    s.path([(269, 62), (331, 62)], "soft", 2, o=0.7).fade(0)
    s.path([(0, GROUND), (360, GROUND)], "soft", 2, o=0.6).fade(0)


def _kitchen(s):
    s.box(180, 210, 380, 40, "soft", 0, o=0.32).fade(0)
    s.path([(0, GROUND), (360, GROUND)], "ink", 3, o=0.45).fade(0)
    for x in range(20, 361, 40):
        for y in (20, 60, 100):
            s.box(x, y, 36, 36, "line", 3, o=0.35).fade(0)


def _class(s):
    _floor(s, "line", 0.8)
    s.box(180, 62, 250, 92, "good", 6, o=0.2, c="soft", sw=4).fade(0)


def _field(s):
    if s.sun:
        s.circle(318, 34, 17, "sun", g=2).pop(0.1)
    _cloud(s, 90, 30, 1, 0.1)
    hill = [(360 * i / 24, 160 - 24 * math.sin(math.pi * i / 24 * 1.7 + 0.4)) for i in range(25)]
    s.path([(0, 236), *hill, (360, 236)], None, 0, f="good", close=1, o=0.18).fade(0)
    _floor(s, "good", 0.38)


def _sea(s):
    if s.sun:
        s.circle(312, 32, 15, "sun", g=2).pop(0.1)
    _cloud(s, 84, 30, 1, 0.1)
    s.box(180, 188, 380, 96, "sky", 0, o=0.28).fade(0)
    Item(s, "wave", {"x": 0, "y": 140, "w": 360, "A": 4, "L": 60, "sp": 22, "c": "sky", "sw": 3, "o": 0.9}).fade(0)
    Item(s, "wave", {"x": 0, "y": 158, "w": 360, "A": 3, "L": 48, "sp": -16, "c": "sky", "sw": 2, "o": 0.4}).fade(0)


def _desert(s):
    if s.sun:
        s.circle(312, 34, 17, "sun", g=2).pop(0.1)
    for x, k in ((64, 1.0), (128, 0.66)):
        s.path([(x - 52 * k, 176), (x, 176 - 74 * k), (x + 52 * k, 176)], None, 0, f="sun", close=1, o=0.3).fade(0)
        s.path([(x, 176 - 74 * k), (x + 52 * k, 176), (x + 14 * k, 176)], None, 0, f="night", close=1, o=0.22).fade(0)
    s.path([(0, 236), *[(360 * i / 20, 178 + 7 * math.sin(i * 0.6)) for i in range(21)], (360, 236)], None, 0, f="sun", close=1, o=0.35).fade(0)


def _lab(s):
    s.box(180, 211, 380, 40, "violet", 0, o=0.22).fade(0)
    s.path([(0, GROUND), (360, GROUND)], "ink", 3, o=0.5).fade(0)
    s.path([(20, 48), (126, 48)], "soft", 4, o=0.6).fade(0)
    for i, c in enumerate(("sky", "rose", "good")):
        s.box(42 + i * 28, 35, 12, 20, c, 4, o=0.4).fade(0.1)


def _hall(s):
    """Rulers, courts, old times: columns and arches."""
    _floor(s, "sun", 0.2)
    for x in (22, 98, 262, 338):
        s.box(x, 116, 17, 150, "soft", 3, o=0.35).fade(0)
        s.box(x, 38, 28, 9, "soft", 3, o=0.5).fade(0)
    s.path([(98 + 164 * i / 20, 36 - 24 * math.sin(math.pi * i / 20)) for i in range(21)], "soft", 6, o=0.4).fade(0)


def _map(s):
    s.box(180, 115, 380, 240, "sky", 0, o=0.13).fade(0)
    for i in range(1, 6):
        s.path([(i * 60, 0), (i * 60, 230)], "soft", 1, o=0.2).fade(0)
    for i in range(1, 4):
        s.path([(0, i * 58), (360, i * 58)], "soft", 1, o=0.2).fade(0)


def _inside(s):
    """Seen through a magnifier."""
    s.box(180, 115, 380, 240, "violet", 0, o=0.1).fade(0)
    s.box(180, 115, 350, 220, None, 104, c="soft", sw=5, o=0.7).fade(0)
    for x, y, r in ((40, 40, 5), (322, 60, 7), (300, 196, 4), (56, 188, 6)):
        s.circle(x, y, r, "violet", o=0.25).fade(0.1).sway(y=(5, 4, x / 360))


def _body(s):
    s.box(180, 115, 380, 240, "rose", 0, o=0.13).fade(0)
    s.box(180, 115, 350, 220, None, 104, c="rose", sw=5, o=0.45).fade(0)


def _sky(s):
    _cloud(s, 60, 38, 1.2, 0)
    _cloud(s, 210, 26, 0.9, 0.1)
    _cloud(s, 316, 58, 1.1, 0.2)


PLACES = {"street": _street, "home": _home, "kitchen": _kitchen, "class": _class, "field": _field, "sea": _sea, "desert": _desert, "lab": _lab, "hall": _hall, "map": _map,
          "sky": _sky, "space": _stars, "inside": _inside, "body": _body, "plain": lambda s: None}
_NO_GROUND = {"map", "space", "inside", "body", "sky", "sea", "plain"}


# ----------------------------------------------------------------------------- what things do
class Film:
    def __init__(self, s: Stage):
        self.s, self.on, self.t, self.names, self.lines = s, {}, 0.0, 0, []
        self.ground, self.known, self.exact = False, {}, False

    def get(self, name) -> Actor:
        a = self.on.get(str(name))
        if a is None:
            raise ValueError(f"\"{str(name)[:20]}\" is not on the stage in this shot")
        return a

    def spot(self, at, w: float = 38, h: float = 38, mover: Actor | None = None) -> tuple[float, float]:
        if isinstance(at, str):
            at = ["by", at]
        if isinstance(at, dict):
            at = [at.get("x"), at.get("y")]
        if len(at) == 2 and isinstance(at[0], str) and not re.fullmatch(r"-?\d+(\.\d+)?", at[0]):
            how, b = at[0], self.get(at[1])
            if how == "in":
                return b.x, b.y
            if how == "on":
                return b.x, max(16.0, b.y - b.h / 2 - h / 2 + 4)
            if how == "under":
                return b.x, min(208.0, b.y + b.h / 2 + h / 2)
            left = mover.x < b.x if mover else b.x > 200
            x = b.x + (-1 if left else 1) * (b.w / 2 + w / 2 + 3)
            return min(max(x, 18.0), 342.0), b.y + b.h / 2 - h / 2 if b.h > h else b.y
        x, y = _px(at)
        x = min(max(x, w / 2 + 2), W - w / 2 - 2)
        if self.ground and float(at[1]) >= 4.4:
            return x, GROUND + 8 - h / 2
        return x, min(max(y, h / 2), 214 - h / 2)

    def rides(self, a: Actor, at) -> None:
        for b in self.on.values():
            b.riders = [x for x in b.riders if x is not a]
        if isinstance(at, list) and len(at) == 2 and at[0] in ("on", "in") and self.on.get(str(at[1])) not in (None, a):
            self.on[str(at[1])].riders.append(a)

    def free(self, a_w: float, a_h: float, x: float, y: float) -> float:
        """Nothing is put on top of something else by accident: the nearest free place beside it."""
        def clash(q):
            return any(abs(q - b.x) < (a_w + b.w) / 2 * 0.82 and abs(y - b.y) < (a_h + b.h) / 2 * 0.8 for b in self.on.values())
        for d in (0, *[v * k for k in range(1, 9) for v in (20, -20)]):
            if a_w / 2 <= x + d <= W - a_w / 2 and not clash(x + d):
                return x + d
        return x

    def again(self, name, delay: float) -> None:
        """It was there before the place changed and is needed again: it comes back without being put."""
        name = str(name)
        if name in self.known and name not in self.on and not any(k.startswith(name) for k in self.on):
            spec = self.known[name]
            at = spec.get("at")
            if isinstance(at, str) or (isinstance(at, list) and at and isinstance(at[0], str) and str(at[-1]) not in self.on):
                spec = {**spec, "at": [5, 3]}
            self.put(name, spec, delay, False)
            a = self.on[name]
            a.look, a.colour, a.size = spec.get("is"), spec.get("color"), spec.get("size")

    def put(self, name: str, spec: dict, delay: float, turned: bool) -> None:
        spec = {**spec, "_flip": turned and str(spec.get("is") or "")[:1] in _FACES_LEFT}
        mark = len(self.s.items)
        probe = make(self.s, spec, 0, 0)     # how big is it? drawn once to measure, then thrown away
        del self.s.items[mark:]
        at = spec.get("at") or [5, 3]
        x, y = self.spot(at, probe.w, probe.h)
        if not isinstance(at, str) and not (len(at) == 2 and isinstance(at[0], str) and at[0] in ("in", "on", "under")):
            x = x if self.exact else self.free(probe.w, probe.h, x, y)
        a = make(self.s, spec, x, y)
        if spec.get("from") in ("left", "right", "top", "bottom"):
            dx, dy = {"left": (-x - 40, 0), "right": (W - x + 40, 0), "top": (0, -y - 40), "bottom": (0, 270 - y)}[spec["from"]]
            for it, ox, oy in a.parts:
                it.now["o"] = 0
                it.to(delay, 0.05, o=it.seen)
                it.now.update(x=x + dx + ox, y=y + dy + oy)
                it.to(delay, 0.9, "o", x=x + ox, y=y + oy)
        else:
            a.show(delay)
        self.on[name] = a
        self.rides(a, at)
        if spec.get("name"):
            self.tag(a, spec["name"], delay + 0.35)

    def tag(self, a: Actor, words, delay: float) -> None:
        t = label(words, 22)
        if not t:
            return
        for it, _, _ in a.tag:
            it.hide(delay, 0.2)
        w = min(120, 14 + len(t) * 7.4)
        below = a.y + a.h / 2 + 11 <= 222
        y = a.y + a.h / 2 + 11 if below else a.y - a.h / 2 - 11
        x = min(max(a.x, w / 2 + 3), W - w / 2 - 3)
        back = self.s.box(x, y, w, 18, "panel", 9, o=0.9).fade(delay, 0.3)
        text = self.s.text(x, y, t, 12.5, mw=w - 8).fade(delay, 0.3)
        a.tag = [(back, (x - a.x) / a.k, (y - a.y) / a.k), (text, (x - a.x) / a.k, (y - a.y) / a.k)]

    def clear(self) -> None:
        for it in self.s.items:
            if it.now.get("o", 1) > 0:
                it.hide(0, 0.4)
        self.on, self.lines = {}, []

    def halo(self, a: Actor, col: str, d: float, stay: bool = True) -> None:
        long = max(a.w, a.h) > 2 * min(a.w, a.h)
        ring = self.s.box(a.x, a.y, a.w + 22, a.h + 22, col, 20, o=0.38, g=2) if long else self.s.circle(a.x, a.y, min(76, max(a.w, a.h) * 0.5 + 12), col, o=0.42, g=2)
        if long:
            ring.now["rt"] = getattr(a, "leaning", 0.0)
        a.lights.append(ring)
        i = next((self.s.items.index(it) for it, _, _ in a.parts), 0)
        self.s.items.remove(ring)
        self.s.items.insert(i, ring)
        ring.fade(d, 0.6).pulse(d + 0.6, 2, 1.15)
        if stay:
            a.parts.insert(0, (ring, 0, 0))
        else:
            ring.hide(d + 1.9, 0.4)

    # each: (self, actor, the order, when) -> how long it takes
    def go(self, a, o, d):
        x, y = self.spot(o["to"], a.w, a.h, a)
        self.rides(a, o["to"])
        dur = min(1.7, 0.55 + math.hypot(x - a.x, y - a.y) / 190)
        a.go(d, dur, x, y)
        return dur

    def jump(self, a, o, d):
        x, y = self.spot(o.get("to") or [(a.x - 26) / 30.8, (a.y - 28) / 28.6], a.w, a.h, a)
        top = max(a.h / 2, min(a.y, y) - (46 if o.get("level") is None else 14 + 90 * float(o["level"])))
        for it, ox, oy in a.parts + a.tag:
            it.to(d, 0.9, "l", x=x + ox * a.k).to(d, 0.45, "o", y=top + oy * a.k).to(d + 0.45, 0.45, "", y=y + oy * a.k)
        a.x, a.y = x, y
        return 0.95

    def fall(self, a, o, d):
        x, y = self.spot(o["to"], a.w, a.h, a) if o.get("to") else (a.x, GROUND + 6 - a.h / 2)
        a.go(d, 0.9, x, y, "b")
        return 0.95

    def push(self, a, o, d):
        b = self.get(o.get("what"))
        x, _ = self.spot(o["to"], b.w, b.h, b)
        left = x >= b.x
        near = b.x + (-1 if left else 1) * (b.w + a.w) / 2 * 0.94
        first = 0.0 if abs(near - a.x) < 6 else 0.6
        if first:
            a.go(d, first, near, a.y)
        gap, dur = b.x - a.x, min(2.0, 0.7 + abs(x - b.x) / 130)
        b.go(d + first, dur, x, b.y)
        a.reach(d + first - 0.15 if first else d, 1 if left else -1, dur)
        a.go(d + first, dur, x - gap, a.y)
        return first + dur

    def carry(self, a, o, d):
        b = self.get(o.get("what"))
        first = 0.0
        if math.hypot(a.x - b.x, a.y - b.y) > (a.w + b.w) / 2 + 12:
            nx, ny = self.spot(["by", o["what"]], a.w, a.h, a)
            first = 0.7
            a.go(d, first, nx, ny)
        x, y = self.spot(o["to"], a.w, a.h, a)
        dx, dy = b.x - a.x, b.y - a.y
        a.reach(d + first, 1 if dx > 0 else -1, 1.4)
        dur = min(1.9, 0.6 + math.hypot(x - a.x, y - a.y) / 170)
        a.go(d + first, dur, x, y)
        b.go(d + first, dur, min(max(x + dx, b.w / 2), W - b.w / 2), y + dy)
        return first + dur

    def give(self, a, o, d):
        b, n = self.get(o.get("what")), min(max(int(o.get("n") or 1), 1), 8)
        a.reach(d, 1 if b.x > a.x else -1, 0.5 + n * 0.28)
        for i in range(n):
            bit = make(self.s, {"is": o.get("is") or "dot", "color": o.get("color"), "size": "small" if _EMOJI.match(str(o.get("is") or "")) else None}, a.x, a.y)
            t = d + i * 0.28
            for it, _, _ in bit.parts:
                it.fade(t, 0.12)
            mx, my = (a.x + b.x) / 2, min(a.y, b.y) - 22 - 8 * (i % 3)
            bit.go(t + 0.05, 0.4, mx, max(12, my), "l")
            bit.go(t + 0.45, 0.4, b.x + (i % 3 - 1) * min(9, b.w / 5), b.y + (i % 2) * min(8, b.h / 6), "l")
            bit.hide(t + 0.85, 0.2)
        b.shake(d + 0.9 + (n - 1) * 0.28, 0.3, 2)
        return 1.0 + (n - 1) * 0.28

    def flow(self, a, o, d):
        b = self.get(o.get("what"))
        c = _colour(o.get("color"), "sun")
        x1, y1, x2, y2 = self.edge(a, b)
        mid = ((x1 + x2) / 2, (y1 + y2) / 2 - (18 if abs(x2 - x1) > 60 else 0))
        pts = [((1 - t) ** 2 * x1 + 2 * t * (1 - t) * mid[0] + t * t * x2, (1 - t) ** 2 * y1 + 2 * t * (1 - t) * mid[1] + t * t * y2) for t in (i / 10 for i in range(11))]
        ln = self.s.flow(pts, max(3, min(8, round(math.hypot(x2 - x1, y2 - y1) / 24))), 58, 3.8, c, g=1).fade(d, 0.5)
        self.lines.append((a, b, ln))
        return 1.5

    def stop(self, a, o, d):
        for ring in a.lights:
            ring.hide(d, 0.4)
        a.parts, a.lights = [x for x in a.parts if x[0] not in a.lights], []
        for p, q, ln in self.lines:
            if a in (p, q):
                ln.hide(d, 0.4)
        return 0.4

    @staticmethod
    def edge(a, b, gap: float = 4):
        """Where a line from a to b leaves the one and reaches the other."""
        dx, dy = b.x - a.x, b.y - a.y
        n = math.hypot(dx, dy) or 1

        def out(q):
            return min(q.w / 2 / max(abs(dx / n), 0.01), q.h / 2 / max(abs(dy / n), 0.01)) + gap
        ra, rb = out(a), out(b)
        if ra + rb > n - 14:
            ra = rb = max(0, (n - 14) / 2)
        return a.x + dx / n * ra, a.y + dy / n * ra, b.x - dx / n * rb, b.y - dy / n * rb

    def link(self, a, o, d):
        b = self.get(o.get("what"))
        x1, y1, x2, y2 = self.edge(a, b, 0)
        ln = self.s.path([(x1, y1), (x2, y2)], _colour(o.get("color"), "soft"), 3).draw(d, 0.6)
        self.lines.append((a, b, ln))
        return 0.6

    def arrow(self, a, o, d):
        c = _colour(o.get("color"), "sun")
        if o.get("what"):
            b = self.get(o["what"])
            x1, y1, x2, y2 = self.edge(a, b)
            ln = self.s.path([(0, 0), (x2 - x1, y2 - y1)], c, 5, h=1, g=1, x=x1, y=y1).draw(d, 0.7)
            self.lines.append((a, b, ln))
            return 0.8
        x2, y2 = _px(o["to"])
        n = math.hypot(x2 - a.x, y2 - a.y) or 1
        r = min(a.w / 2 / max(abs((x2 - a.x) / n), 0.01), a.h / 2 / max(abs((y2 - a.y) / n), 0.01)) + 2
        x1, y1 = a.x + (x2 - a.x) / n * r, a.y + (y2 - a.y) / n * r
        if n - r < 16:
            x2, y2 = x1 + (x2 - a.x) / n * 30, y1 + (y2 - a.y) / n * 30
        ln = self.s.path([(0, 0), (x2 - x1, y2 - y1)], c, 5, h=1, g=1, x=x1, y=y1).draw(d, 0.6)
        a.parts.append((ln, (x1 - a.x) / a.k, (y1 - a.y) / a.k))   # it belongs to the thing and moves with it
        return 0.7

    def attract(self, a, o, d):
        b = self.get(o.get("what"))
        dx, dy = b.x - a.x, b.y - a.y
        n = math.hypot(dx, dy) or 1
        side = abs(dx) >= abs(dy)
        gap = ((a.w + b.w) if side else (a.h + b.h)) / 2 + 1
        mx, my = (a.x + b.x) / 2, (a.y + b.y) / 2
        if gap < n:
            a.go(d + 0.1, 0.8, mx - dx / n * gap / 2, my - dy / n * gap / 2)
            b.go(d + 0.1, 0.8, mx + dx / n * gap / 2, my + dy / n * gap / 2)
        return 1.0

    def repel(self, a, o, d):
        b = self.get(o.get("what"))
        dx, dy = b.x - a.x, b.y - a.y
        n = math.hypot(dx, dy) or 1
        for q, way in ((a, -1), (b, 1)):
            q.go(d + 0.1, 0.8, min(max(q.x + way * dx / n * 56, q.w / 2 + 2), W - q.w / 2 - 2), min(max(q.y + way * dy / n * 40, q.h / 2), 214 - q.h / 2), "o")
        return 1.0

    def spark(self, x, y, d, col="sun"):
        for i in range(8):
            t = 2 * math.pi * i / 8
            self.s.path([(x + 9 * math.cos(t), y + 9 * math.sin(t)), (x + 21 * math.cos(t), y + 21 * math.sin(t))], col, 3.5, g=1).draw(d, 0.18, "o").hide(d + 0.3, 0.25)

    def hit(self, a, o, d):
        b = self.get(o.get("what"))
        x1, y1, x2, y2 = self.edge(a, b, 0)
        dx, dy = b.x - a.x, b.y - a.y
        n = math.hypot(dx, dy) or 1
        reach = max(0.0, math.hypot(x2 - x1, y2 - y1))
        a.go(d, 0.4, a.x + dx / n * reach, a.y + dy / n * reach, "l")
        self.spark(x2, y2, d + 0.38)
        b.shake(d + 0.4, 0.5, 5)
        return 1.0

    def split(self, a, o, d):
        n = min(max(int(o.get("n") or 2), 2), 8)
        name = next(k for k, v in self.on.items() if v is a)
        look = o.get("is") or a.look
        a.shake(d, 0.4, 3)
        a.hide(d + 0.4, 0.2)
        self.spark(a.x, a.y, d + 0.4)
        spread = max(44, min(64, a.w * 0.75))
        del self.on[name]
        spots = [((i - (n - 1) / 2) * spread * (1.15 if n == 2 else 1), 0) for i in range(n)] if n <= 4 else [(spread * 1.2 * math.cos(2 * math.pi * i / n), spread * 0.85 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        half = max(x for x, _ in spots) + 16
        cx = min(max(a.x, half), W - half)
        for i, (dx, dy) in enumerate(spots):
            bit = make(self.s, {"is": look, "color": o.get("color") or a.colour, "size": None if o.get("is") and not _EMOJI.match(str(look)) else "small"}, a.x, a.y)
            for it, _, _ in bit.parts:
                it.fade(d + 0.5, 0.15)
            py = min(max(a.y + dy, bit.h / 2), 214 - bit.h / 2)
            bit.go(d + 0.55, 0.7, self.free(bit.w, bit.h, cx + dx, py), py, "o")
            bit.look, bit.colour = look, o.get("color") or a.colour
            self.on[f"{name}{i + 1}"] = bit
        self.on[name] = self.on[f"{name}1"]
        return 1.3

    def join(self, a, o, d):
        b, name = self.get(o.get("what")), str(o.get("what"))
        a.go(d, 0.7, b.x, b.y)
        a.hide(d + 0.6, 0.2)
        self.on = {k: v for k, v in self.on.items() if v is not a}
        if o.get("is"):
            return 0.65 + self.become(b, {**o, "who": name}, d + 0.65)
        if not b.level and max(b.w, b.h) < 90:
            b.scale(d + 0.65, 0.4, b.k * 1.18)
        return 1.1

    def become(self, a, o, d):
        name = next(k for k, v in self.on.items() if v is a)
        new = make(self.s, {"is": o.get("is"), "color": o.get("color"), "n": o.get("n"), "size": o.get("size") or a.size, "level": o.get("level")}, a.x, a.y)
        a.hide(d, 0.3)
        self.spark(a.x, a.y, d + 0.1, "mint")
        new.show(d + 0.25)
        new.look, new.colour, new.size = o.get("is"), o.get("color"), o.get("size") or a.size
        new.x, new.y = a.x, a.y
        self.on = {k: (new if v is a else v) for k, v in self.on.items()}
        self.on[name] = new
        if o.get("name"):
            self.tag(new, o["name"], d + 0.5)
        return 0.9

    def grow(self, a, o, d):
        a.scale(d, 0.8, max(a.k, a.k * min(1.55, 2.6 / a.k, 170 / max(a.w, a.h, 1))))
        return 0.9

    def shrink(self, a, o, d):
        a.scale(d, 0.8, max(a.k * 0.6, 0.3), "")
        return 0.9

    def heat(self, a, o, d):
        self.halo(a, "rose", d)
        a.shake(d + 0.4, 1.0, 2.2)
        return 1.5

    def cool(self, a, o, d):
        self.halo(a, "sky", d)
        return 1.3

    def glow(self, a, o, d):
        self.halo(a, _colour(o.get("color"), "sun"), d)
        return 1.2

    def show(self, a, o, d):
        long = max(a.w, a.h) > 2 * min(a.w, a.h)
        ring = self.s.box(a.x, a.y, a.w + 18, a.h + 18, None, 18, c="sun", sw=3.5, g=1) if long else self.s.circle(a.x, a.y, min(78, max(a.w, a.h) / 2 + 9), None, c="sun", sw=3.5, g=1)
        if long:
            ring.now["rt"] = getattr(a, "leaning", 0.0)
        ring.pop(d).pulse(d + 0.5, 2, 1.1).hide(d + 1.9, 0.3)
        return 1.4

    def quiver(self, a, o, d):
        a.shake(d, 0.9, 3.5)
        return 0.9

    def spin(self, a, o, d):
        a.round(d, 1.6, 360)
        return 1.6

    def turn(self, a, o, d):
        a.round(d, 0.7, min(max(float(90 if o.get("n") is None else o["n"]), -360), 360))
        return 0.8

    def fill(self, a, o, d):
        if not a.level:
            raise ValueError("only a tank or a bar can be filled")
        it, h = a.level
        lv = float(o["level"] if o.get("level") is not None else 1)
        lv = min(max(lv / 100 if lv > 1 else lv, 0.02), 1.0)
        oy = (h / 2 - h * lv / 2)
        it.to(d, 1.2, "", h=h * lv, y=a.y + oy * a.k)
        a.parts = [(p, x, oy if p is it else y) for p, x, y in a.parts]
        return 1.3

    def leave(self, a, o, d):
        if o.get("to"):
            self.go(a, o, d)
            d += 0.6
        a.hide(d, 0.4)
        for p, q, ln in self.lines:
            if a in (p, q):
                ln.hide(d, 0.3)
        self.on = {k: v for k, v in self.on.items() if v is not a}
        return 0.5 + (0.6 if o.get("to") else 0)

    def say_name(self, a, o, d):
        self.tag(a, o.get("is") or o.get("name"), d)
        return 0.5


DOES = {"go": "moves to", "jump": "jumps, to", "fall": "drops down", "push": "pushes `what` to", "carry": "takes `what` along to", "give": "sends n small `is` over to `what`",
        "flow": "a stream (color) runs on and on to `what`", "stop": "its streams stop, its light goes out", "link": "a line to `what`", "arrow": "a thick arrow (color) to `what` or towards `to`: a force, an attack, an effect",
        "attract": "it and `what` move together", "repel": "it and `what` push each other away", "hit": "rams `what`", "split": "falls into n pieces (`is`), called who1, who2...",
        "join": "goes into `what`; together they become `is`", "become": "turns into `is`", "grow": "gets bigger", "shrink": "gets smaller", "heat": "gets hot", "cool": "gets cold",
        "glow": "shines (color)", "show": "a ring says: look here", "shake": "trembles", "spin": "turns round", "turn": "tilts by n degrees", "fill": "tank or bar goes to level (0..1)", "leave": "disappears"}
_CALL = {"shake": "quiver", "name": "say_name"}
# other words a director uses for the same thing
_ALSO = {v: k for k, vs in {"go": "walk move run fly swim drive ride travel enter come follow arrive approach return rise climb float sail march slide flows_to", "jump": "hop leap bounce", "fall": "drop sink land",
                            "push": "shove press", "carry": "take bring pull drag lift hold steal pick buy collect transport", "give": "send throw pay sell release pass emit shoot fire transfer offer",
                            "flow": "stream pour shine_on radiate feed water", "link": "connect tie bond", "arrow": "point force attack affect", "attract": "meet unite", "repel": "separate", "hit": "crash collide strike touch kick break_into fight",
                            "split": "divide break cut explode burst separate_into", "join": "eat drink absorb merge combine mix dissolve", "become": "turn_into change transform melt freeze evaporate", "grow": "expand increase swell enlarge",
                            "shrink": "contract decrease reduce", "heat": "burn warm boil", "cool": "chill", "glow": "shine light highlight celebrate", "show": "look appear point_at watch think ask", "shake": "vibrate tremble shiver sway wave",
                            "spin": "rotate orbit revolve", "turn": "tilt lean", "fill": "level empty rise_to", "leave": "disappear vanish exit go_away hide die remove"}.items() for v in vs.split()}
_NEEDS = {"what": {"push", "carry", "give", "flow", "link", "attract", "repel", "hit", "join"}, "to": {"go", "push", "carry"}, "is": {"become"}}


def film(p: dict, say: list[str]) -> Stage:
    """One caption for every shot."""
    shots = [x for x in p["shots"] if isinstance(x, dict)][: MOST["shots"]]
    if len(shots) < 2:
        raise ValueError("a film has 2 to 6 shots")
    s = Stage(say)
    f, moves, missed = Film(s), 0, []
    f.exact = p.get("exact") is True
    for i, shot in enumerate(shots):
        s.step()
        d = 0.0
        place, zoom = shot.get("place"), shot.get("zoom")
        if zoom and i:
            a = f.get(zoom)
            ring = s.circle(a.x, a.y, 20, None, c="ink", sw=5, g=1).pop(0)
            ring.to(0.45, 0.8, x=180, y=115, r=230).to(0.9, 0.35, o=0)
            for it in s.items:
                if it is not ring and it.now.get("o", 1) > 0:
                    it.hide(0.55, 0.4)
            f.on, f.lines = {}, []
            place, d = place if place in PLACES else "inside", 0.95
        elif place and i:
            f.clear()
            d = 0.4
        if place or i == 0:
            t, s.t = s.t, s.t + d
            s.sun = not any("☀" in str(x) or "🌞" in str(x) for x in shot.get("put", {}).values()) if isinstance(shot.get("put"), dict) else True
            PLACES.get(str(place or "plain"), PLACES["plain"])(s)
            s.t = t
            f.ground = place in PLACES and place not in _NO_GROUND
            d += 0.15
        put = shot.get("put") or {}
        if isinstance(put, list):
            put = {str(x.get("id") or x.get("who") or n): x for n, x in enumerate(put) if isinstance(x, dict)}
        orders = [o for o in shot.get("do") or [] if isinstance(o, dict)][: 14 if f.exact else MOST["do"]]
        for name, spec in list(put.items())[: 10 if f.exact else MOST["put"]]:
            if not isinstance(spec, dict):
                spec = {"is": spec}
            if len(f.on) >= (12 if f.exact else MOST["stage"]):
                raise ValueError("too many things on the stage")
            if str(name) in f.on:             # put again: it goes there
                f.go(f.get(name), {"to": spec.get("at") or [5, 3]}, d)
                continue
            f.known[str(name)] = spec
            if str(spec.get("is")).lower() in _AS_EMOJI:
                spec = {**spec, "is": _AS_EMOJI[str(spec["is"]).lower()]}
            mark = len(s.items)
            try:
                f.put(str(name), spec, d, _to_the_right(str(name), spec, orders + [o for x in shots[i + 1:] if not x.get("place") and not x.get("zoom") for o in x.get("do") or [] if isinstance(o, dict)]))
            except ValueError as exc:         # nobody can draw it: the film goes on without it
                del s.items[mark:]
                f.known.pop(str(name), None)
                missed.append(str(exc))
                continue
            a = f.on[str(name)]
            a.look, a.colour, a.size = spec.get("is"), spec.get("color"), spec.get("size")
            d += 0.22
        d += 0.45 if put else 0.1
        last = 0.0
        for o in orders:
            does = re.sub(r"[ -]+", "_", str(o.get("does") or "").strip().lower())
            does = does if does in DOES or does == "name" else _ALSO.get(does, "")
            fn = _CALL.get(does, does)
            to = o.get("to")
            if not o.get("what"):             # it was said another way
                o = {**o, "what": to if isinstance(to, str) else to[1] if isinstance(to, list) and len(to) == 2 and isinstance(to[0], str) else None}
            if does in ("go", "push", "carry") and not to:
                o = {**o, "to": ["by", o["what"]] if does == "go" and o.get("what") else None}
            if does == "push" and o["what"] and not o["to"]:
                does, fn = "hit", "hit"
            if not does or any(does in verbs and not o.get(need) for need, verbs in _NEEDS.items()):
                missed.append(str(o.get("does"))[:20])
                continue
            for who in (o.get("who"), o.get("what")):
                f.again(who, d)
            at = last if o.get("with") and last else d
            try:
                took = getattr(f, fn)(f.get(o.get("who")), o, at)
            except ValueError as exc:
                missed.append(str(exc))
                continue
            last, d = at, max(d, at + took + 0.12)
            moves += does != "name"
        if not f.on and not f.exact:
            raise ValueError(f"shot {i + 1} shows an empty stage: after a zoom or a new place the things have to be put again")
    if moves < 2 or len(missed) > moves:
        raise ValueError(f"too little happens: things have to do something. Not possible: {', '.join(missed[:4])}" if missed else "nothing happens: things have to do something")
    s.facts = {"missed": missed}
    if len(s.items) > 420:
        raise ValueError("too much on the stage")
    return s


def _to_the_right(name: str, spec: dict, orders: list[dict]) -> bool:
    """Does it set out to the right? Most animals and cars look to the left."""
    at = spec.get("at")
    x = at[0] if isinstance(at, list) and at and isinstance(at[0], (int, float)) else 5
    if spec.get("from") == "left":
        return True
    for o in orders:
        to = o.get("to")
        if name in (str(o.get("who")), str(o.get("what"))) and isinstance(to, list) and to and isinstance(to[0], (int, float)):
            return to[0] > x
    return False


def names(p: dict) -> list[str]:
    """Every word the film writes on the stage."""
    out = []
    for shot in p.get("shots") or []:
        put = shot.get("put") or {}
        out += [str(x["name"]) for x in (put.values() if isinstance(put, dict) else put) if isinstance(x, dict) and x.get("name")]
        for o in shot.get("do") or []:
            if isinstance(o, dict):
                out += [str(v) for v in (o.get("name"), o.get("is") if o.get("does") == "name" else None) if v]
    return out
