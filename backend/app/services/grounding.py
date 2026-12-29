"""
Anti-hallucination checks for AI text that talks about the student's OWN data
(the plan summary, the day tips, the coach's replies).

The rule everywhere in Masark: code decides the facts, the AI only phrases them.
These helpers let us *verify* that a piece of AI text did not invent:

  * numbers  - every number in the text must come from the facts we gave the model
               (minutes, counts, dates...), or be a simple derivation of them
               (minutes -> hours, "1h 30m" parts);
  * subjects - the text must not name a school subject the student is not studying
               (or, for a single day, one that is not on that day).

Both checks understand Arabic-Indic digits (٣٠) and Egyptian spellings of subject names.
They are deliberately conservative: when a text fails, callers fall back to plain,
correct template text instead of showing something wrong.
"""
from __future__ import annotations

import re
from typing import Iterable

from app.services import subject_catalog

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_NUM_RE = re.compile(r"\d+(?:[.,٫]\d+)?")

# Extra spellings a model (or a student) uses for the catalog subjects.
_ALIASES: dict[str, list[str]] = {
    "arabic": ["عربي", "العربي", "لغة عربية", "اللغة العربية", "arabic"],
    "english": ["انجليزي", "إنجليزي", "الانجليزي", "الإنجليزي", "انجلش", "english"],
    "french": ["فرنساوي", "فرنسي", "الفرنساوي", "الفرنسي", "لغة فرنسية", "french"],
    "math": ["رياضيات", "الرياضيات", "ماث", "تفاضل", "math", "maths", "mathematics", "algebra", "calculus"],
    "physics": ["فيزياء", "الفيزياء", "فيزيا", "الفيزيا", "physics"],
    "chemistry": ["كيمياء", "الكيمياء", "كيميا", "الكيميا", "chemistry"],
    "biology": ["أحياء", "الأحياء", "احياء", "الاحياء", "biology", "bio"],
    "geology": ["جيولوجيا", "الجيولوجيا", "geology"],
    "history": ["تاريخ", "التاريخ", "history"],
    "geography": ["جغرافيا", "الجغرافيا", "جغرافية", "geography"],
    "philosophy": ["فلسفة", "الفلسفة", "منطق", "philosophy", "logic"],
    "psychology": ["علم نفس", "علم النفس", "علم الاجتماع", "psychology", "sociology"],
    "economics": ["اقتصاد", "الاقتصاد", "economics"],
    "statistics": ["إحصاء", "احصاء", "الإحصاء", "statistics"],
    "science": ["علوم", "العلوم", "ساينس"],
    "integrated_science": ["علوم متكاملة", "العلوم المتكاملة", "integrated science"],
    "social_studies": ["دراسات", "الدراسات", "دراسات اجتماعية", "الدراسات الاجتماعية", "social studies"],
    "english_plus": ["مستوى رفيع", "المستوى الرفيع", "hello plus"],
    "religion": ["دين", "تربية دينية", "التربية الدينية", "religion"],
}


def normalize_digits(text: str) -> str:
    return (text or "").translate(_ARABIC_DIGITS)


def extract_numbers(text: str) -> set[float]:
    """Every number written in `text` (Western or Arabic-Indic digits), as rounded floats."""
    out: set[float] = set()
    for m in _NUM_RE.findall(normalize_digits(text)):
        try:
            out.add(round(float(m.replace(",", ".").replace("٫", ".")), 2))
        except ValueError:
            continue
    return out


def allowed_numbers(sources: Iterable[str]) -> set[float]:
    """Numbers that may appear in AI text built from `sources`, plus harmless derivations:
    minutes -> hours (whole and halves), the parts of "Xh Ym", and the small words-like numbers 0/1."""
    allowed: set[float] = {0.0, 1.0}
    for src in sources:
        for n in extract_numbers(src):
            allowed.add(n)
            if 30 <= n <= 1440:               # looks like minutes: allow the hour forms of it
                h = n / 60
                allowed.update({round(h, 2), float(int(h)), round(round(h * 2) / 2, 2), float(int(n % 60))})
    return allowed


def invented_numbers(text: str, allowed: set[float]) -> set[float]:
    """The numbers in `text` that are not in `allowed` (empty set = the text is fine)."""
    return {n for n in extract_numbers(text) if n not in allowed}


def _subject_terms() -> dict[str, list[str]]:
    terms: dict[str, list[str]] = {}
    for entry in subject_catalog.CATALOG:
        slug = entry["slug"]
        words = {entry["ar"], entry["en"], *_ALIASES.get(slug, [])}
        terms[slug] = sorted({w.lower() for w in words if w}, key=len, reverse=True)
    return terms


_TERMS = _subject_terms()


def _contains_word(text: str, term: str) -> bool:
    # word boundary that also works for Arabic (letters on either side mean it's part of another word)
    pattern = r"(?<![\w؀-ۿ])" + re.escape(term) + r"(?![\w؀-ۿ])"
    # Arabic proclitics: و / ب / ل / ف / ال may be glued in front of the name ("والفيزياء", "بالكيمياء")
    if re.search(r"[؀-ۿ]", term):
        pattern = r"(?<![\w؀-ۿ])(?:[وفبلك]?(?:ال)?)?" + re.escape(term.removeprefix("ال")) + r"(?![\w؀-ۿ])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def mentioned_subject_slugs(text: str) -> set[str]:
    """Catalog subjects named in `text` (any language / common spelling)."""
    low = (text or "").lower()
    whole = {slug for slug in ("integrated_science", "economics", "english_plus") if any(_contains_word(low, w) for w in _TERMS[slug])}
    for slug in whole:  # "علوم متكاملة" is one subject, not that and "علوم"
        for w in _TERMS[slug]:
            low = re.sub(re.escape(w), " ", low) if " " in w else low
    return whole | {slug for slug, words in _TERMS.items() if any(_contains_word(low, w) for w in words)}


def slugs_for_names(names: Iterable[str]) -> set[str]:
    """Map the student's own subject names (catalog or custom) to catalog slugs, so
    "الفيزياء" written by the AI matches the student's subject called "فيزياء"."""
    out: set[str] = set()
    for name in names:
        out |= mentioned_subject_slugs(name)
    return out


def invented_subjects(text: str, allowed_slugs: set[str]) -> set[str]:
    """Catalog subjects the text names that are NOT in `allowed_slugs`."""
    return mentioned_subject_slugs(text) - set(allowed_slugs)


def is_grounded(text: str, *, numbers: set[float], subject_slugs: set[str]) -> bool:
    return not invented_numbers(text, numbers) and not invented_subjects(text, subject_slugs)


# ----------------------------------------------------------------- formatting helpers
AR_WEEKDAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def fmt_minutes_en(m: int) -> str:
    h, r = divmod(int(m), 60)
    return f"{h}h {r:02d}m" if h and r else (f"{h}h" if h else f"{r}m")


def fmt_minutes_ar(m: int) -> str:
    """Egyptian, the way a student says it, with digits only (so the number check still works)."""
    h, r = divmod(int(m), 60)
    if not h:
        return f"{r} دقيقة"
    hours = f"{h} ساعات" if 2 <= h <= 10 else f"{h} ساعة"
    return f"{hours} و{r} دقيقة" if r else hours
