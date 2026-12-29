"""
In which words Masark explains. One choice per student, used by EVERYTHING that explains school work
(papers, training, subject help, lecture chat, tests, reviews):

  ar       language schools: Egyptian talk, every subject word in English ("هات الـ displacement")
  ar_pure  Arabic schools: the same talk, every subject word in Arabic ("هات الإزاحة")
  en       English only

"ar" was already saved on accounts for the Egyptian talk, so it keeps that name.
"""
from __future__ import annotations

import re

from app.services import subject_catalog

STYLES = ("ar", "ar_pure", "en")
# language schools study these in Arabic too
_TAUGHT_IN_ARABIC = {"arabic", "history", "geography", "philosophy", "psychology", "religion", "social_studies"}
_LANGUAGES = {"english", "french", "english_plus"}


def _slug(subject: str | None) -> str:
    """The catalog slug of a subject given by slug or by its Arabic / English name."""
    s = re.sub(r"(?<!\S)ال", "", (subject or "").strip().lower())  # الفيزياء = فيزياء
    return next((c["slug"] for c in subject_catalog.CATALOG if s in (c["slug"], c["ar"], c["en"].lower())), s)


def choice(profile: dict | None, subject: str | None = None) -> str:
    """The student's style; before they choose, it follows the language of their app."""
    p = profile or {}
    style = p.get("explain_lang") or p.get("language") or "ar"
    return for_subject(style if style in STYLES else "ar", subject)


def for_subject(style: str, subject: str | None) -> str:
    return "ar_pure" if style == "ar" and _slug(subject) in _TAUGHT_IN_ARABIC else style


def is_language(subject: str | None) -> bool:
    return _slug(subject) in _LANGUAGES


def talk(style: str) -> str:
    """The language rule shared by everything that explains."""
    if style == "en":
        return ("Talk ONLY in very simple English, also when the question is in Arabic, short sentences, as if to a 14-year-old. "
                "Keep formulas, symbols and units exactly as the paper writes them.")
    egyptian = ("Talk in simple Egyptian Arabic, the way a good private teacher in Egypt talks to a student (\"بص\", \"يعني\", "
                "\"ليه؟ عشان\", \"خد بالك\"), with short sentences. Never formal Arabic (فصحى).")
    if style == "ar_pure":
        return (egyptian + " The student studies in ARABIC: every subject word is the Arabic word of the Egyptian Arabic textbook "
                "(الإزاحة، السرعة المتجهة، التكامل، طاقة الحركة، حدود التكامل، الأس). Translate English words of the question too, and "
                "write NO English words, not even between brackets. Units in a sentence are words (متر، ثانية، نيوتن). Only symbols, formulas and units "
                "INSIDE formulas stay exactly as the paper writes them. In mathematics without a paper, or when the paper "
                "itself uses Arabic symbols, use the symbols of the Arabic textbook (س، ص، جا، جتا، نهـا) and write every part of that formula in Arabic.")
    return (egyptian + " The student is in a LANGUAGE SCHOOL and studies the subject in ENGLISH: every subject word is written in English "
            "letters in the middle of the Egyptian talk, usually after الـ, exactly as their teacher says it: \"عايزين نجيب الـ displacement\", \"نعمل Integration للـ velocity\", "
            "\"نعوض بالـ upper limit\", \"الـ power بيزيد واحد\". This covers every name of a quantity, rule, law, operation, shape, part, process, "
            "substance and unit: displacement, velocity, speed, acceleration, force, mass, energy, power, integration, differentiation, derivative, function, "
            "limits, interval, equation, fraction, numerator, denominator, square root, area, slope, current, voltage, cell, reaction... "
            "NEVER write the Arabic word for them (إزاحة، سرعة، عجلة، قوة، كتلة، طاقة، تكامل، تفاضل، مشتقة، دالة، معادلة، أس، بسط، مقام، مساحة، ميل) and "
            "never both words together. Never spell an English word in Arabic letters. Only the everyday talk is Arabic: بص، احنا عايزين، نكتب، "
            "نعوض، نضرب، نقسم، نجمع، نطرح، الرقم، السؤال، إجابتك.")


def chat_talk(style: str, subject: str | None = None) -> str:
    """For conversations: the student's own language wins, their style decides how Arabic sounds."""
    style = for_subject(style, subject)
    if style == "en":
        return ("Answer in the language the student writes in; if it is unclear, in simple English. Arabic answers are simple Egyptian "
                "Arabic with the subject's own words in English.")
    return f"If the student writes in English, answer in simple English. Otherwise: {talk(style)}"


MATH = ("Put every formula, symbol or calculation between backticks: `v = u + a t`. Inside backticks only mathematics, no words. "
        "Write powers as raised signs, like by hand: `x²`, `aᵇ`, `tⁿ⁺¹`, `e⁻ˣ`; a power that has no raised sign goes in brackets: `e^(kt/2)`. "
        "Limits of an integral: `∫₂⁶ v(t) dt`. Every fraction as (top)/(bottom): `(t³)/(3)`, `(v - u)/(t)`. Roots: `√(x + 1)`. "
        "Other signs: × ÷ ± ≤ ≥ ≠ π θ Δ ₁ ₂ →. No LaTeX, no backslashes, no curly brackets.")


# The AI still slips an Arabic term into the language-school talk now and then: put the English one in its place.
# Only words that mean nothing else in everyday talk; "+" = only with ال in front ("القوة", but not "بقوة").
_TERMS = {
    "طاقة الحركة": "kinetic energy", "طاقة الوضع": "potential energy", "كمية الحركة": "momentum", "كمية التحرك": "momentum",
    "البناء الضوئي": "photosynthesis", "الجذر التربيعي": "square root", "حدود التكامل": "limits", "السرعة المتجهة": "velocity",
    "فرق الجهد": "potential difference", "شدة التيار": "current", "المجال المغناطيسي": "magnetic field", "المجال الكهربي": "electric field",
    "الفيض المغناطيسي": "magnetic flux", "الكتلة المولية": "molar mass", "الكتل المولية": "molar masses", "العامل المشترك": "common factor",
    "إزاحة": "displacement", "ازاحة": "displacement", "تكامل": "integration", "تفاضل": "differentiation", "مشتقة": "derivative",
    "عجلة+": "acceleration", "تسارع": "acceleration", "كتلة": "mass", "طاقة": "energy", "دالة": "function",
    "معادلة": "equation", "معادلات": "equations", "متباينة": "inequality", "مصفوفة": "matrix", "متجه": "vector", "احتمال+": "probability",
    "بسط+": "numerator", "مقام+": "denominator", "أس+": "power", "اس+": "power", "ميل+": "slope", "مساحة": "area", "مثلث": "triangle",
    "تفاعل": "reaction", "تفاعلات": "reactions", "أكسدة": "oxidation", "اختزال": "reduction", "مول": "mole", "مولات": "moles",
    "إنزيم": "enzyme", "إنزيمات": "enzymes", "كلوروفيل": "chlorophyll", "بلاستيدات": "chloroplasts", "جلوكوز": "glucose",
    "أكسجين": "oxygen", "اكسجين": "oxygen", "هيدروجين": "hydrogen", "كربون": "carbon", "مقاومة+": "resistance", "القصور الذاتي": "inertia", "احتكاك": "friction", "مشتقات": "derivatives",
    "دوال": "functions", "زمن+": "time", "إزاحات": "displacements", "سرعات+": "velocities", "تكاملات": "integrals", "تفاضلات": "derivatives",
    "قوى+": "forces", "كتل+": "masses", "طاقات": "energies", "مساحات+": "areas", "متجهات": "vectors", "دالة خطية": "linear function",
    "متوسط السرعة": "average velocity", "السرعة المتوسطة": "average velocity", "السرعة الابتدائية": "initial velocity",
    "السرعة النهائية": "final velocity", "ثابت التكامل": "constant of integration",
}
_LETTER = "ء-ْ"
_PREFIX = {"": "", "ال": "الـ ", "بال": "بالـ ", "كال": "كالـ ", "لل": "للـ ", "ب": "بـ ", "ل": "لـ ", "ك": "كـ "}


def _term(word: str) -> re.Pattern:
    bare, only_al = word.rstrip("+"), word.endswith("+")
    bare = bare[2:] if bare.startswith("ال") and " " in bare else bare
    front = "(بال|كال|لل|ال)" if only_al else "(بال|كال|لل|ال|ب|ل|ك)?"
    return re.compile(rf"(?<![{_LETTER}])([وف]?){front}{re.escape(bare)}(?![{_LETTER}])")


_FIND = [(_term(ar), en) for ar, en in sorted(_TERMS.items(), key=lambda x: -len(x[0]))]  # the longest first
_SPEED, _FORCE = _term("سرعة+"), _term("قوة+")
# "سرعة 5 m/s" / "قوة 20 N" without ال: not after ب or ك ("بسرعة" = quickly)
_BARE_SPEED, _BARE_FORCE = (re.compile(rf"(?<![{_LETTER}])([وف]?)(ل)?{w}(?=\s*(?:[0-9A-Za-z`.,،؟]|$))") for w in ("سرعة", "قوة"))
_HIS = re.compile(rf"(?<![{_LETTER}])([وف]?)(كتل|سرع|عجل|طاق|مساح|إزاح|قو)ت(ها|ه)(?![{_LETTER}])")  # "كتلته"
_HIS_EN = {"كتل": "mass", "عجل": "acceleration", "طاق": "energy", "مساح": "area", "إزاح": "displacement"}
_VERB = re.compile(rf"(?<![{_LETTER}A-Za-z])([وف]?)ن[ـ]?\s*(?=[a-z]{{4,}})")  # "ن simplify"


def english_terms(text: str, subject: str | None = None) -> str:
    """For "ar" only. Formulas between backticks are left alone."""
    speed = "velocity" if "velocity" in text.lower() else "speed"
    force = "power" if _slug(subject) == "math" else "force"  # القوة الثانية is a power in mathematics
    more = [(_SPEED, speed), (_FORCE, force), (_BARE_SPEED, speed)] + ([(_BARE_FORCE, force)] if _slug(subject) == "physics" else [])
    his = {**_HIS_EN, "سرع": speed, "قو": force}
    parts = text.split("`")
    for i in range(0, len(parts), 2):
        p = parts[i]
        for rx, en in [*_FIND, *more]:
            p = rx.sub(lambda m, en=en: (m[1] or "") + _PREFIX[m[2] or ""] + en, p)
        p = _HIS.sub(lambda m: f"{m[1]}الـ {his[m[2]]} بتاعت{m[3]}", p)
        p = _VERB.sub(r"\1نعمل ", p)
        p = re.sub(r"\b([A-Za-z][A-Za-z ]+?)\s*\(\s*(?:الـ )?\1\s*\)", r"\1", p, flags=re.I)  # "displacement (displacement)"
        parts[i] = p
    return "`".join(parts)


def polish(text: str, style: str, subject: str | None = None) -> str:
    """The last touch on anything written for a student of this style."""
    return english_terms(text, subject) if for_subject(style, subject) == "ar" else text
