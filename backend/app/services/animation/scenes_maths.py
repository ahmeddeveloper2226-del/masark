"""Animations for mathematics and physics. Each takes the AI's few numbers and works out everything else itself."""
from __future__ import annotations

import math
from fractions import Fraction

from .maths import read
from .stage import Item, Stage, label, num, pretty


def _n(v, low=-1e6, high=1e6) -> float:
    x = float(str(v).replace("−", "-").split()[0]) if not isinstance(v, (int, float)) or isinstance(v, bool) else float(v)
    if not (low <= x <= high):
        raise ValueError("number out of range")
    return x


def _nice(span: float, n: int = 4) -> float:
    raw = span / n
    p = 10 ** math.floor(math.log10(raw))
    return next(m * p for m in (1, 2, 2.5, 5, 10) if raw <= m * p * 1.0001)


# ----------------------------------------------------------------------------- mathematics
def graph(p: dict, say: list[str]) -> Stage:
    """1 the axes and the curve · 2 a point runs along it · 3 the area under it, or the slope (only when asked for)"""
    var = (label(p.get("x"), 1) or "x")[0]
    f = read(p["f"], var)
    lo, hi = _n(p.get("from", 0)), _n(p.get("to", 5))
    if not 0.01 < hi - lo < 1e4:
        raise ValueError("bad interval")
    xs = [lo + (hi - lo) * i / 60 for i in range(61)]
    ys = []
    for x in xs:
        try:
            ys.append(f(x))
        except ValueError:
            ys.append(None)
    real = [y for y in ys if y is not None]
    if len(real) < 45:
        raise ValueError("the curve has holes")
    top, low = max(*real, 0), min(*real, 0)
    if top == low:
        top += 1
    left, right, up, down = 46, 336, 26, 196
    X = lambda x: left + (x - lo) / (hi - lo) * (right - left)  # noqa: E731
    Y = lambda y: down - (y - low) / (top - low) * (down - up)  # noqa: E731
    s = Stage(say)
    s.step()
    ax, ay = Y(0), X(min(max(0, lo), hi))
    s.arrow(left - 8, ax, right + 12, ax, "soft", 2).draw(0, 0.6)
    s.arrow(ay, down + 8, ay, up - 14, "soft", 2).draw(0.1, 0.6)
    s.text(right + 14, ax + 14, var, 13, "soft").fade(0.4)
    s.text(ay - 14 if ay > left else ay + 16, up - 12, label(p.get("y"), 6) or "y", 13, "soft").fade(0.4)
    for axis, a, b in (("x", lo, hi), ("y", low, top)):
        step = _nice(b - a)
        v = math.ceil(a / step) * step
        while v <= b + 1e-9:
            if abs(v) > 1e-9:
                x, y = (X(v), ax + 13) if axis == "x" else (ay - 15, Y(v))
                s.text(x, y, num(v), 10, "soft", 0, mw=28).fade(0.6)
                s.path([(X(v), ax - 3), (X(v), ax + 3)] if axis == "x" else [(ay - 3, Y(v)), (ay + 3, Y(v))], "soft", 1.5).fade(0.6)
            v += step
    pts = [(X(x), Y(y)) for x, y in zip(xs, ys) if y is not None]
    area = p.get("area")
    fill = None
    if isinstance(area, list) and len(area) == 2:
        a, b = sorted(_n(v) for v in area)
        a, b = max(a, lo), min(b, hi)
        inside = [(X(a), Y(f(a))), *[(X(x), Y(y)) for x, y in zip(xs, ys) if y is not None and a < x < b], (X(b), Y(f(b)))]
        fill = (a, b, inside)
        shade = s.path([(X(a), ax), *inside, (X(b), ax)], None, 0, f="mint", close=1)
        shade.now["o"] = 0
    s.path(pts, "brand", 4, g=1).draw(0.6, 1.4)
    s.text(left + 78 if real[-1] > real[0] else right - 60, up - 8, f"{label(p.get('y'), 6) or 'y'} = {pretty(p['f'])}", 14, "mint", mw=170).fade(1.4)
    s.step()
    dot = s.circle(*pts[0], 7, "sun", g=1).pop()
    for i in range(3, len(pts), 3):
        dot.to(0.5 + (i - 3) / 3 * 0.1, 0.1, "l", x=pts[i][0], y=pts[i][1])
    if fill:
        a, b, inside = fill
        s.step()
        dot.hide()
        shade.to(0.3, 0.8, o=0.42)
        for v in (a, b):
            s.path([(X(v), ax), (X(v), Y(f(v)))], "sun", 2.5, dash=1).draw(0.1, 0.6)
            s.text(X(v), ax + 26 if ax < 185 else ax + 25, num(v), 12, "sun").fade(0.3)
        n = 60
        w = (b - a) / n
        total = sum((f(a + i * w) + f(a + (i + 1) * w)) / 2 * w for i in range(n))
        # Simpson is exact for the polynomials of school
        exact = w / 3 * sum((1 if i in (0, n) else 4 if i % 2 else 2) * f(a + i * w) for i in range(n + 1))
        s.facts = {"area": exact if abs(exact - total) < 1 + abs(total) * 0.05 else total, "below": min(y for y in (f(a + i * w) for i in range(n + 1))) < -1e-9}
        mid = inside[len(inside) // 2]
        s.text(mid[0], (mid[1] + ax) / 2, num(s.facts["area"]), 20, "ink", g=1).pop(0.9)
    elif p.get("tangent") is not None:
        at = _n(p["tangent"], lo, hi)
        h = (hi - lo) * 1e-4
        slope = (f(at + h) - f(at - h)) / (2 * h)
        s.facts = {"slope": slope}
        s.step()
        dot.to(0, 0.6, x=X(at), y=Y(f(at)))
        dx = (hi - lo) * 0.24
        s.path([(X(at - dx), Y(f(at) - slope * dx)), (X(at + dx), Y(f(at) + slope * dx))], "sun", 3.5, g=1).draw(0.6, 0.8)
        s.text(min(max(X(at) - 74 * (1 if slope >= 0 else -1), 100), 290), max(Y(f(at)) - 14, 40), f"slope = {num(slope)}", 15, "sun").pop(1.2)
    return s


def scale(p: dict, say: list[str]) -> Stage:
    """1 the equation as a grocer's scale · 2 the same goes off both pans · 3 both pans are shared out equally"""
    a, b, c = (_n(p.get(k, d), -99, 99) for k, d in (("a", 1), ("b", 0), ("c", 0)))
    if a <= 0 or a > 6 or a != int(a) or b != int(b) or c != int(c) or (b == 0 and a == 1):
        raise ValueError("not for a scale")
    x = (c - b) / a
    v = (label(p.get("x"), 1) or "x")[0]
    s = Stage(say)
    s.step()
    s.path([(180, 74), (180, 196)], "soft", 6).draw(0, 0.5)
    s.box(180, 202, 96, 10, "line", 5).fade(0.1)
    s.circle(180, 72, 9, "sun", g=1).pop(0.3)
    beam = s.path([(-116, 0), (116, 0)], "mint", 5)
    beam.now.update(x=180, y=74)
    beam.d.update(x=180, y=74)
    beam.fade(0.3)
    for cx in (72, 288):
        s.path([(cx - 8, 74), (cx - 50, 134)], "soft", 1.5).fade(0.4)
        s.path([(cx + 8, 74), (cx + 50, 134)], "soft", 1.5).fade(0.4)
        s.path([(cx - 58, 134), (cx - 40, 148), (cx + 40, 148), (cx + 58, 134)], "mint", 4).fade(0.4)
    n = int(a)
    bags = []
    for i in range(n):
        bx = 72 + (i - (n - 1) / 2) * min(26, 92 / n) - (14 if b else 0)
        bags.append((s.box(bx, 119, 23, 27, "violet", 7).pop(0.6 + i * 0.1), s.text(bx, 119, v, 15).pop(0.6 + i * 0.1)))
    sign = "+" if b > 0 else "−"
    extra = [s.circle(72 + 38, 119, 14, "rose" if b < 0 else "sun").pop(1), s.text(72 + 38, 119, num(b), 12, "night").pop(1)] if b else []
    right = [s.circle(288, 117, 18, "sun").pop(1.1), s.text(288, 117, num(c), 14, "night").pop(1.1)]
    head = s.text(180, 28, f"{num(a) if a != 1 else ''}{v}{f' {sign} {num(abs(b))}' if b else ''} = {num(c)}", 21, "ink").rise(0.2)
    ops = []
    if b:
        s.step()
        op = f"− {num(b)}" if b > 0 else f"+ {num(-b)}"
        ops = [s.text(cx, 176, op, 17, "rose" if b > 0 else "good").pop(0.1) for cx in (72, 288)]
        for it in extra:
            it.to(0.7, 0.7, y=50, o=0)
        for i, (box, t) in enumerate(bags):
            for it in (box, t):
                it.to(1.2, 0.5, x=it.now["x"] + 14)
        right[1].hide(0.7, 0.3)
        s.text(288, 117, num(c - b), 14, "night").pop(1.1)
        head.hide(0.8)
        head = s.text(180, 28, f"{num(a) if a != 1 else ''}{v} = {num(c - b)}", 21, "ink").rise(1.2)
    if a != 1:
        s.step()
        for it in ops:
            it.hide(0, 0.3)
        for cx in (72, 288):
            s.text(cx, 176, f"÷ {num(a)}", 17, "violet").pop(0.2)
        for box, t in bags[1:]:
            box.hide(0.8)
            t.hide(0.8)
        for it in bags[0]:
            it.to(1.0, 0.5, x=72)
        for it in s.items:
            if it.d["k"] == "t" and it.d["y"] == 117 and it.now["o"] == 1:
                it.hide(0.8, 0.3)
        s.text(288, 117, num(x), 14, "night").pop(1.2)
        head.hide(0.9)
        head = s.text(180, 28, f"{v} = {num(x)}", 21, "ink").rise(1.3)
    head.pulse(1.9)
    return s


def numberline(p: dict, say: list[str]) -> Stage:
    """1 where we start · then one caption for every jump (at most 4)"""
    at = _n(p.get("start", 0), -100, 100)
    moves = [_n(m, -100, 100) for m in (p.get("moves") or [])][:4]
    if not moves:
        raise ValueError("no jumps")
    stops = [at]
    for m in moves:
        stops.append(stops[-1] + m)
    lo, hi = min(*stops, 0), max(*stops, 0)
    pad = max(1, (hi - lo) * 0.08)
    lo, hi = math.floor(lo - pad), math.ceil(hi + pad)
    X = lambda v: 28 + (v - lo) / (hi - lo) * 304  # noqa: E731
    y = 150
    s = Stage(say)
    s.step()
    s.arrow(14, y, 348, y, "soft", 3).draw(0, 0.8)
    step = max(1, round(_nice(hi - lo, 9)))
    for v in range(math.ceil(lo / step) * step, hi + 1, step):
        s.path([(X(v), y - 5), (X(v), y + 5)], "sun" if v == 0 else "soft", 2.5 if v == 0 else 1.5).fade(0.5)
        s.text(X(v), y + 20, num(v), 11, "sun" if v == 0 else "soft", mw=30).fade(0.5)
    dot = s.circle(X(at), y, 9, "sun", g=1).pop(0.8)
    word = s.text(180, 34, num(at), 24, "ink").rise(0.9)
    for m, a, b in zip(moves, stops, stops[1:]):
        s.step()
        col = "good" if m >= 0 else "rose"
        r = abs(X(b) - X(a)) / 2
        rise = min(62, 18 + r * 0.7)
        arc = [(X(a) + (X(b) - X(a)) * i / 20, y - 10 - math.sin(math.pi * i / 20) * rise) for i in range(21)]
        s.path(arc, col, 3.5, h=1).draw(0.1, 0.9)
        for i in range(1, 21):
            dot.to(0.1 + (i - 1) * 0.045, 0.045, "l", x=arc[i][0], y=arc[i][1])
        dot.to(1.02, 0.12, y=y)
        s.text((X(a) + X(b)) / 2, y - 24 - rise, f"{'+' if m >= 0 else '−'}{num(abs(m))}", 16, col).pop(0.5)
        word.hide(0.6, 0.3)
        word = s.text(180, 34, f"{num(a)} {'+' if m >= 0 else '−'} {num(abs(m))} = {num(b)}", 22, "ink").rise(1)
    return s


def parts(p: dict, say: list[str]) -> Stage:
    """1 one whole cut into equal parts · 2 the parts we take · 3 the fraction as a percentage"""
    total, take = int(_n(p.get("total"), 2, 24)), int(_n(p.get("take"), 0, 24))
    if take > total:
        raise ValueError("more than the whole")
    s = Stage(say)
    s.step()
    cx, cy, r = 112, 116, 76

    def slice_(i, col, grow=0.0):
        a0, a1 = (-math.pi / 2 + 2 * math.pi * k / total for k in (i, i + 1))
        m = (a0 + a1) / 2
        n = max(4, 48 // total)
        pts = [(0, 0), *[(r * math.cos(a0 + (a1 - a0) * j / n), r * math.sin(a0 + (a1 - a0) * j / n)) for j in range(n + 1)]]
        it = s.path(pts, "panel", 3, f=col, close=1)
        it.d.update(x=cx, y=cy)
        it.now.update(x=cx, y=cy)
        return it, m
    for i in range(total):
        slice_(i, "line")[0].pop(0.08 * i * 12 / total)
    s.text(258, 62, f"1 = {total}/{total}", 20, "soft").rise(0.8)
    s.step()
    for i in range(take):
        it, m = slice_(i, "sun")
        d = i * min(0.35, 2.4 / max(take, 1))
        it.fade(d, 0.25).to(d + 0.1, 0.4, "b", x=cx + 7 * math.cos(m), y=cy + 7 * math.sin(m))
    s.text(258, 116, f"{take}/{total}", 38, "sun", g=1).pop(0.6 + min(2.4, take * 0.35))
    s.step()
    f = Fraction(take, total)
    if f.numerator != take and take:
        s.text(258, 154, f"= {f.numerator}/{f.denominator}", 18, "mint").rise(0.1)
    s.box(258, 186, 150, 14, "line", 7).fade(0.2)
    bar = s.box(183, 186, 0.1, 14, "brand", 7, g=1)
    w = 150 * take / total
    bar.fade(0.2).to(0.5, 1.0, w=max(w, 0.1), x=183 + w / 2)
    s.text(258, 208, f"{num(take / total * 100)}%", 16, "mint").pop(1.3)
    return s


def rectangle(p: dict, say: list[str]) -> Stage:
    """1 two brackets are the sides of a rectangle · 2 the four pieces · 3 the pieces added up"""
    a, b, c, d = (int(_n(p.get(k, z), -12, 12)) for k, z in (("a", 1), ("b", 0), ("c", 1), ("d", 0)))
    v = (label(p.get("x"), 1) or "x")[0]
    if not a or not c or not b or not d:
        raise ValueError("needs two brackets")

    def term(k, power):
        if power == 0:
            return num(k)
        return f"{'' if k == 1 else '−' if k == -1 else num(k)}{v}{'²' if power == 2 else ''}"

    def line(*ts):
        out = ""
        for k, pw in ts:
            if k:
                out += (term(k, pw) if not out else f" {'+' if k > 0 else '−'} {term(abs(k), pw)}")
        return out or "0"
    s = Stage(say)
    s.step()
    L, T_, w1, w2, h1, h2 = 62, 62, 122, 72, 76, 46
    s.text(180, 24, f"({line((a, 1), (b, 0))})({line((c, 1), (d, 0))})", 20, "ink").rise(0)
    s.text(L + w1 / 2, T_ - 13, term(a, 1), 15, "sun").pop(0.4)
    s.text(L + w1 + w2 / 2 + 4, T_ - 13, term(b, 0), 15, "sun").pop(0.55)
    s.text(L - 20, T_ + h1 / 2, term(c, 1), 15, "violet").pop(0.7)
    s.text(L - 20, T_ + h1 + h2 / 2 + 4, term(d, 0), 15, "violet").pop(0.85)
    frame = s.path([(L, T_), (L + w1 + w2 + 4, T_), (L + w1 + w2 + 4, T_ + h1 + h2 + 4), (L, T_ + h1 + h2 + 4), (L, T_)], "soft", 2)
    frame.draw(0.5, 1)
    s.step()
    cells = [(L + w1 / 2, T_ + h1 / 2, w1, h1, term(a * c, 2), "brand"), (L + w1 + 4 + w2 / 2, T_ + h1 / 2, w2, h1, term(b * c, 1), "sky"),
             (L + w1 / 2, T_ + h1 + 4 + h2 / 2, w1, h2, term(a * d, 1), "sky"), (L + w1 + 4 + w2 / 2, T_ + h1 + 4 + h2 / 2, w2, h2, term(b * d, 0), "violet")]
    for i, (x, y, w, h, t, col) in enumerate(cells):
        s.box(x, y, w, h, col, 8).pop(i * 0.6)
        s.text(x, y, t, 17, "ink").pop(i * 0.6 + 0.2)
    s.step()
    s.text(300, 92, term(a * c, 2), 17, "mint").rise(0)
    mid = b * c + a * d
    s.text(300, 118, f"{num(b * c)}{v} {'+' if a * d > 0 else '−'} {num(abs(a * d))}{v}", 14, "sky", mw=80).rise(0.3)
    s.text(300, 144, num(b * d), 17, "violet").rise(0.6)
    s.text(180, 212, f"= {line((a * c, 2), (mid, 1), (b * d, 0))}", 20, "sun", g=1).pop(1.2)
    return s


def triangle(p: dict, say: list[str]) -> Stage:
    """1 the right triangle and its sides · 2 the longest side, or the ratio (show: pythagoras, sin, cos, tan)"""
    a, b = _n(p.get("up"), 0.1, 1e4), _n(p.get("across"), 0.1, 1e4)
    show = p.get("show") if p.get("show") in ("sin", "cos", "tan") else "pythagoras"
    c = math.hypot(a, b)
    k = min(130 / a, 170 / b)
    h, w = max(a * k, 34), max(b * k, 40)
    x0, y0 = 34, 190
    A, B, C = (x0, y0), (x0 + w, y0), (x0 + w, y0 - h)
    s = Stage(say)
    s.step()
    s.path([A, B, C], None, 0, f="brand", close=1, o=0.2).fade(0.6)
    e_b = s.path([A, B], "sky", 5).draw(0, 0.6)
    e_a = s.path([B, C], "rose", 5).draw(0.5, 0.6)
    e_c = s.path([A, C], "sun", 5, g=1).draw(1.0, 0.7)
    s.path([(B[0] - 13, y0), (B[0] - 13, y0 - 13), (B[0], y0 - 13)], "soft", 2).fade(1)
    s.text(x0 + w / 2, y0 + 18, num(b), 16, "sky").pop(0.4)
    s.text(B[0] + 20, y0 - h / 2, num(a), 16, "rose").pop(0.9)
    s.step()
    tx = 288
    if show == "pythagoras":
        e_a.pulse(0, 1, 1.04)
        s.text(tx, 54, f"{num(a)}² + {num(b)}²", 17, "ink", mw=130).rise(0.2)
        s.text(tx, 84, f"= {num(a * a)} + {num(b * b)}", 16, "ink", mw=130).rise(0.8)
        s.text(tx, 112, f"= {num(c * c)}", 17, "ink").rise(1.4)
        s.text(tx, 146, f"√{num(c * c)} = {num(c)}", 19, "sun", g=1, mw=130).pop(2)
        s.text((A[0] + C[0]) / 2 - 16, (A[1] + C[1]) / 2 - 12, num(c), 16, "sun").pop(2.4)
    else:
        ang = math.atan2(h, w)
        s.path([(x0 + 30 * math.cos(ang * i / 10), y0 - 30 * math.sin(ang * i / 10)) for i in range(11)], "mint", 3).draw(0, 0.5)
        s.text(x0 + 46 * math.cos(ang / 2), y0 - 46 * math.sin(ang / 2), "θ", 15, "mint").pop(0.3)
        s.text((A[0] + C[0]) / 2 - 16, (A[1] + C[1]) / 2 - 12, num(c), 16, "sun").pop(0.5)
        top, bottom, e1, e2 = {"sin": (a, c, e_a, e_c), "cos": (b, c, e_b, e_c), "tan": (a, b, e_a, e_b)}[show]
        col = {id(e_a): "rose", id(e_b): "sky", id(e_c): "sun"}
        e1.to(1, 0.3, sw=9).to(1.8, 0.3, sw=5)
        e2.to(1.6, 0.3, sw=9).to(2.4, 0.3, sw=5)
        s.text(tx - 30, 92, f"{show} θ =", 18, "mint", mw=90).rise(0.8)
        s.text(tx + 38, 76, num(top), 20, col[id(e1)], mw=60).pop(1)
        s.path([(tx + 14, 92), (tx + 62, 92)], "ink", 2.5).draw(1.3, 0.3)
        s.text(tx + 38, 109, num(bottom), 20, col[id(e2)], mw=60).pop(1.6)
        s.text(tx, 146, f"θ = {num(math.degrees(math.atan2(a, b)))}°", 17, "ink").rise(2.3)
    return s


def machine(p: dict, say: list[str]) -> Stage:
    """1 the machine and its rule · then one caption for every number that goes in (at most 3)"""
    var = (label(p.get("x"), 1) or "x")[0]
    f = read(p["rule"], var)
    ins = [_n(v, -1000, 1000) for v in p.get("inputs") or []][:3]
    if not ins:
        raise ValueError("nothing goes in")
    s = Stage(say)
    s.step()
    s.box(180, 112, 132, 92, "brand", 20, g=1).pop(0)
    for x, sp in ((146, 3.0), (214, -3.0)):
        s.text(x, 142, "⚙️", 20).pop(0.4).sway(rt=(14, 2.4, 0 if sp > 0 else 0.5))
    s.text(180, 100, pretty(p["rule"]), 20, "ink", mw=118).pop(0.3)
    s.path([(12, 112), (112, 112)], "line", 26, cap=0).fade(0.2)
    s.path([(248, 112), (348, 112)], "line", 26, cap=0).fade(0.2)
    for i, v in enumerate(ins):
        s.step()
        y = f(v)
        ball, t = s.circle(24, 112, 16, "sun", g=1).pop(0), s.text(24, 112, num(v), 13, "night", mw=28).pop(0)
        for it in (ball, t):
            it.to(0.6, 0.9, x=130).to(1.4, 0.15, o=0)
        out, t2 = s.circle(236, 112, 17, "mint", g=1), s.text(236, 112, num(y), 13, "night", mw=30)
        for it in (out, t2):
            it.fade(2.1, 0.15).to(2.2, 0.8, x=300 + (i - 1) * 0)
            it.to(3.1, 0.6, x=66 + i * 114, y=196)
        s.text(66 + i * 114, 220, f"{var} = {num(v)}", 11, "soft").fade(3.4)
    return s


def bars(p: dict, say: list[str]) -> Stage:
    """1 the bars grow one after the other · 2 the biggest and the smallest"""
    items = [(label(x[0], 16), _n(x[1], 0, 1e12)) for x in p.get("items") or [] if isinstance(x, list) and len(x) == 2][:5]
    if len(items) < 2 or max(v for _, v in items) <= 0:
        raise ValueError("nothing to compare")
    unit, top = label(p.get("unit"), 8), max(v for _, v in items)
    s = Stage(say)
    s.step()
    gap = 320 / len(items)
    cols = ("brand", "sun", "violet", "sky", "rose")
    s.path([(16, 186), (344, 186)], "soft", 2).draw(0, 0.6)
    all_ = []
    for i, (name, v) in enumerate(items):
        x, h = 20 + gap * (i + 0.5), max(3, 134 * v / top)
        bar = s.box(x, 185, min(46, gap * 0.6), 0.1, cols[i], 7)
        all_.append(bar.to(0.3 + i * 0.45, 0.8, "o", h=h, y=185 - h / 2))
        s.text(x, 172 - h, f"{num(v)}{' ' + unit if unit else ''}", 13, "ink", mw=gap - 4).rise(0.8 + i * 0.45)
        s.text(x, 205, name, 12, "soft", mw=gap - 6, ml=2).fade(0.2 + i * 0.45)
    s.step()
    big = max(range(len(items)), key=lambda i: items[i][1])
    small = min(range(len(items)), key=lambda i: items[i][1])
    all_[big].to(0, 0.3, s=1.08).to(0.4, 0.4, s=1)
    all_[small].to(1, 0.3, s=1.08).to(1.4, 0.4, s=1)
    return s


def equation(p: dict, say: list[str]) -> Stage:
    """one caption for every line of the working (2 to 6 lines)"""
    lines = [label(x, 46) for x in p.get("lines") or [] if label(x)][:6]
    if len(lines) < 2:
        raise ValueError("no working")
    s = Stage(say, h=max(170, 44 + 34 * len(lines)))
    step = 34
    pen = None
    for i, t in enumerate(lines):
        s.step()
        y = 34 + i * step
        last = i == len(lines) - 1
        if pen:
            pen.to(0, 0.5, y=y)
        else:
            pen = s.box(180, y, 336, 31, "line", 10, o=0.9).fade(0)
        s.circle(26, y, 9.5, "sun" if last else "brand").pop(0.2)
        s.text(26, y, str(i + 1), 11, "night").pop(0.2)
        s.text(46, y, t, 18, "sun" if last else "ink", al=-1, mw=290, **({"g": 1} if last else {})).rise(0.35)
    return s


# ----------------------------------------------------------------------------- physics
_THINGS = {"car": "🚗", "ball": "⚽", "person": "🏃", "bus": "🚌", "train": "🚆", "bike": "🚴", "rocket": "🚀"}


def motion(p: dict, say: list[str]) -> Stage:
    """1 the start · 2 it moves: how far it is after every second · 3 the speed at the end and the distance"""
    v0, a, t = _n(p.get("v0", 0), 0, 1e4), _n(p.get("a", 0), -1e3, 1e3), _n(p.get("t", 5), 0.5, 1e3)
    if v0 + a * t < -1e-9 or (v0 == 0 and a <= 0):
        raise ValueError("it would turn back")
    pos = lambda x: v0 * x + a * x * x / 2  # noqa: E731
    D = pos(t)
    X = lambda x: 40 + pos(x) / D * 270  # noqa: E731
    s = Stage(say)
    s.step()
    s.box(180, 152, 336, 26, "line", 8).fade(0)
    s.path([(20, 152), (340, 152)], "soft", 2, dash=1).fade(0.2)
    car = s.text(40, 126, _THINGS.get(p.get("thing"), "🚗"), 32, flip=p.get("thing") != "ball")
    car.pop(0.3)
    speed = s.text(60, 40, f"v = {num(v0)} m/s", 18, "sun", mw=150, al=-1).rise(0.6)
    s.text(300, 40, f"a = {num(a)} m/s²", 14, "soft", mw=110).rise(0.8)
    s.step()
    if a:
        speed.hide(0, 0.4)
    secs = 3.6
    n = 24
    arrow = s.box(40, 92, 0.1, 7, "sun", 3.5, g=1)
    vmax = max(v0, v0 + a * t)
    for i in range(1, n + 1):
        car.to((i - 1) * secs / n, secs / n, "l", x=X(t * i / n))
        w = max(4, (v0 + a * t * i / n) / vmax * 66)
        arrow.to((i - 1) * secs / n, secs / n, "l", w=w, x=min(X(t * i / n) + w / 2, 356 - w / 2))
    marks = min(int(t), 6) if t == int(t) and t <= 6 else 4
    last = -99.0
    for i in range(marks + 1):
        x = t * i / marks
        if X(x) - last < 25:
            continue
        last = X(x)
        s.path([(X(x), 166), (X(x), 176)], "mint", 2.5).fade(x / t * secs, 0.15)
        s.text(X(x), 186, num(pos(x)), 11, "mint", mw=36).pop(x / t * secs, 0.3)
        s.text(X(x), 203, f"{num(x)} s", 9.5, "soft", 0, mw=36).fade(x / t * secs, 0.2)
    s.step()
    if not a:
        speed.hide(0, 0.3)
    s.text(60, 40, f"v = {num(v0 + a * t)} m/s", 18, "sun", mw=150, al=-1).pop(0.2)
    s.arrow(40, 70, 310, 70, "mint", 4).draw(0.5, 0.8)
    s.text(225, 56, f"{num(D)} m", 18, "mint", g=1).pop(1.2)
    return s


def projectile(p: dict, say: list[str]) -> Stage:
    """1 the throw, cut into an across part and an up part · 2 the flight · 3 how high and how far"""
    v, ang, g = _n(p.get("v"), 1, 1000), _n(p.get("angle"), 10, 80), _n(p.get("g", 9.8), 1, 30)
    r = math.radians(ang)
    vx, vy = v * math.cos(r), v * math.sin(r)
    T = 2 * vy / g
    R, Hh = vx * T, vy * vy / 2 / g
    k = min(290 / R, 128 / Hh)
    x0, y0 = 180 - R * k / 2, 184
    P = lambda t: (x0 + vx * t * k, y0 - (vy * t - g * t * t / 2) * k)  # noqa: E731
    s = Stage(say)
    s.step()
    s.box(180, 196, 344, 20, "good", 8, o=0.55).fade(0)
    ball = s.circle(x0, y0, 9, "sun", g=1).pop(0.2)
    L = 56
    parts_ = [s.arrow(x0, y0, x0 + L * math.cos(r), y0 - L * math.sin(r), "sun", 4.5).draw(0.5, 0.6),
              s.arrow(x0, y0, x0 + L * math.cos(r), y0, "sky", 4).draw(1.2, 0.5), s.arrow(x0, y0, x0, y0 - L * math.sin(r), "rose", 4).draw(1.7, 0.5)]
    words = [s.text(x0 + L * math.cos(r) + 30, y0 - L * math.sin(r) - 8, f"{num(v)} m/s", 13, "sun").pop(0.9),
             s.text(x0 + L * math.cos(r) + 34, y0 - 8, num(vx), 13, "sky").pop(1.5), s.text(max(x0 - 2, 22), y0 - L * math.sin(r) - 14, num(vy), 13, "rose").pop(2)]
    s.step()
    for it in parts_ + words:
        it.hide(0, 0.3)
    n = 30
    pts = [P(T * i / n) for i in range(n + 1)]
    s.path(pts, "mint", 2.5, dash=1).draw(0.3, 2.6, "l")
    for i in range(1, n + 1):
        ball.to(0.3 + (i - 1) * 2.6 / n, 2.6 / n, "l", x=pts[i][0], y=pts[i][1])
    s.step()
    top = P(T / 2)
    s.path([(top[0], y0), top], "rose", 2.5, dash=1).draw(0, 0.6)
    s.text(top[0] + 36, (top[1] + y0) / 2, f"{num(Hh)} m", 15, "rose").pop(0.4)
    s.arrow(x0, 214, x0 + R * k, 214, "sky", 3.5).draw(0.8, 0.8)
    s.text(180, 197, f"{num(R)} m", 15, "ink").pop(1.4)
    return s


_WAY = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}


def forces(p: dict, say: list[str]) -> Stage:
    """1 the forces on the thing · 2 what is left when they are put together (the net force), and how it moves"""
    fs = [(x.get("to"), _n(x.get("size"), 0.01, 1e6), label(x.get("name"), 12)) for x in p.get("forces") or [] if isinstance(x, dict) and x.get("to") in _WAY][:4]
    if not fs or len({f[0] for f in fs}) != len(fs):
        raise ValueError("forces unclear")
    m = _n(p["mass"], 0.001, 1e6) if p.get("mass") else None
    big = max(f[1] for f in fs)
    s = Stage(say)
    s.step()
    cx, cy = 180, 112
    s.box(180, 152, 330, 5, "soft", 2).fade(0)
    body = [s.box(cx, cy, 78, 74, "brand", 14, g=1).pop(0.1)]
    if m:
        body.append(s.text(cx, cy, f"{num(m)} kg", 15, "ink", mw=72).pop(0.3))
    cols = ("sun", "rose", "sky", "violet")
    drawn = []
    for i, (to, size, name) in enumerate(fs):
        dx, dy = _WAY[to]
        L = 26 + 52 * size / big if dx else 16 + 26 * size / big
        x, y = cx + dx * 42, cy + dy * 40
        d = 0.7 + i * 0.6
        drawn.append(s.arrow(x, y, x + dx * L, y + dy * L, cols[i], 6).draw(d, 0.6))
        word = f"{name + ' = ' if name else ''}{num(size)} N"
        wide = len(name) * 3.6 + 30  # half of the words
        drawn.append(s.text(x + dx * max(L * 0.62, wide) if dx else x + 62, y - 22 if dx else y + dy * L * 0.7, word, 13, cols[i], mw=112).pop(d + 0.3))
    fx = sum(_WAY[t][0] * v for t, v, _ in fs)
    fy = sum(_WAY[t][1] * v for t, v, _ in fs)
    s.step()
    if abs(fy) > 1e-9 and abs(fx) > 1e-9:
        net = math.hypot(fx, fy)
        s.arrow(cx, cy, cx + fx / net * 92, cy + fy / net * 80, "good", 8, g=1).draw(0.3, 0.7)
    elif abs(fx) + abs(fy) < 1e-9:
        net = 0
    else:
        net = abs(fx + fy)
        if fx:
            for it in body:
                it.to(1.4, 1.8, x=cx + math.copysign(60, fx))
            for it in drawn:
                it.hide(1.1, 0.3)
            way = math.copysign(1, fx)
            s.arrow(cx + way * 104, cy, cx + way * 158, cy, "good", 8, g=1).draw(2.6, 0.6)
        else:
            for it in body:
                it.to(1.4, 1.6, y=cy + math.copysign(26, fy) if fy < 0 else cy)
    s.text(180, 186, f"ΣF = {num(net)} N", 19, "good", g=1).pop(0.4)
    if m:
        s.text(180, 212, f"a = {num(net)}/{num(m)} = {num(net / m)} m/s²", 15, "ink").rise(1)
    return s


def vectors(p: dict, say: list[str]) -> Stage:
    """one caption for every walk · then the last one: the straight line from start to end (the displacement) against the whole way"""
    mv = [(_n(x[0], -1e4, 1e4), _n(x[1], -1e4, 1e4)) for x in p.get("moves") or [] if isinstance(x, list) and len(x) == 2][:4]
    if len(mv) < 2:
        raise ValueError("needs two walks")
    pts = [(0.0, 0.0)]
    for dx, dy in mv:
        pts.append((pts[-1][0] + dx, pts[-1][1] + dy))
    lx, hx, ly, hy = min(q[0] for q in pts), max(q[0] for q in pts), min(q[1] for q in pts), max(q[1] for q in pts)
    k = min(220 / max(hx - lx, 1e-6), 118 / max(hy - ly, 1e-6))
    ox, oy = 180 - (lx + hx) / 2 * k, 112 + (ly + hy) / 2 * k
    P = [(ox + x * k, oy - y * k) for x, y in pts]
    unit = label(p.get("unit"), 4) or "m"
    s = Stage(say)
    man = None
    for i, ((x1, y1), (x2, y2)) in enumerate(zip(P, P[1:])):
        s.step()
        if not man:
            s.circle(*P[0], 7, "good").pop(0)
            man = s.text(P[0][0], P[0][1] - 17, "🚶", 24).pop(0.1)
        s.arrow(x1, y1, x2, y2, "sky", 5).draw(0.5, 1.2)
        man.to(0.5, 1.2, x=x2, y=y2 - 17)
        off = (0, 15) if abs(x2 - x1) >= abs(y2 - y1) else (28, 0)
        s.text((x1 + x2) / 2 + off[0], (y1 + y2) / 2 + off[1], f"{num(math.hypot(*mv[i]))} {unit}", 14, "sky").pop(1)
    s.step()
    way, straight = sum(math.hypot(*q) for q in mv), math.hypot(*pts[-1])
    if straight > 1e-9:
        s.arrow(*P[0], *P[-1], "sun", 6, g=1).draw(0.2, 1)
    s.text(100, 214, f"🚶 {num(way)} {unit}", 17, "sky").pop(0.8)
    s.text(262, 214, f"➡️ {num(straight)} {unit}", 17, "sun", g=1).pop(1.2)
    return s


def wave(p: dict, say: list[str]) -> Stage:
    """1 the wave travels · 2 one wavelength and the amplitude · 3 speed = frequency × wavelength (only when both are given)"""
    lam, amp = _n(p.get("wavelength", 2), 1e-12, 1e9), _n(p.get("amplitude", 1), 1e-12, 1e9)
    f = _n(p["frequency"], 1e-9, 1e20) if p.get("frequency") else None
    s = Stage(say)
    s.step()
    s.path([(14, 108), (346, 108)], "soft", 1.5, dash=1).fade(0)
    Item(s, "wave", {"x": 14, "y": 108, "w": 332, "A": 44, "L": 132, "sp": 52, "c": "brand", "sw": 5, "g": 1}).fade(0.2, 0.8)
    s.step()
    s.arrow(80, 176, 212, 176, "sun", 3.5).draw(0.2, 0.7)
    s.text(146, 193, f"λ = {num(lam)} m", 15, "sun").pop(0.7)
    s.arrow(330, 108, 330, 64, "rose", 3.5).draw(1.2, 0.6)
    s.text(300, 42, f"A = {num(amp)} m", 15, "rose").pop(1.6)
    if f:
        s.step()
        s.text(180, 216, f"v = {num(f)} × {num(lam)} = {num(f * lam)} m/s", 16, "mint", g=1).pop(0.3)
    return s


def circuit(p: dict, say: list[str]) -> Stage:
    """1 the battery and the lamps · 2 the current flows · 3 the total resistance and the current"""
    V = _n(p.get("volts"), 0.01, 1e5)
    rs = [_n(r, 0.01, 1e7) for r in p.get("resistors") or []][:3]
    if not rs:
        raise ValueError("no resistor")
    par = p.get("link") == "parallel" and len(rs) > 1
    R = 1 / sum(1 / r for r in rs) if par else sum(rs)
    I = V / R  # noqa: E741
    s = Stage(say)
    s.step()
    L, Rr, T_, B = 52, 308, 44, 168
    n = len(rs)

    def lamp(x, y, r, d):
        s.circle(x, y, 17, "panel", c="soft", sw=2).pop(d)
        halo = s.circle(x, y, 16, "sun", g=2)
        halo.now["o"] = 0
        s.text(x, y - 1, "💡", 20).pop(d)
        s.text(x, y - 27, f"{num(r)} Ω", 13, "sky").pop(d + 0.2)
        return halo
    halos, wires = [], []
    if par:
        ys = [T_ + (B - T_) * (i + 0.25) / n for i in range(n)] if n == 3 else [70, 128]
        wires = [[(L, B - 6), (L, y), (Rr, y), (Rr, B + 10), (L, B + 10), (L, B - 6)] for y in ys]
    else:
        wires = [[(L, B + 10), (L, T_ + 18), (Rr, T_ + 18), (Rr, B + 10), (L, B + 10)]]
    for w in wires:
        s.path(w, "soft", 3.5).draw(0, 1.2)
    s.box(180, B + 10, 62, 28, "brand", 8, g=1).pop(0.4)
    s.box(215, B + 10, 6, 13, "sun", 2).pop(0.4)
    s.text(180, B + 10, f"{num(V)} V", 15, "ink").pop(0.6)
    for i, r in enumerate(rs):
        halos.append(lamp(180, wires[i][1][1], r, 0.8 + i * 0.3) if par else lamp(L + (Rr - L) * (i + 1) / (n + 1), T_ + 18, r, 0.8 + i * 0.3))
    s.step()
    for w, r in zip(wires, rs if par else [R]):
        share = (V / r) / I if par else 1
        s.flow(w, max(5, round(16 * share)), 30 + 42 * share).back(len(wires)).fade(0.1)
    for h, r in zip(halos, rs):
        glow = (V / r if par else r) / max((V / q if par else q) for q in rs)
        h.to(0.4, 0.7, o=0.28 + 0.4 * glow)
    s.step()
    if n > 1:
        s.text(180, 112 if not par else 214, f"R = {num(R)} Ω", 16, "sky").rise(0.1)
        s.text(180 if not par else 294, 138 if not par else 214, f"I = {num(I)} A", 18, "sun", g=1).pop(0.7)
        s.items[-2].to(0, 0, x=180 if not par else 82)
    else:
        s.text(180, 122, f"I = {num(V)}/{num(R)} = {num(I)} A", 19, "sun", g=1).pop(0.3)
    return s


def lens(p: dict, say: list[str]) -> Stage:
    """1 the lens and the object · 2 the rays · 3 the image: where it is and how big"""
    f, u = _n(p.get("f"), 0.1, 1e4), _n(p.get("u"), 0.1, 1e5)
    convex = p.get("type") != "concave"
    F = f if convex else -f
    if abs(u - F) < 1e-6 * f:
        raise ValueError("no image")
    v = 1 / (1 / F - 1 / u)
    mag = -v / u
    far = max(u, abs(v), f * 1.2)
    k = 156 / far
    h = min(46, 80 / max(abs(mag), 1))
    cx, cy = 180, 108
    s = Stage(say)
    s.step()
    s.path([(10, cy), (350, cy)], "soft", 1.5, dash=1).fade(0)
    bulge = 11 if convex else -7
    side = [(cx + bulge * (1 - ((i - 10) / 10) ** 2) + (0 if convex else 11), cy - 84 + 168 * i / 20) for i in range(21)]
    s.path([*side, *[(2 * cx - x, y) for x, y in reversed(side)]], "sky", 2, f="sky", close=1, o=0.5).fade(0.2)
    for z in (-1, 1):
        s.circle(cx + z * f * k, cy, 3.5, "sun").pop(0.5)
        s.text(cx + z * f * k, cy + 15, "F", 12, "sun").pop(0.5)
    ox = cx - u * k
    s.arrow(ox, cy, ox, cy - h, "good", 6).draw(0.8, 0.6)
    s.step()
    ix, iy = cx + v * k, cy - h * mag
    out = lambda y0, slope: (356, y0 + slope * (356 - cx))  # noqa: E731
    for i, y0 in enumerate((cy - h, cy)):  # the parallel ray, and the one through the middle
        slope = (iy - y0) / (ix - cx)
        s.path([(ox, cy - h), (cx, y0), out(y0, slope)], ("sun", "rose")[i], 2.5).draw(0.2 + i * 1.0, 1.2, "l")
        if v < 0:
            s.path([(cx, y0), (ix, iy)], ("sun", "rose")[i], 1.5, dash=1).draw(2.6, 0.6)
    s.step()
    s.arrow(ix, cy, ix, iy, "violet", 6, g=1).draw(0.1, 0.7)
    s.text(120, 212, f"v = {num(v)} cm", 16, "violet").pop(0.7)
    s.text(250, 212, f"× {num(abs(mag))}", 16, "ink").pop(1)
    return s
