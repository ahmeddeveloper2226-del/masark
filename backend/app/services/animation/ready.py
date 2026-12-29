"""Films made by hand, for the ideas that come back in every school year (app/data/films/*.txt).

They are right, they are there at once and they cost nothing; the AI only says which one fits a text, and directs a film of its own when none does.

  # id : the words that point to it, "key; key; key" (Arabic and English; every word of a key is the beginning of a word of the text,
                                             with a full stop behind it the whole word)
  @place thing=look [*n] [big|small|huge] [colour] [.5 = level] ["name in Arabic|in English"] [<side it comes from] x,y | on:id | by:id | in:id | under:id; thing=...
  @zoom id; ...     @ (the picture goes on)
  > who verb [what] [where] [=look] [*n] [colour] [.5] [&: at the same time]; ...
  = Egyptian Arabic, {term|term in English} || English
  ! =id                                      the same shapes as in that film
  ! kind name=value ...                      shapes that explain it by moving (figures.py, app/stage). Its own = lines follow, one for every step; $[180-angle] is worked out.
                                             `angle=65?`: when the text has an angle, that one is shown
A film may have both: "@" is what old apps show, "!" what the others show. A calculated figure without sentences of its own gets those of captions.py.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

from . import captions, film, figures
from .stage import num

_DIR = Path(__file__).resolve().parents[2] / "data" / "films"
_FIELD = {"science": "physics chemistry biology earth", "integrated_science": "physics chemistry biology earth", "physics": "physics", "chemistry": "chemistry physics",
          "biology": "biology earth", "social_studies": "society earth", "history": "society", "geography": "society earth", "philosophy": "mind society", "psychology": "mind",
          "economics": "society", "math": "maths geometry physics", "statistics": "maths geometry", "english": "language", "english_plus": "language", "french": "french", "arabic": "grammar"}  # "teaching" is for the training of teachers (teacher_paths/skill_path.py)
_WORDS = re.compile(r'"[^"]*"|\S+')
_AT = re.compile(r"-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?")
_SIDES = {"<left": "left", "<right": "right", "<top": "top", "<bottom": "bottom"}


def _bits(words: list[str], order: bool) -> dict:
    out: dict = {}
    for w in words:
        if w[0] == '"':
            out["is" if order else "name"] = w.strip('"')
        elif _AT.fullmatch(w):
            out["to" if order else "at"] = [float(v) for v in w.split(",")]
        elif re.fullmatch(r"(on|by|in|under):\w+", w):
            out["to" if order else "at"] = w.split(":")
        elif re.fullmatch(r"\*-?\d+", w):
            out["n"] = int(w[1:])
        elif re.fullmatch(r"[01]|[01]?\.\d+", w):
            out["level"] = float(w)
        elif w in ("small", "big", "huge"):
            out["size"] = w
        elif w in film.COLOURS:
            out["color"] = w
        elif w in _SIDES:
            out["from"] = _SIDES[w]
        elif w == "&":
            out["with"] = True
        elif w.startswith("=") and order:
            out["is"] = w[1:]
        elif order and "what" not in out:
            out["what"] = w
        else:
            raise ValueError(f"not understood: {w}")
    return out


def _value(name: str, v: str) -> tuple[str, object]:
    if v.endswith("?"):
        return name, {"now": float(v[:-1])}
    try:
        spaced = lambda x: x.replace("_", " ") if isinstance(x, str) else [spaced(y) for y in x] if isinstance(x, list) else x  # noqa: E731
        return name, spaced(json.loads(v))
    except ValueError:
        return name, v.replace("_", " ")


def _read(text: str) -> list[dict]:
    films: list[dict] = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        try:
            if not line:
                continue
            if line[0] == "#":
                name, _, keys = line[1:].partition(" : ")
                films.append({"id": name.strip(), "keys": [k.split() for k in keys.split(";") if k.strip()], "shots": [], "say": [], "figure": None})
            elif line[0] == "!":
                kind, *pairs = line[1:].split()
                if kind[0] == "=":
                    films[-1]["figure"] = kind[1:]
                    continue
                assert kind in figures.GEOMETRY or kind in figures.CALCULATED, kind
                films[-1]["figure"] = {"kind": kind, "params": dict(_value(*x.split("=", 1)) for x in pairs), "say": []}
            elif line[0] == "@":
                head, _, rest = line[1:].partition(" ")
                shot: dict = {"put": {}, "do": []}
                if head == "zoom":
                    shot["zoom"], _, rest = rest.partition(";")
                elif head:
                    shot["place"] = head
                    assert head in film.PLACES, head
                for thing in filter(None, map(str.strip, rest.split(";"))):
                    name, _, look = thing.partition("=")
                    words = _WORDS.findall(look)
                    shot["put"][name.strip()] = {"is": words[0], **_bits(words[1:], False)}
                films[-1]["shots"].append(shot)
            elif line[0] == ">":
                for order in filter(None, map(str.strip, line[1:].split(";"))):
                    who, does, *words = _WORDS.findall(order)
                    assert does in film.DOES or does == "name", does
                    films[-1]["shots"][-1]["do"].append({"who": who, "does": does, **_bits(words, True)})
            else:
                assert line[0] == "=" and " || " in line, "no sentence"
                (films[-1]["figure"] or films[-1])["say"].append([x.strip() for x in line[1:].split(" || ")])
        except (AssertionError, ValueError, IndexError) as exc:
            raise ValueError(f"line {n}: {exc!r}") from exc
    return films


@lru_cache
def shelf() -> dict[str, dict]:
    """id -> film, with the shelf ("physics") it stands on."""
    films = {f["id"]: {**f, "shelf": p.stem} for p in sorted(_DIR.glob("*.txt")) for f in _read(p.read_text("utf-8"))}
    return {k: {**f, "figure": films[f["figure"]]["figure"]} if isinstance(f["figure"], str) else f for k, f in films.items()}


def spec(name: str, style: str, deep: bool = False, angle: float | None = None) -> dict:
    """The film in the words of this student. `deep`: for a player of three dimensions."""
    f = shelf()[name]
    say = lambda rows: [en if style == "en" else captions.word(ar, style) for ar, en in rows]  # noqa: E731
    if f["figure"] and (deep or not f["shots"]):
        p, rows = _filled(f["figure"], angle)
        mine = lambda x: x.split("|")[-1 if style == "en" else 0] if isinstance(x, str) else [mine(y) for y in x] if isinstance(x, list) else x  # noqa: E731
        p = {k: mine(v) for k, v in p.items()}
        return {"kind": f["figure"]["kind"], "params": p, "say": say(rows)}
    here = lambda t: t.split("|")[0 if style == "ar_pure" else -1]  # noqa: E731

    def words(x: dict) -> dict:
        return {k: here(v) if k == "name" or (k == "is" and "|" in str(v)) else v for k, v in x.items()}
    shots = [{**s, "put": {k: words(v) for k, v in s["put"].items()}, "do": [words(o) for o in s["do"]]} for s in f["shots"]]
    return {"kind": "film", "params": {"exact": True, "shots": shots}, "say": say(f["say"])}


def _filled(figure: dict, angle: float | None = None) -> tuple[dict, list[list[str]]]:
    """Its numbers (one of them perhaps out of the text), and its sentences with these numbers."""
    p = {k: (angle if angle and k == "angle" else v["now"]) if isinstance(v, dict) else v for k, v in figure["params"].items()}
    names = {**{k: v for k, v in p.items() if isinstance(v, (int, float, list))}, "hypot": math.hypot, "sqrt": math.sqrt, "pi": math.pi}
    put = lambda t: re.sub(r"\$\[(.+?)\](?!\])", lambda m: num(eval(m[1], {"__builtins__": {}}, names)), t)  # noqa: E731, S307  (our own files)
    return p, [[put(x) for x in row] for row in figure["say"]]


def angle_in(name: str, text: str) -> float | None:
    """The angle this text talks about, when the figure can show it."""
    f = shelf()[name]["figure"]
    if not f or not isinstance(f["params"].get("angle"), dict):
        return None
    low, high = figures.ANGLES.get(f["kind"], (35, 145))
    return next((v for v in map(float, re.findall(r"(\d+(?:\.\d+)?)\s*(?:°|\^\\?circ|درجه|درجة|degrees)", text)) if low <= v <= high and v != 90), None)


def candidates(text: str, subject: str, bare, extra: str = "") -> list[tuple[str, int]]:
    """Films whose words stand in this text, the closest first: [(id, how many different keys)]."""
    words = {w for x in bare(text).split() for w in (x, re.sub(r"^[وفبلك]?(?:ال|لل)?(?=...)", "", x), re.sub(r"^ال", "", x))}
    shelves, found = [*_FIELD.get(subject, "").split(), extra], []
    for name, f in shelf().items():
        if f["shelf"] in shelves:
            hits = [k for k in f["keys"] if all((bare(p) in words) if p.endswith(".") else any(w.startswith(q) for w in words) for p in k for q in bare(p).split())]
            if hits:
                found.append((name, len(hits)))
    return sorted(found, key=lambda x: -x[1])[:5]


def others(subject: str, but=(), extra: str = "") -> dict[str, str]:
    """All films for this subject: {id: what it is about}."""
    shelves = [*_FIELD.get(subject, "").split(), extra]
    return {n: next((k for k in map(" ".join, f["keys"]) if k.isascii()), n) for n, f in shelf().items() if f["shelf"] in shelves and n not in but}


def story(name: str) -> str:
    """What is seen and said, for somebody who has to choose."""
    f = shelf()[name]
    rows = _filled(f["figure"])[1] if f["figure"] else f["say"]
    return " ".join(x[-1] for x in rows) or next((" ".join(k) for k in f["keys"] if " ".join(k).isascii()), " ".join(f["keys"][0]))
