"""Formulas written by the AI in any way -> one plain way (powers raised, fractions and roots in brackets)."""
import json

import pytest

from app.services import explain_style, groq_service, mathtext


@pytest.mark.parametrize("raw, want", [
    ("a^b", "aᵇ"), ("x^2 + 3x", "x² + 3x"), ("x^{n+1}", "xⁿ⁺¹"), ("t^(n + 1)", "tⁿ⁺¹"), ("x^-1", "x⁻¹"), ("x^10y", "x¹⁰y"), ("2^3x", "2³x"),
    ("∫_2^6 v(t) dt", "∫₂⁶ v(t) dt"), (r"\int_{2}^{6} v(t)\,dt", "∫₂⁶ v(t) dt"), ("∫_a^b", "∫ₐᵇ"), ("∫_0^π", "∫₀^(π)"),
    (r"\frac{a}{b}", "(a)/(b)"), (r"\frac{x^{2}+1}{\sqrt{x}}", "(x²+1)/(√(x))"), ("sqrt(x)", "√(x)"), ("e^(kt/2)", "e^(kt/2)"), ("e^{kt/2}", "e^(kt/2)"),
    ("v_0 + a t", "v₀ + a t"), ("H_2SO_4", "H₂SO₄"), ("Ca^2+", "Ca²⁺"), ("SO4^2-", "SO4²⁻"), (r"30^\circ", "30°"), (r"2 \times 3", "2 × 3"),
    (r"\vec{F} = m\,\vec{a}", "F = m a"), ("a <= b", "a ≤ b"), ("2 * 3", "2 × 3"), ("س^2 + ٢س", "س² + ٢س"), ("3² = 9", "3² = 9"),
])
def test_formula(raw, want):
    assert mathtext.formula(raw) == want


def test_text_around_formulas():
    assert mathtext.clean("عندنا $x^2$ و \\(a_1\\)") == "عندنا `x²` و `a₁`"
    assert mathtext.clean("the power x^2 and my_file") == "the power x² and my_file"
    assert mathtext.clean("so:\n```\nF_f = μ N\n```\nend") == "so:\n`F_(f) = μ N`\nend"
    assert mathtext.clean("a `b") == "a b" and mathtext.clean(None) == ""
    assert mathtext.clean("word `x + y` end", 10).count("`") % 2 == 0


def test_latex_in_json_survives():
    raw = r'{"a": "\frac{1}{2} \times \theta", "b": "line\nnext\tcell", "c": "\\frac{1}{2}"}'
    data = groq_service._parse_json(raw)
    assert mathtext.formula(data["a"]) == "(1)/(2) × θ" and data["b"] == "line\nnext\tcell" and mathtext.formula(data["c"]) == "(1)/(2)"


def test_the_style_of_a_student():
    assert explain_style.choice(None) == "ar" and explain_style.choice({"language": "en"}) == "en"
    assert explain_style.choice({"language": "en", "explain_lang": "ar_pure"}) == "ar_pure"
    assert explain_style.choice({"explain_lang": "ar"}, "history") == "ar_pure"       # taught in Arabic everywhere
    assert explain_style.choice({"explain_lang": "ar"}, "فيزياء") == "ar"
    assert explain_style.choice(None, "التاريخ") == explain_style.choice(None, "اللغة العربية") == "ar_pure"
    assert "displacement" in explain_style.talk("ar") and "NO English words" in explain_style.talk("ar_pure")
    json.dumps(explain_style.STYLES)


def test_language_school_talk_keeps_subject_words_in_english():
    f = explain_style.english_terms
    assert f("السؤال طلب الإزاحة") == "السؤال طلب الـ displacement"
    assert f("والتكامل للدالة") == "والـ integration للـ function"
    assert f("الـ velocity بتدينا السرعة") == "الـ velocity بتدينا الـ velocity"
    assert f("حل بسرعة وبقوة") == "حل بسرعة وبقوة"                      # everyday words stay
    assert f("الإزاحة (displacement) مهمة") == "الـ displacement مهمة"
    assert f("الأس و `س²` والأساس") == "الـ power و `س²` والأساس"
    assert f("القوة بتاعة", "math") == "الـ power بتاعة" and f("القوة هنا", "physics") == "الـ force هنا"
    assert f("جسم كتلته 2 kg اتأثر بقوة", "physics") == "جسم الـ mass بتاعته 2 kg اتأثر بقوة"
    assert f("عليه قوة 10 N وسرعة 5 m/s", "physics") == "عليه force 10 N وspeed 5 m/s"
    assert f("سرعة نزول المية") == "سرعة نزول المية"                       # a scene from daily life
    assert explain_style.polish("الإزاحة", "ar_pure") == explain_style.polish("الإزاحة", "ar", "تاريخ") == "الإزاحة"
    assert f("ن simplify الكسر") == "نعمل simplify الكسر"
    assert mathtext.clean("الـ `velocity` و `sin θ` و `v`") == "الـ velocity و `sin θ` و `v`"
