"""Animations for chemistry, biology, languages, history and everything told in words."""
from __future__ import annotations

import math
import random
import re
from collections import Counter

from .scenes_maths import _n
from .stage import Item, Stage, label, num

COLS = ("brand", "sun", "violet", "sky", "rose", "good")
_DARK = {"sun", "good", "sky", "mint"}  # light colours: dark words on them


def _on(col: str) -> str:
    return "night" if col in _DARK else "ink"


_EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2190-\u21FF\u2300-\u23FF]")


def _icon(v) -> str:
    """One picture sign, or nothing."""
    t = str(v or "").strip()
    return t[:7] if t and _EMOJI.match(t) and not re.search(r"[\w<>&]", t) else ""


def _named(rows, limit: int, n: int = 26) -> list[tuple[str, str]]:
    """["🌱 seed", ["🌱", "seed"], {"icon": , "name": }] -> [(icon, words)]"""
    out = []
    for x in (rows or [])[:limit]:
        if isinstance(x, dict):
            icon, name = x.get("icon"), x.get("name") or x.get("text")
        elif isinstance(x, list) and len(x) == 2:
            icon, name = x
        else:
            icon, _, name = str(x).partition(" ")
            if not _icon(icon):
                icon, name = "", str(x)
        if label(name):
            out.append((_icon(icon), label(name, n)))
    return out


# ----------------------------------------------------------------------------- chemistry
_EL = ("", "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "Ar", "K", "Ca")
_ATOM_COL = {"H": "ink", "C": "soft", "O": "rose", "N": "sky", "Cl": "good", "Na": "violet", "S": "sun", "Fe": "sun", "Cu": "rose", "Mg": "mint", "Ca": "mint", "K": "violet", "Zn": "sky", "Al": "soft"}


def _z(v) -> int:
    t = str(v or "").strip()
    z = _EL.index(t) if t in _EL[1:] else int(t) if t.isdigit() else 0
    if not 1 <= z <= 20:
        raise ValueError("element not known")
    return z


def _shells(z: int) -> list[int]:
    out = []
    for room in (2, 8, 8, 2):
        if z <= 0:
            break
        out.append(min(z, room))
        z -= room
    return out


def _draw_atom(s: Stage, x, y, z, d=0.0, scale=1.0, col="sun", spin=True):
    """-> (everything of it, the electrons of the last shell)"""
    all_, last = [s.circle(x, y, 17 * scale, "rose", g=1).pop(d), s.text(x, y, _EL[z], 14 * scale).pop(d + 0.1)], []
    for i, n in enumerate(_shells(z)):
        r = (31 + 18 * i) * scale
        all_.append(s.circle(x, y, r, None, c="soft", sw=1.3).fade(d + 0.3 + i * 0.3))
        es = []
        for k in range(n):
            a = 2 * math.pi * k / n + i * 0.5
            es.append(s.circle(x + r * math.cos(a), y + r * math.sin(a), 4.4 * scale, col, g=1).pop(d + 0.4 + i * 0.3 + k * 0.05, 0.3))
        all_ += es
        last = es
    return all_, last


def atom(p: dict, say: list[str]) -> Stage:
    """1 the nucleus and the shells fill up · 2 the last shell, which decides how it reacts"""
    z = _z(p.get("element") or p.get("z"))
    s = Stage(say)
    s.step()
    k = 1 if z <= 18 else 0.88
    _, last = _draw_atom(s, 128, 114, z, 0, k)
    s.text(292, 58, f"{_EL[z]}   {z} p⁺", 19, "rose", mw=120).rise(0.4)
    s.text(292, 90, " , ".join(map(str, _shells(z))), 22, "sun").rise(1.0)
    s.step()
    for e in last:
        e.pulse(0, 3, 1.7)
    s.text(292, 140, f"{len(last)} e⁻", 28, "sun", g=1).pop(0.3)
    return s


def bond(p: dict, say: list[str]) -> Stage:
    """1 the two atoms and their last shells · 2 electrons move over (ionic) or are shared (covalent) · 3 what holds them together"""
    zl, zr = _z(p.get("left")), _z(p.get("right"))
    vl, vr = _shells(zl)[-1], _shells(zr)[-1]
    metal = lambda z: z in (3, 4, 11, 12, 13, 19, 20)  # noqa: E731
    s = Stage(say)
    s.step()
    xs, r = (104, 256), 46

    def one(x, z, n, col, d, skip=0.0):
        body = [s.circle(x, 112, 23, "rose" if col == "sun" else "violet", g=1).pop(d), s.text(x, 112, _EL[z], 17).pop(d + 0.1), s.circle(x, 112, r, None, c="soft", sw=1.5).fade(d + 0.2)]
        es = []
        for k in range(n):
            a = skip + 2 * math.pi * k / 8
            es.append(s.circle(x + r * math.cos(a), 112 + r * math.sin(a), 5.5, col, g=1).pop(d + 0.4 + k * 0.06, 0.3))
        return body, es
    if metal(zl) and not metal(zr) and vr >= 5:
        need = 8 - vr
        if vl != need:
            raise ValueError("needs more than two atoms")
        bl, el = one(xs[0], zl, vl, "sun", 0, 0)
        br, er = one(xs[1], zr, vr, "sky", 0.4, math.pi + math.pi / 4 * (need / 2 + 0.5))
        s.step()
        for i, e in enumerate(el):
            a = math.pi + math.pi / 4 * (i - (need - 1) / 2)
            e.to(0.2 + i * 0.5, 0.45, y=60, x=180).to(0.65 + i * 0.5, 0.5, x=xs[1] + r * math.cos(a), y=112 + r * math.sin(a))
        s.step()
        up = {1: "", 2: "²", 3: "³"}[vl]
        s.text(xs[0], 188, f"{_EL[zl]}{up}⁺", 22, "sun").pop(0)
        s.text(xs[1], 188, f"{_EL[zr]}{up}⁻", 22, "sky").pop(0.3)
        for it in [*bl, ]:
            it.to(0.9, 0.7, "b", x=it.now["x"] + 26)
        for it in [*br, *er, *el]:
            it.to(0.9, 0.7, "b", x=it.now["x"] - 26)
        return s
    if metal(zl) or metal(zr):
        raise ValueError("not this bond")
    need = (2 if zl == 1 else 8) - vl
    if need != (2 if zr == 1 else 8) - vr or not 1 <= need <= 3:
        raise ValueError("needs more than two atoms")

    def ring(x, n, col, side, d):
        rest = n - need
        z = zl if side > 0 else zr
        s_ = [s.circle(x, 112, 23, "rose" if col == "sun" else "violet", g=1).pop(d), s.text(x, 112, _EL[z], 17).pop(d + 0.1), s.circle(x, 112, r, None, c="soft", sw=1.5).fade(d + 0.2)]
        face = 0 if side > 0 else math.pi
        shared = [s.circle(x + side * r, 112 + (i - (need - 1) / 2) * 13, 5.5, col, g=1).pop(d + 0.4, 0.3) for i in range(need)]
        away = [s.circle(x + r * math.cos(a), 112 + r * math.sin(a), 5.5, col, g=1).pop(d + 0.5, 0.3) for a in (face + math.pi * (0.5 + (i + 0.5) / max(rest, 1)) for i in range(rest))]
        return [*s_, *away], shared
    a_, sa = ring(xs[0], vl, "sun", 1, 0)
    b_, sb = ring(xs[1], vr, "sky", -1, 0.4)
    s.step()
    for it in a_:
        it.to(0.2, 0.9, "b", x=it.now["x"] + 36)
    for it in b_:
        it.to(0.2, 0.9, "b", x=it.now["x"] - 36)
    for it in sa:
        it.to(0.2, 0.9, "b", x=172)
    for it in sb:
        it.to(0.2, 0.9, "b", x=188)
    s.step()
    for it in [*sa, *sb]:
        it.pulse(0, 3, 1.4)
    s.text(180, 192, f"{_EL[zl]}{ {1: '−', 2: '=', 3: '≡'}[need]}{_EL[zr]}", 24, "mint", g=1).pop(0.2)
    return s


def _count(formula: str) -> Counter:
    """Ca(OH)2 -> {Ca: 1, O: 2, H: 2}"""
    t = str(formula).translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")).strip()
    t = re.sub(r"\((?:s|l|g|aq)\)$", "", t)
    if not re.fullmatch(r"(?:[A-Z][a-z]?\d*|\([A-Za-z\d]+\)\d*)+", t):
        raise ValueError("not a formula")
    out: Counter = Counter()
    for group, times, el, n in re.findall(r"\(([A-Za-z\d]+)\)(\d*)|([A-Z][a-z]?)(\d*)", t):
        if group:
            for e, k in _count(group).items():
                out[e] += k * int(times or 1)
        else:
            out[el] += int(n or 1)
    return out


def reaction(p: dict, say: list[str]) -> Stage:
    """1 what goes in · 2 the bonds break and the same atoms join in a new way · 3 the atoms are counted: the same on both sides"""
    def side(rows):
        out = []
        for x in rows or []:
            name, n = (x[0], x[1]) if isinstance(x, list) and len(x) == 2 else (x, 1)
            m = re.match(r"^\s*(\d+)\s*(.+)$", str(name))
            out.append((m[2] if m else str(name), int(m[1]) if m else int(_n(n, 1, 12))))
        return out
    left, right = side(p.get("left")), side(p.get("right"))
    if not left or not right:
        raise ValueError("no reaction")

    def atoms(rows):
        total: Counter = Counter()
        for f, n in rows:
            for e, k in _count(f).items():
                total[e] += k * n
        return total
    if atoms(left) != atoms(right):
        raise ValueError("not balanced")
    n_all = sum(atoms(left).values())
    if n_all > 26:
        raise ValueError("too many atoms")
    low = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
    write = lambda rows: " + ".join(f"{n if n > 1 else ''}{f.translate(low)}" for f, n in rows)  # noqa: E731
    r = 12 if n_all <= 14 else 9.5

    def places(rows, x0):
        """Every atom of this side, molecule by molecule -> [(element, x, y)]"""
        mols = [f for f, n in rows for _ in range(n)]
        cols = 1 if len(mols) <= 3 else 2
        out = []
        for i, f in enumerate(mols):
            mx = x0 + (i % cols - (cols - 1) / 2) * 62
            my = 104 + (i // cols - (math.ceil(len(mols) / cols) - 1) / 2) * min(46, 140 / math.ceil(len(mols) / cols))
            els = [e for e, k in _count(f).items() for _ in range(k)]
            mid = max(set(els), key=lambda e: (e not in ("H",) and els.count(e) == 1, e == "C"))
            rest = els[:]
            if len(els) > 2:
                rest.remove(mid)
                out.append((mid, mx, my))
                for j, e in enumerate(rest):
                    a = (0.65, math.pi - 0.65)[j] if els.count("H") == 2 and len(rest) == 2 else 2 * math.pi * j / len(rest)  # water is bent, CO₂ is straight
                    out.append((e, mx + r * 1.35 * math.cos(a), my + r * 1.35 * math.sin(a)))
            else:
                for j, e in enumerate(els):
                    out.append((e, mx + (j - (len(els) - 1) / 2) * r * 1.5, my))
        return out
    s = Stage(say)
    s.step()
    a, b = places(left, 88), places(right, 272)
    s.text(88, 22, write(left), 17, "ink", mw=160).rise(0)
    balls = []
    for i, (e, x, y) in enumerate(a):
        d = 0.2 + i * 0.06
        balls.append((e, s.circle(x, y, r if e != "H" else r * 0.8, _ATOM_COL.get(e, "sky"), g=1).pop(d), s.text(x, y, e, r * 0.95, "night").pop(d)))
    s.step()
    s.arrow(158, 22, 202, 22, "sun", 4).draw(0, 0.5)
    rnd, free = random.Random(7), list(b)
    for e, ball, t in balls:
        j = next(i for i, q in enumerate(free) if q[0] == e)
        _, x, y = free.pop(j)
        mx, my = 180 + rnd.uniform(-34, 34), 108 + rnd.uniform(-52, 52)
        for it in (ball, t):
            it.to(0.2, 0.9, x=mx, y=my).to(1.4, 0.9, "b", x=x, y=y)
    s.text(272, 22, write(right), 17, "sun", mw=160).rise(1.6)
    s.step()
    tot = atoms(left)
    n = len(tot)
    for i, (e, k) in enumerate(tot.items()):
        x = 180 + (i - (n - 1) / 2) * min(110, 330 / n)
        s.text(x, 213, f"{e}: {k} = {k}", 15, "mint", mw=104).pop(i * 0.4)
    return s


_STATES = {"solid": 0, "liquid": 1, "gas": 2}


def particles(p: dict, say: list[str]) -> Stage:
    """1 the particles before · 2 heat goes in (or out) and they change · 3 the particles after"""
    a, b = _STATES[str(p.get("from")).lower()], _STATES[str(p.get("to")).lower()]
    if a == b:
        raise ValueError("nothing changes")
    s = Stage(say)
    s.step()
    s.path([(92, 30), (92, 184), (268, 184), (268, 30)], "soft", 4).draw(0, 0.7)
    g = Item(s, "gas", {"x": 180, "y": 106, "w": 160, "h": 146, "n": 30, "r": 7, "c": "sky", "m": a}).fade(0.4)
    names = ("🧊", "💧", "☁️")
    first = s.text(48, 60, names[a], 34).pop(0.6)
    s.step()
    hot = b > a
    fires = [s.text(130 + i * 50, 208, "🔥" if hot else "❄️", 22).pop(i * 0.15).sway(s=(0.12, 0.8, i / 3)) for i in range(3)]
    g.to(0.6, 2.6, m=b)
    s.step()
    for f in fires:
        f.hide(0, 0.4)
    first.hide(0, 0.3)
    s.text(48, 60, names[a], 24, o=0.5).fade(0.1)
    s.arrow(48, 80, 48, 106, "sun", 3.5).draw(0.2, 0.4)
    s.text(48, 134, names[b], 36).pop(0.5)
    return s


def diffusion(p: dict, say: list[str]) -> Stage:
    """1 many on one side of the wall, few on the other · 2 they pass until both sides are the same"""
    name, icon = label(p.get("name"), 12), _icon(p.get("icon"))
    s = Stage(say)
    s.step()
    s.box(180, 112, 330, 160, None, 20, c="soft", sw=3).fade(0)
    for i in range(9):
        s.box(180, 41 + i * 17.7, 9, 11, "good", 4).pop(0.2 + i * 0.05)
    rnd = random.Random(3)
    dots = []

    def spot(left, i):
        c, r_ = (i % 5), (i // 5)
        x = (32 if left else 206) + c * 30 + rnd.uniform(-7, 7)
        return x, 48 + (r_ % 4) * 40 + rnd.uniform(-9, 9)
    for i in range(20):
        left = i < 17
        x, y = spot(left, i if left else i - 17 + 6)
        dots.append((left, s.circle(x, y, 7.5, "sky", g=1).pop(0.4 + i * 0.04).sway(x=(3, 1.7 + i % 4 * 0.3, i / 20), y=(3, 2.1 + i % 3 * 0.3, i / 13))))
    a = s.text(92, 212, f"{name} 17", 15, "sky").fade(0.8)
    b = s.text(268, 212, f"{name} 3", 15, "sky").fade(0.8)
    if icon:
        s.text(180, 20, icon, 22).pop(0.6)
    s.step()
    for j, i in enumerate((4, 9, 14, 3, 8, 13, 16)):
        x, y = spot(False, [0, 4, 11, 14, 17, 2, 10][j])
        yy = 41 + 17.7 * (round((dots[i][1].now["y"] - 41) / 17.7)) + 8.8
        dots[i][1].to(0.2 + j * 0.4, 0.5, "l", x=180, y=yy).to(0.7 + j * 0.4, 0.6, "o", x=x, y=y)
    for t, x in ((a, 92), (b, 268)):
        t.hide(2.6, 0.3)
        s.text(x, 212, f"{name} 10", 16, "good", g=1).pop(3)
    return s


def cross(p: dict, say: list[str]) -> Stage:
    """1 what each parent can give · 2 the four children · 3 the ratio"""
    m, f = (re.sub(r"\s", "", str(p.get(k) or "")) for k in ("mother", "father"))
    if not (re.fullmatch(r"[A-Za-z]{2}", m) and re.fullmatch(r"[A-Za-z]{2}", f) and len({c.lower() for c in m + f}) == 1):
        raise ValueError("one pair of genes only")
    s = Stage(say)
    s.step()
    X, Y, w = (176, 248), (88, 152), 66
    s.text(212, 18, f"👩 {m}", 16, "rose").pop(0)
    s.text(66, 120, f"👨 {f}", 16, "sky").pop(0.2)
    for i in range(2):
        s.circle(X[i], 44, 14, "rose", g=1).pop(0.4 + i * 0.2)
        s.text(X[i], 44, m[i], 15).pop(0.4 + i * 0.2)
        s.circle(118, Y[i], 14, "sky", g=1).pop(0.8 + i * 0.2)
        s.text(118, Y[i], f[i], 15).pop(0.8 + i * 0.2)
    kids = []
    s.step()
    for r_ in range(2):
        for c in range(2):
            g = "".join(sorted((m[c], f[r_]), key=lambda q: (q.lower(), q.islower())))
            kids.append(g)
            strong = any(q.isupper() for q in g)
            d = (r_ * 2 + c) * 0.6
            s.box(X[c], Y[r_], w, 58, "brand" if strong else "violet", 12).pop(d)
            s.text(X[c], Y[r_], g, 22).pop(d + 0.25)
    s.step()
    strong = sum(any(q.isupper() for q in g) for g in kids)
    s.text(212, 206, " : ".join(f"{n} {g}" for g, n in Counter(kids).items()), 18, "sun", g=1).pop(0)
    s.text(322, 88, f"{strong * 25}%", 22, "mint").pop(0.5)
    if strong < 4:
        s.text(322, 152, f"{100 - strong * 25}%", 22, "violet").pop(0.8)
    return s


def orbit(p: dict, say: list[str]) -> Stage:
    """1 the centre and what goes round it · 2 the nearer one is round first"""
    (ci, cn), *_ = _named([p.get("center")], 1, 14) or [("☀️", "")]
    bodies = _named(p.get("bodies"), 4, 12)
    if not bodies:
        raise ValueError("nothing goes round")
    s = Stage(say)
    s.step()
    cx, cy = 180, 106
    s.circle(cx, cy, 24, "sun", g=2).pop(0)
    s.text(cx, cy, ci or "☀️", 28).pop(0.1)
    rs = [44 + i * (52 / max(1, len(bodies) - 1)) if len(bodies) > 1 else 74 for i in range(len(bodies))]
    things = []
    for i, ((ic, nm), r) in enumerate(zip(bodies, rs)):
        s.path([(cx + r * 1.55 * math.cos(2 * math.pi * k / 48), cy + r * 0.92 * math.sin(2 * math.pi * k / 48)) for k in range(49)], "soft", 1.3, dash=1).draw(0.3 + i * 0.2, 0.8)
        things.append(s.text(cx + r * 1.55, cy, ic or "🪐", 20).pop(0.7 + i * 0.3) if ic else s.circle(cx + r * 1.55, cy, 8, COLS[i], g=1).pop(0.7 + i * 0.3))
        s.text(180 + (i - (len(bodies) - 1) / 2) * min(100, 330 / len(bodies)), 217, f"{ic} {nm}", 12, "ink", mw=min(96, 320 / len(bodies))).fade(0.9 + i * 0.3)
    s.step()
    n = 90
    for i, (it, r) in enumerate(zip(things, rs)):
        turns = 2 * (rs[0] / r) ** 1.5
        for k in range(1, n + 1):
            a = 2 * math.pi * turns * k / n
            it.to((k - 1) * 7 / n, 7 / n, "l", x=cx + r * 1.55 * math.cos(a), y=cy + r * 0.92 * math.sin(a))
    return s


# ----------------------------------------------------------------------------- things told in words
def cycle(p: dict, say: list[str]) -> Stage:
    """one caption for every stage (3 to 6 stages)"""
    rows = _named(p.get("stages"), 6, 20)
    if len(rows) < 3:
        raise ValueError("no cycle")
    s = Stage(say, h=264)
    cx, cy, rx, ry, n = 180, 126, 118, 84, len(rows)
    at = [(cx + rx * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + ry * math.sin(-math.pi / 2 + 2 * math.pi * i / n)) for i in range(n)]
    ring = lambda a, b: [(cx + rx * math.cos(-math.pi / 2 + 2 * math.pi * (a + (b - a) * k / 16) / n), cy + ry * math.sin(-math.pi / 2 + 2 * math.pi * (a + (b - a) * k / 16) / n)) for k in range(17)]  # noqa: E731
    dot = None
    for i, (ic, nm) in enumerate(rows):
        s.step()
        if i == 0:
            s.path(ring(0, n)[0:0] or [p_ for a in range(n) for p_ in ring(a, a + 1)], "line", 7).fade(0)
            dot = s.circle(*at[0], 8, "sun", g=2).pop(0.1)
        else:
            way = ring(i - 1, i)
            s.path(way, "sun", 4).back(1).draw(0, 0.9, "l")
            for k in range(1, 17):
                dot.to((k - 1) * 0.056, 0.056, "l", x=way[k][0], y=way[k][1])
        d = 0.2 if i == 0 else 0.8
        x, y = at[i]
        s.circle(x, y, 23, COLS[i % 6], g=1).pop(d)
        s.text(x, y, ic or str(i + 1), 22 if ic else 18, _on(COLS[i % 6])).pop(d + 0.1)
        s.box(x, y + 33, min(112, 16 + len(nm) * 7), 19, "panel", 9, o=0.88).fade(d + 0.2)
        s.text(x, y + 33, nm, 12.5, mw=104, ml=2).rise(d + 0.2)
    way = ring(n - 1, n)
    s.path(way, "sun", 4).back(1).draw(1.2, 0.9, "l")
    for k in range(1, 17):
        dot.to(1.2 + (k - 1) * 0.056, 0.056, "l", x=way[k][0], y=way[k][1])
    return s


def chain(p: dict, say: list[str]) -> Stage:
    """one caption for every link: what leads to what (2 to 5 links)"""
    rows = _named(p.get("steps"), 5, 44)
    if len(rows) < 2:
        raise ValueError("no chain")
    n, gap = len(rows), 56
    s = Stage(say, h=22 + gap * n)
    for i, (ic, nm) in enumerate(rows):
        s.step()
        y = 34 + i * gap
        if i:
            s.arrow(34, y - gap + 20, 34, y - 20, "sun", 4).draw(0, 0.45)
        s.box(200, y, 282, 40, "line", 13).rise(0.3)
        s.circle(34, y, 18, COLS[i % 6], g=1).pop(0.3)
        s.text(34, y, ic or str(i + 1), 18 if ic else 16, _on(COLS[i % 6])).pop(0.4)
        s.text(200, y, nm, 15, mw=262, ml=2).rise(0.45)
    return s


def timeline(p: dict, say: list[str]) -> Stage:
    """one caption for every date (2 to 5 dates)"""
    rows = [(label(x[0], 12), label(x[1], 34)) for x in p.get("events") or [] if isinstance(x, list) and len(x) == 2 and label(x[1])][:5]
    if len(rows) < 2:
        raise ValueError("no dates")
    n = len(rows)
    s = Stage(say)
    y, X = 116, lambda i: 40 + 280 * i / (n - 1)
    mark = None
    for i, (when, what) in enumerate(rows):
        s.step()
        if i == 0:
            s.path([(16, y), (344, y)], "line", 7).draw(0, 0.6)
            mark = s.circle(X(0), y, 7, "sun", g=2).pop(0.2)
        else:
            s.path([(X(i - 1), y), (X(i), y)], "sun", 5).draw(0, 0.8)
            mark.to(0, 0.8, x=X(i))
        d = 0.3 if i == 0 else 0.8
        up = -1 if i % 2 == 0 else 1
        x = min(max(X(i), 58), 302)
        s.path([(X(i), y), (X(i), y + up * 26)], COLS[i % 6], 3).draw(d, 0.3)
        s.circle(X(i), y, 8, COLS[i % 6]).pop(d)
        s.text(x, y + up * 38, when, 17, COLS[i % 6], g=1).pop(d + 0.1)
        s.text(x, y + up * 70, what, 12, mw=min(116, 560 / n), ml=3).rise(d + 0.2)
    return s


def compare(p: dict, say: list[str]) -> Stage:
    """1 the two of them · then one caption for every difference (2 to 4 rows)"""
    l, r = p.get("left") or {}, p.get("right") or {}  # noqa: E741
    a, b = ([label(x, 40) for x in (q.get("points") or [])][:4] for q in (l, r))
    n = min(len(a), len(b))
    if n < 1 or not label(l.get("name")) or not label(r.get("name")):
        raise ValueError("nothing to compare")
    s = Stage(say, h=74 + 50 * n)
    s.step()
    for x, q, col, dx in ((93, l, "brand", -30), (267, r, "violet", 30)):
        s.box(x, 32, 160, 42, col, 14, g=1).fade(0.1).to(0, 0, x=x + dx).to(0.1, 0.6, "b", x=x)
        ic = _icon(q.get("icon"))
        s.text(x, 32, f"{ic} {label(q['name'], 18)}".strip(), 16, mw=150).fade(0.3)
    for i in range(n):
        s.step()
        y = 84 + i * 50
        s.box(93, y, 160, 42, "line", 11).rise(0)
        s.text(93, y, a[i], 12.5, mw=148, ml=2).rise(0.1)
        s.box(267, y, 160, 42, "line", 11).rise(0.7)
        s.text(267, y, b[i], 12.5, mw=148, ml=2).rise(0.8)
    return s


def tree(p: dict, say: list[str]) -> Stage:
    """1 the main thing · then one caption for every branch (2 to 5 branches)"""
    root, rows = _named([p.get("root")], 1, 26), _named(p.get("branches"), 5, 24)
    if not root or len(rows) < 2:
        raise ValueError("no branches")
    n = len(rows)
    s = Stage(say)
    s.step()
    s.box(180, 40, 196, 44, "brand", 16, g=1).pop(0)
    s.text(180, 40, " ".join(x for x in root[0] if x), 17, mw=184).pop(0.15)
    w = 336 / n
    for i, (ic, nm) in enumerate(rows):
        s.step()
        x = 12 + w * (i + 0.5)
        s.path([(180 + (x - 180) * (3 * (k / 12) ** 2 - 2 * (k / 12) ** 3), 63 + 57 * k / 12) for k in range(13)], COLS[(i + 1) % 6], 3.5).draw(0, 0.6)
        s.circle(x, 144, 24, COLS[(i + 1) % 6], g=1).pop(0.5)
        s.text(x, 144, ic or str(i + 1), 23 if ic else 18, _on(COLS[(i + 1) % 6])).pop(0.6)
        s.text(x, 194, nm, 13, mw=w - 6, ml=3).rise(0.7)
    return s


def sentence(p: dict, say: list[str]) -> Stage:
    """1 the sentence · then one caption for every word (or piece) that gets its name; words stay in the order they are read"""
    rows = [(label(x[0], 16), label(x[1], 22)) for x in p.get("words") or [] if isinstance(x, list) and len(x) == 2 and label(x[0])][:7]
    if len(rows) < 2:
        raise ValueError("no sentence")
    rtl = bool(re.search("[\u0600-\u06FF]", rows[0][0]))
    s = Stage(say)
    s.step()
    size = [max(38, min(110, 20 + len(w) * 9.5)) for w, _ in rows]
    lines: list[list[int]] = [[]]
    for i, w in enumerate(size):
        if lines[-1] and sum(size[j] + 8 for j in lines[-1]) + w > 340:
            lines.append([])
        lines[-1].append(i)
    if len(lines) > 2:
        raise ValueError("sentence too long")
    pos = {}
    for r_, ln in enumerate(lines):
        total = sum(size[j] for j in ln) + 8 * (len(ln) - 1)
        x = 180 + (total / 2 if rtl else -total / 2)
        for j in ln:
            pos[j] = (x - size[j] / 2 if rtl else x + size[j] / 2, (92 if len(lines) == 1 else 56) + r_ * 98)
            x += (size[j] + 8) * (-1 if rtl else 1)
    tiles = []
    for i, (w, _) in enumerate(rows):
        x, y = pos[i]
        tiles.append(s.box(x, y, size[i], 42, "line", 12).pop(i * 0.18))
        s.text(x, y, w, 18, mw=size[i] - 6).pop(i * 0.18 + 0.05)
    k = 0
    for i, (w, tag) in enumerate(rows):
        if not tag:
            continue
        s.step()
        x, y = pos[i]
        col = COLS[k % 6]
        k += 1
        s.box(x, y, size[i], 42, col, 12, g=1).pop(0)
        s.text(x, y, w, 18, _on(col), mw=size[i] - 6).fade(0.05, 0.1)
        s.path([(x, y + 23), (x, y + 32)], col, 3).draw(0.2, 0.2)
        s.text(x, y + 45, tag, 12, col, mw=max(size[i] + 6, 66), ml=2).rise(0.3)
    if not k:
        raise ValueError("no names")
    return s


# ----------------------------------------------------------------------------- how to teach (for teachers' training)
def skill(p: dict, say: list[str]) -> Stage:
    """Drawn by hand, one for each of the six skills. Three captions each."""
    name = p.get("name")
    s = Stage(say)
    s.step()
    if name == "hook":  # a sleepy class wakes up
        heads = [s.text(60 + i * 60, 172, "😴", 32).pop(i * 0.1) for i in range(5)]
        s.text(180, 60, "📖", 38).pop(0.4)
        s.step()
        s.items[-1].hide(0, 0.3)
        s.circle(180, 66, 34, "sun", g=2).pop(0.4).sway(s=(0.07, 1.6, 0))
        s.text(180, 66, "❓", 38).pop(0.5)
        for i in range(8):
            a = 2 * math.pi * i / 8
            s.path([(180 + 46 * math.cos(a), 66 + 46 * math.sin(a)), (180 + 60 * math.cos(a), 66 + 60 * math.sin(a))], "sun", 3.5).draw(0.8, 0.3)
        s.step()
        for i, h in enumerate(heads):
            h.hide(i * 0.15, 0.2)
            s.text(60 + i * 60, 172, ("🤩", "🙋", "😃", "🙋‍♀️", "🤔")[i], 34).pop(0.1 + i * 0.15).sway(y=(3, 1.4, i / 5))
    elif name == "simplify":  # a knot becomes a straight line of small steps
        s.path([(180 + 74 * math.sin(i * 0.11 + 1) * math.cos(i * 0.037), 80 + 50 * math.sin(i * 0.173)) for i in range(150)], "rose", 4).draw(0, 1.8, "l")
        knot, face = s.items[-1], s.text(180, 188, "😵‍💫", 38).pop(0.8)
        s.step()
        knot.hide(0.6, 0.5)
        line = s.path([(40, 80), (320, 80)], "brand", 5).draw(0.4, 1.0)
        for i in range(4):
            x = 60 + i * 80
            s.circle(x, 80, 19, COLS[i], g=1).pop(1.1 + i * 0.25)
            s.text(x, 80, str(i + 1), 17, _on(COLS[i])).pop(1.15 + i * 0.25)
        s.step()
        line.pulse(0, 1, 1.02)
        face.hide(0, 0.3)
        s.text(180, 176, "😌", 44).pop(0.2)
    elif name == "analogy":  # what they know -> what is new
        s.box(88, 104, 130, 112, "sun", 22, o=0.9).pop(0)
        s.text(88, 104, "🚰", 52).pop(0.2)
        s.step()
        s.box(272, 104, 130, 112, "violet", 22).pop(0.1)
        s.text(272, 104, "⚡", 52).pop(0.3)
        s.step()
        s.path([(156 + 48 * i / 16, 62 - 26 * math.sin(math.pi * i / 16)) for i in range(17)], "mint", 5, h=1, g=1).draw(0, 0.8)
        for i, y in enumerate((88, 108, 128)):
            s.path([(156, y), (204, y)], "mint", 3, dash=1).draw(0.7 + i * 0.3, 0.4)
        s.text(180, 196, "💡", 34, g=1).pop(1.7)
    elif name == "story":  # a hero, a problem, the discovery
        s.path([(30 + 300 * i / 40, 136 - 66 * math.sin(math.pi * i / 40)) for i in range(41)], "line", 7).draw(0, 1)
        man = s.text(42, 108, "🧒", 34).pop(0.4)
        s.text(38, 160, "1", 16, "brand").fade(0.5)
        s.step()
        man.to(0, 1.2, x=166, y=48)
        s.text(216, 38, "🌩️", 36).pop(0.9)
        s.text(172, 160, "2", 16, "sun").fade(1)
        s.step()
        man.to(0, 1.2, x=290, y=88)
        s.text(332, 98, "🏆", 34, g=1).pop(1.1)
        s.text(310, 160, "3", 16, "good").fade(1.2)
    elif name == "question":  # ask, wait, see who understood
        s.text(52, 80, "🧑‍🏫", 44).pop(0)
        s.box(132, 50, 78, 44, "brand", 16, g=1).pop(0.4)
        s.text(132, 50, "🤔 ?", 19).pop(0.5)
        kids = [s.text(110 + i * 62, 168, "🧑", 32).pop(0.5 + i * 0.12) for i in range(4)]
        s.step()
        for i in range(3):
            s.circle(214 + i * 24, 50, 7, "sun", g=1).pop(0.2 + i * 0.7)
        s.text(312, 50, "⏳", 30).pop(0.1).sway(rt=(12, 2, 0))
        s.step()
        for i, k in enumerate(kids):
            k.pulse(i * 0.3, 1)
            ok = i != 2
            s.circle(110 + i * 62, 126, 13, "good" if ok else "sun", g=1).pop(0.2 + i * 0.3)
            s.text(110 + i * 62, 126, "✓" if ok else "?", 15, "night").pop(0.25 + i * 0.3)
    elif name == "scaffold":  # stairs, and the help is taken away
        for i in range(4):
            s.box(70 + i * 72, 190 - (22 + i * 32) / 2, 68, 22 + i * 32, COLS[i], 9).pop(i * 0.35)
        climber = s.text(70, 148, "🧗", 30).pop(1.4)
        hand = s.text(38, 118, "🤝", 24).pop(1.7)
        s.step()
        for i in range(1, 3):
            climber.to((i - 1) * 0.9, 0.7, "b", x=70 + i * 72, y=148 - i * 32)
            hand.to((i - 1) * 0.9, 0.7, "b", x=38 + i * 72, y=118 - i * 32)
        s.step()
        hand.hide(0, 0.6)
        climber.to(0.6, 0.8, "b", x=286, y=52)
        s.text(330, 38, "🚩", 30, g=1).pop(1.3)
    else:
        raise ValueError("unknown skill")
    return s
