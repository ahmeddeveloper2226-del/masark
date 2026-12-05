"""
Keeping the community safe (also what the App Store requires of apps where users post content):

  * a word filter: posts and comments with insults / sexual words are refused before they are saved
    (Arabic letters are normalised first, so common spelling tricks are caught too);
  * blocking: a student can block another; neither sees the other's posts or comments any more;
  * reporting (community.report): 3 different students reporting a post hide it automatically.

Extend BLOCKED_WORDS as needed; matching is on whole words after normalising.
"""
from __future__ import annotations

import re

from app.core.exceptions import MasarkError
from app.services.docstore import now_utc, store

# Kept short on purpose: clear insults and sexual words in English and Egyptian Arabic.
BLOCKED_WORDS = {
    # English
    "fuck", "fucking", "fucker", "shit", "bitch", "bastard", "asshole", "dick", "pussy", "cunt", "whore",
    "slut", "porn", "nigger", "faggot", "retard",
    # Arabic (normalised spelling)
    "شرموط", "شرموطه", "متناك", "متناكه", "خول", "معرص", "منيوك", "منيوكه", "كس", "كسمك", "كسم", "زبي", "زب",
    "طيز", "عرص", "لبوه", "قحبه", "وسخه", "ابن الكلب", "يلعن",
}

_AR_NORMALISE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي"})
_TASHKEEL = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")


def _normalise(text: str) -> str:
    t = _TASHKEEL.sub("", text.lower()).translate(_AR_NORMALISE)
    t = re.sub(r"(.)\1{2,}", r"\1\1", t)  # loooool -> lool
    return re.sub(r"[^\w\s]", " ", t)


def contains_blocked(text: str) -> bool:
    t = f" {_normalise(text)} "
    for w in BLOCKED_WORDS:
        if f" {_normalise(w).strip()} " in t:
            return True
    return False


def check_text(*parts: str) -> None:
    if any(p and contains_blocked(p) for p in parts):
        raise MasarkError("Please keep it respectful: this text has words that aren't allowed.", status_code=422)


# ----------------------------------------------------------------------------- blocking
def blocked_by(uid: str) -> set[str]:
    """Students `uid` blocked AND students who blocked `uid` (blocking hides both ways)."""
    mine = {d["id"] for d in store.list(f"users/{uid}/blocked")}
    theirs = {d.get("blocker") for d in store.list("blocks", where=("blocked", uid))}
    return mine | {t for t in theirs if t}


def block(uid: str, other: str) -> None:
    if not other or other == uid:
        raise MasarkError("You can't block yourself.", status_code=422)
    store.set(f"users/{uid}/blocked/{other}", {"at": now_utc()})
    store.set(f"blocks/{uid}:{other}", {"blocker": uid, "blocked": other, "at": now_utc()})


def unblock(uid: str, other: str) -> None:
    store.delete(f"users/{uid}/blocked/{other}")
    store.delete(f"blocks/{uid}:{other}")


def erase(uid: str) -> None:
    """Account deletion: blocks made by or against this student."""
    for b in store.list("blocks", where=("blocker", uid)) + store.list("blocks", where=("blocked", uid)):
        store.delete(f"blocks/{b['id']}")
