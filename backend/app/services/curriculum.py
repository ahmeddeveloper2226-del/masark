"""
The topic tree every academic result is attached to (data: app/data/curriculum.txt).

A topic id is "subject.unit.topic", e.g. "math.algebra.quadratics". One tree serves the Egyptian
curriculum and IGCSE; `find_by_code` maps an outside syllabus reference ("0625:4.2") to our topics,
which is how Sahahly's IGCSE results will land on the same topics as everything else.

The lessons of the school books (books.py) are topics too. Wherever the school year is known (`grade`: "secondary:year_3"), a subject
with a book has exactly the lessons of that book; the general tree is for everything else, and its topics stay valid everywhere.

Students and teachers are never blocked by a missing topic:
  * custom topics        "x.<subject>.<hash>"  (kept per student, users/{uid}/custom_topics)
  * a lecture's own id   "lec.<lecture id>"    (used until the lecture is given a topic)
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path

from app.data import arabic_facts
from app.services import books
from app.services.docstore import now_utc, store

_FILE = Path(__file__).resolve().parent.parent / "data" / "curriculum.txt"
MAX_TOPICS_PER_LECTURE = 5


@lru_cache(maxsize=1)
def _tree() -> dict[str, dict]:
    """-> {topic_id: {id, subject, unit_id, unit_ar, unit_en, ar, en, curricula, codes}}"""
    topics: dict[str, dict] = {}
    subject = unit = None
    for n, raw in enumerate(_FILE.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            subject, unit = line[1:].strip(), None
            continue
        parts = [p.strip() for p in line.lstrip("- ").split("|")]
        if line.startswith("-"):
            if not subject or not unit or len(parts) < 4:
                raise ValueError(f"curriculum.txt line {n}: bad topic")
            tid = f"{subject}.{unit[0]}.{parts[0]}"
            if tid in topics:
                raise ValueError(f"curriculum.txt line {n}: duplicate topic {tid}")
            topics[tid] = {
                "id": tid, "subject": subject, "unit_id": f"{subject}.{unit[0]}", "unit_ar": unit[1], "unit_en": unit[2],
                "ar": parts[1], "en": parts[2],
                "curricula": [c for c, f in (("egyptian", "E"), ("igcse", "I")) if f in parts[3]],
                "codes": [c.strip() for c in parts[4].split(",")] if len(parts) > 4 else [],
            }
        else:
            unit = (parts[0], parts[1], parts[2])
    return topics


def get(topic_id: str) -> dict | None:
    return _tree().get(topic_id) or books.get(topic_id)


def all_for(subject: str, grade: str | None = None) -> list[dict]:
    """The lessons of that year's book, in its order; without a year or a book the general topics. grade "all": both, of every year."""
    general = [t for t in _tree().values() if t["subject"] == subject]
    if grade == "all":
        return general + [t for t in books.catalogue().values() if t["subject"] == subject]
    return books.lessons(subject, grade) or general


def has(subject: str, topic_id: str) -> bool:
    t = get(topic_id)
    return bool(t) and t["subject"] == subject


def subjects() -> list[str]:
    return list(dict.fromkeys(t["subject"] for t in _tree().values()))


def find_by_code(code: str) -> list[str]:
    """Topics for an outside syllabus reference. "0625:4.2" also matches a whole section "0625:4"."""
    code = code.strip()
    exact = [t["id"] for t in _tree().values() if code in t["codes"]]
    if exact:
        return exact
    parent = code.rsplit(".", 1)[0]
    return [t["id"] for t in _tree().values() if parent != code and parent in t["codes"]]


# ----------------------------------------------------------------------------- search
_AR = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})


def _words(text: str) -> set[str]:
    t = re.sub(r"[ً-ٟـ]", "", text.lower()).translate(_AR)
    out = set()
    for w in re.findall(r"\w+", t):
        for prefix in ("وال", "بال", "ال", "و"):  # الجذور / والجذور -> جذور
            if w.startswith(prefix) and len(w) - len(prefix) >= 3:
                w = w[len(prefix):]
                break
        if len(w) >= 3 and w not in ("the", "and", "for", "with", "from", "علي", "الي", "بين", "درس", "محاضره", "قانون", "lesson", "law"):
            out.add(w)
    return out


def suggest(subject: str, text: str, limit: int = 4, grade: str | None = None) -> list[str]:
    """Topics whose name shares words with a lesson name ("قانون أوم" -> Ohm's law). No AI."""
    want = _words(text)
    if not want:
        return []
    scored = []
    for t in all_for(subject, grade):
        names = _words(t["ar"]) | _words(t["en"])
        hit = sum(1 for w in want if w in names) + sum(
            0.5 for w in want if w not in names and len(w) >= 4 and any(n.startswith(w) or w.startswith(n) for n in names if len(n) >= 4))
        if hit:
            scored.append((-hit, len(names), t["id"]))
    return [tid for _, _, tid in sorted(scored)[:limit]]


def recognise(subject: str, text: str, grade: str | None = None) -> str | None:
    """The topic a lesson's name surely means, or None: most of its words must be the topic's own. A wrong topic is
    worse than none, so this is stricter than `suggest`, where a person still chooses."""
    want = _words(text)
    best = None
    for t in all_for(subject, grade) if want else []:
        names = _words(t["ar"]) | _words(t["en"])
        hit = sum(w in names for w in want)
        if hit / len(want) >= 0.6 and (best is None or (hit, -len(names)) > best[0]):
            best = ((hit, -len(names)), t["id"])
    return best[1] if best else None


# ----------------------------------------------------------------------------- custom topics + labels
def add_custom(uid: str, subject: str, name: str, about: str = "") -> dict:
    """`about`: what the topic covers, so that the AI teaches exactly that (topic_finder.py)."""
    name = " ".join(name.split())[:80]
    tid = f"x.{subject}.{hashlib.sha1(name.lower().encode()).hexdigest()[:10]}"
    store.set(f"users/{uid}/custom_topics/{tid}", {"subject": subject, "name": name, "created_at": now_utc(),
                                                      **({"about": about} if about else {})}, merge=True)
    return {"id": tid, "name": name, "subject": subject}


def custom_for(uid: str, subject: str | None = None) -> list[dict]:
    rows = store.list(f"users/{uid}/custom_topics")
    return [r for r in rows if subject is None or r.get("subject") == subject]


def about(uid: str, topic_id: str) -> str:
    if not topic_id.startswith("x.") or "/" in topic_id:
        t = books.get(topic_id)
        return arabic_facts.by_name(t["ar"]) if t and t["subject"] == "arabic" else arabic_facts.facts(topic_id)
    return (store.get(f"users/{uid}/custom_topics/{topic_id}") or {}).get("about") or ""


def is_valid(uid: str, topic_id: str) -> bool:
    if topic_id.startswith("x."):
        return "/" not in topic_id and store.get(f"users/{uid}/custom_topics/{topic_id}") is not None
    return get(topic_id) is not None


_YEARS = {"p": ("إعدادي", "Prep"), "s": ("ثانوي", "Secondary")}
_NTH = {"1": "أولى", "2": "تانية", "3": "تالتة"}


def _unit_name(t: dict, k: str, every_year: bool) -> str:
    name, y = t[f"unit_{k}"], t.get("year")
    if not y:
        return name
    if t["term"]:
        name += f" (الترم {'الأول' if t['term'] == 1 else 'التاني'})" if k == "ar" else f" (Term {t['term']})"
    if every_year:
        name = (f"{_NTH[y[1]]} {_YEARS[y[0]][0]}" if k == "ar" else f"{_YEARS[y[0]][1]} {y[1]}") + f" - {name}"
    return name


def tree_for(uid: str, subject: str, lang: str, grade: str | None = None) -> list[dict]:
    """Units -> topics of one subject, in the student's language, with their own topics last. `year` of a unit: the book it is from ("s3")."""
    k = "ar" if lang == "ar" else "en"
    units: dict[str, dict] = {}
    for t in all_for(subject, grade):
        u = units.setdefault(t["unit_id"], {"id": t["unit_id"], "name": _unit_name(t, k, grade == "all"), "year": t.get("year"), "topics": []})
        u["topics"].append({"id": t["id"], "name": t[k], "curricula": t["curricula"]})
    mine = custom_for(uid, subject)
    if mine:
        units["custom"] = {"id": "custom", "name": "مواضيع أضفتها" if k == "ar" else "Added by you",
                           "topics": [{"id": m["id"], "name": m["name"], "curricula": []} for m in mine]}
    return list(units.values())


def label(topic_id: str, lang: str, custom: dict[str, str] | None = None, fallback: str = "") -> str:
    t = get(topic_id)
    if t:
        return t["ar" if lang == "ar" else "en"]
    return (custom or {}).get(topic_id) or fallback or topic_id
