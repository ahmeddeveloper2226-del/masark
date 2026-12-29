"""The third dimension: what the player in app/stage (JavaScript) needs to show a scene.

A film goes there as it was written. Figures of geometry take the few parameters in the film files ("!" lines, see ready.py). The
scenes that calculate do so here, so that the numbers in the picture and in the sentences are the same; the player only draws.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .maths import read
from .scenes_maths import _THINGS, _n, _nice
from .scenes_world import _EL, _count, _icon, _named, _shells, _z
from .stage import label, num, pretty

GEOMETRY = {"parallel", "together", "opposite", "triangle_sum", "exterior", "isosceles", "congruent", "similar", "pythagoras", "trig", "centre", "cyclic", "tangent", "chord",
            "circumference", "area_rect", "area_parallelogram", "area_triangle", "area_trapezium", "area_circle", "volume_box", "volume_cylinder", "pour", "net", "polygon",
            "parallelogram", "transform", "points", "squares", "fractions", "lines", "quadratic", "interval", "powers", "root", "quarter", "matrix", "unitcircle", "sine_rule", "cosine_rule",
            "limit", "data", "boxdiagonal", "normal", "ray", "layers", "enzyme", "venn", "radian"}
ANGLES = {"parallel": (35, 145), "opposite": (25, 155), "isosceles": (35, 75), "centre": (20, 75), "parallelogram": (45, 80)}
_NEUTRONS = (0, 0, 2, 4, 5, 6, 6, 7, 8, 10, 10, 12, 12, 14, 14, 16, 16, 18, 22, 20, 20)
_LOW = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _ticks(a: float, b: float) -> list[float]:
    step = _nice(b - a)
    return [round(i * step, 6) for i in range(math.ceil(a / step - 1e-9), math.floor(b / step + 1e-9) + 1) if i]


def _graph(p, facts):
    var = (label(p.get("x"), 1) or "x")[0]
    f, lo, hi = read(p["f"], var), _n(p.get("from", 0)), _n(p.get("to", 5))
    pts = []
    for i in range(61):
        x = lo + (hi - lo) * i / 60
        try:
            pts.append([round(x, 5), round(f(x), 5)])
        except ValueError:
            pts.append([round(x, 5), None])
    ys = [y for _, y in pts if y is not None]
    low, top = min(*ys, 0), max(*ys, 0)
    top = top if top > low else low + 1
    y = label(p.get("y"), 6) or "y"
    out = {"pts": pts, "box": [lo, hi, low, top], "xt": _ticks(lo, hi), "yt": _ticks(low, top), "x": var, "y": y, "label": f"{y} = {pretty(p['f'])}"}
    if "area" in facts:
        a, b = sorted(_n(v) for v in p["area"])
        out["area"] = {"a": max(a, lo), "b": min(b, hi), "value": facts["area"]}
    elif "slope" in facts:
        at = _n(p["tangent"])
        out["tangent"] = {"x": at, "y": f(at), "slope": facts["slope"]}
    return out


def _scale(p, _):
    return {"a": int(_n(p.get("a", 1))), "b": int(_n(p.get("b", 0))), "c": int(_n(p.get("c", 0))), "x": (label(p.get("x"), 1) or "x")[0]}


def _numberline(p, _):
    stops = [_n(p.get("start", 0))]
    for m in [_n(m) for m in p["moves"]][:4]:
        stops.append(stops[-1] + m)
    lo, hi = min(*stops, 0), max(*stops, 0)
    pad = max(1, (hi - lo) * 0.08)
    lo, hi = math.floor(lo - pad), math.ceil(hi + pad)
    return {"stops": stops, "lo": lo, "hi": hi, "tick": max(1, round(_nice(hi - lo, 9)))}


def _parts(p, _):
    return {"total": int(_n(p["total"])), "take": int(_n(p["take"]))}


def _rectangle(p, _):
    a, b, c, d = (int(_n(p.get(k, z))) for k, z in (("a", 1), ("b", 0), ("c", 1), ("d", 0)))
    v = (label(p.get("x"), 1) or "x")[0]

    def term(k, power):
        return num(k) if not power else f"{'' if k == 1 else '−' if k == -1 else num(k)}{v}{'²' if power == 2 else ''}"

    def line(*ts):
        out = ""
        for k, pw in ts:
            if k:
                out += term(k, pw) if not out else f" {'+' if k > 0 else '−'} {term(abs(k), pw)}"
        return out or "0"
    first, second = (a, 1), (b, 0)
    return {"t": [term(a * c, 2), term(b * c, 1), term(a * d, 1), term(b * d, 0)],
            "sides": {"title": f"({line(first, second)})({line((c, 1), (d, 0))})", "top": [term(*first), term(*second)], "left": [term(c, 1), term(d, 0)],
                      "mid": f"{line((b * c, 1), (a * d, 1))} = {line((b * c + a * d, 1))}", "sum": f"= {line((a * c, 2), (b * c + a * d, 1), (b * d, 0))}"}}


def _triangle(p, _):
    return {"up": _n(p["up"]), "across": _n(p["across"]), "show": p.get("show") if p.get("show") in ("sin", "cos", "tan") else "pythagoras"}


def _machine(p, _):
    var = (label(p.get("x"), 1) or "x")[0]
    f = read(p["rule"], var)
    return {"rule": pretty(p["rule"]), "pairs": [[v, round(f(v), 3)] for v in [_n(x) for x in p["inputs"]][:3]]}


def _bars(p, _):
    return {"items": [[label(x[0], 16), _n(x[1])] for x in p["items"] if isinstance(x, list) and len(x) == 2][:5], "unit": label(p.get("unit"), 8)}


def _motion(p, _):
    v0, a, t = _n(p.get("v0", 0)), _n(p.get("a", 0)), _n(p.get("t", 5))
    return {"v0": v0, "a": a, "t": t, "D": v0 * t + a * t * t / 2, "thing": p.get("thing") if p.get("thing") in _THINGS else "car"}


def _projectile(p, _):
    v, r, g = _n(p["v"]), math.radians(_n(p["angle"])), _n(p.get("g", 9.8))
    vx, vy = v * math.cos(r), v * math.sin(r)
    return {"v": v, "vx": vx, "vy": vy, "g": g, "T": 2 * vy / g, "R": vx * 2 * vy / g, "H": vy * vy / 2 / g}


def _forces(p, _):
    fs = [{"to": x["to"], "size": _n(x["size"]), "name": label(x.get("name"), 12)} for x in p["forces"] if isinstance(x, dict) and x.get("to") in ("right", "left", "up", "down")][:4]
    return {"forces": fs, "mass": _n(p["mass"]) if p.get("mass") else None}


def _vectors(p, _):
    return {"moves": [[_n(x[0]), _n(x[1])] for x in p["moves"] if isinstance(x, list) and len(x) == 2][:4], "unit": label(p.get("unit"), 4) or "m"}


def _wave(p, _):
    return {"wavelength": _n(p.get("wavelength", 2)), "amplitude": _n(p.get("amplitude", 1)), "frequency": _n(p["frequency"]) if p.get("frequency") else None}


def _circuit(p, _):
    volts, rs = _n(p["volts"]), [_n(r) for r in p["resistors"]][:3]
    par = p.get("link") == "parallel" and len(rs) > 1
    total = 1 / sum(1 / r for r in rs) if par else sum(rs)
    return {"volts": volts, "rs": rs, "par": par, "R": total, "I": volts / total}


def _lens(p, _):
    f, u, convex = _n(p["f"]), _n(p["u"]), p.get("type") != "concave"
    v = 1 / (1 / (f if convex else -f) - 1 / u)
    return {"f": f, "u": u, "v": v, "mag": -v / u, "convex": convex}


def _atom(p, _):
    z = _z(p.get("element") or p.get("z"))
    return {"z": z, "el": _EL[z], "shells": _shells(z), "neutrons": _NEUTRONS[z]}


def _bond(p, _):
    a, b = _z(p["left"]), _z(p["right"])
    va, vb, ionic = _shells(a)[-1], _shells(b)[-1], a in (3, 4, 11, 12, 13, 19, 20)
    return {"l": _EL[a], "r": _EL[b], "vl": va, "vr": vb, "ionic": ionic, "need": 8 - vb if ionic else (2 if a == 1 else 8) - va}


def _reaction(p, _):
    def side(rows):
        out = []
        for x in rows:
            name, n = (x[0], x[1]) if isinstance(x, list) and len(x) == 2 else (x, 1)
            m = re.match(r"^\s*(\d+)\s*(.+)$", str(name))
            out.append([m[2] if m else str(name), int(m[1]) if m else int(_n(n))])
        return out
    left, right = side(p["left"]), side(p["right"])
    write = lambda rows: " + ".join(f"{n if n > 1 else ''}{f.translate(_LOW)}" for f, n in rows)  # noqa: E731
    total: Counter = Counter()
    for f, n in left:
        for e, k in _count(f).items():
            total[e] += k * n
    return {"left": left, "right": right, "lt": write(left), "rt": write(right), "count": dict(total)}


def _particles(p, _):
    at = {"solid": 0, "liquid": 1, "gas": 2}
    return {"from": at[str(p["from"]).lower()], "to": at[str(p["to"]).lower()]}


def _diffusion(p, _):
    return {"name": label(p.get("name"), 12), "icon": _icon(p.get("icon"))}


def _cross(p, _):
    m, f = (re.sub(r"\s", "", str(p[k])) for k in ("mother", "father"))
    kids = ["".join(sorted((m[c], f[r]), key=lambda q: (q.lower(), q.islower()))) for r in range(2) for c in range(2)]
    return {"mother": m, "father": f, "kids": kids, "ratio": " : ".join(f"{n} {g}" for g, n in Counter(kids).items())}


def _sentence(p, _):
    return {"words": [[label(x[0], 16), label(x[1], 22)] for x in p["words"] if isinstance(x, list) and len(x) == 2 and label(x[0])][:7]}


def _orbit(p, _):
    centre = (_named([p.get("center")], 1, 14) or [("☀️", "")])[0]
    return {"center": list(centre), "bodies": [list(b) for b in _named(p.get("bodies"), 4, 12)]}


CALCULATED = {k[1:]: f for k, f in globals().items() if k in (
    "_graph", "_scale", "_numberline", "_parts", "_rectangle", "_triangle", "_machine", "_bars", "_motion", "_projectile", "_forces", "_vectors", "_wave", "_circuit", "_lens", "_atom",
    "_bond", "_reaction", "_particles", "_diffusion", "_cross", "_orbit", "_sentence")}
_SIDES = {"en": ("opposite", "adjacent", "hypotenuse"), "ar": ("opposite", "adjacent", "hypotenuse"), "ar_pure": ("المقابل", "المجاور", "الوتر")}


def program(kind: str, params: dict, facts: dict, say: list[str], style: str) -> dict | None:
    """What is sent to a player that knows three dimensions, or None when this scene has only a flat one."""
    if kind == "film":
        return {"v": 3, "kind": "film", "params": {"shots": params["shots"]}, "say": say, "style": style}
    if kind in CALCULATED:
        params = CALCULATED[kind](params, facts)
        if kind == "triangle":
            kind = "pythagoras" if params["show"] == "pythagoras" else "trig"
        if kind == "motion":
            params["each"] = "every second" if style == "en" else "كل ثانية"
    elif kind not in GEOMETRY:
        return None
    if kind == "trig":
        params = {**params, "words": dict(zip(("opposite", "adjacent", "hypotenuse"), _SIDES.get(style, _SIDES["ar"])))}
    return {"v": 3, "kind": kind, "params": {**params, "style": style}, "say": say, "style": style}
