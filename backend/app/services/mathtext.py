"""
Formulas in AI text -> one plain way of writing them, whatever the model used (LaTeX, a^b, sqrt()):

  powers and limits are raised / lowered signs:  x^{2} -> x²    a^b -> aᵇ    \\int_{2}^{6} -> ∫₂⁶
  what has no such sign stays in brackets:       e^{kt/2} -> e^(kt/2)
  fractions and roots:                           \\frac{a}{b} -> (a)/(b)      \\sqrt{x} -> √(x)

So it reads right even as plain text (notifications, older apps); the app and the dashboard draw it
like handwriting (mobile/lib/widgets/math_text.dart, dashboard/src/MathText.tsx).
"""
from __future__ import annotations

import re

_SUP = dict(zip("0123456789+-=()abcdefghijklmnoprstuvwxyzABDEGHIJKLMNOPRTUVWθ",
                "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂᶿ"))
_SUB = dict(zip("0123456789+-=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"))

_SYMBOLS = {
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠",
    "approx": "≈", "equiv": "≡", "propto": "∝", "infty": "∞", "int": "∫", "oint": "∮", "sum": "Σ", "prod": "∏", "partial": "∂", "nabla": "∇",
    "rightarrow": "→", "to": "→", "longrightarrow": "→", "Rightarrow": "⇒", "implies": "⇒", "leftrightarrow": "↔", "rightleftharpoons": "⇌",
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "eta": "η", "theta": "θ", "lambda": "λ",
    "mu": "μ", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "varphi": "φ", "omega": "ω", "Delta": "Δ", "Omega": "Ω",
    "Phi": "Φ", "Sigma": "Σ", "Theta": "Θ", "Lambda": "Λ", "circ": "°", "degree": "°", "angle": "∠", "perp": "⊥", "parallel": "∥", "in": "∈", "cup": "∪", "cap": "∩",
    "therefore": "∴", "because": "∵", "ldots": "...", "dots": "...", "cdots": "...", "quad": " ", "qquad": " ", "lbrace": "{", "rbrace": "}",
}
_WRAPPERS = "text|mathrm|mathbf|mathit|operatorname|textbf|vec|hat|bar|overline|boxed|displaystyle"
_COMMANDS = "|".join(sorted([*_SYMBOLS, "frac", "dfrac", "tfrac", "sqrt", "left", "right", "sin", "cos", "tan", "ln", "log", "lim",
                             *_WRAPPERS.split("|")], key=len, reverse=True))


def protect_json(raw: str) -> str:
    """A LaTeX command inside JSON (`"\\frac"`, `"\\times"`) is read as a form feed or a tab: keep its backslash."""
    return re.sub(rf"(?<!\\)\\(?=(?:{_COMMANDS})(?![a-z]))", r"\\\\", raw)


def _script(inner: str, table: dict[str, str], mark: str) -> str:
    inner = inner.replace("−", "-").replace("–", "-").strip()
    while inner.startswith("(") and inner.endswith(")") and "(" not in inner[1:-1]:
        inner = inner[1:-1].strip()
    tight = inner.replace(" ", "")
    if tight and all(ch in table for ch in tight):
        return "".join(table[ch] for ch in tight)
    return f"{mark}({inner})" if inner else ""


_GROUP = r"\{([^{}]*)\}"
_ROUND = r"\(((?:[^()]|\((?:[^()]|\([^()]*\))*\))*)\)"
_UP = re.compile(rf"\s?\^\s*(?:{_GROUP}|{_ROUND}|([+\-−]?\d*[πθ∞]|[+\-−]?\d+(?:\.\d+)?|[+\-−]?[A-Za-z]|°))")
_DOWN = re.compile(rf"_\s*(?:{_GROUP}|{_ROUND}|([+\-−]?\d*[πθ∞]|[+\-−]?\d+|[+\-−]?[A-Za-z]+))")
_CHARGE = re.compile(r"(?<=[A-Za-z0-9)₀-₉])\^\{?(\d*[+\-−])\}?(?=$|[\s`,.;)\]])")


def _latex(t: str) -> str:
    t = re.sub(r"\\(?:left|right|displaystyle|limits)(?![a-zA-Z])", "", t)
    t = re.sub(r"\\[,;:! ]", " ", t)
    t = re.sub(r"\^\s*\\(?:circ|degree)|\^\s*\{\s*\\(?:circ|degree)\s*\}", "°", t)
    t = re.sub(r"\\([A-Za-z]+)", lambda m: _SYMBOLS.get(m[1], m[0]), t)
    t = re.sub(r"\\([%#&_{}])", r"\1", t)
    return t


def _up(t: str) -> str:
    t = _CHARGE.sub(lambda m: _script(m[1], _SUP, "^"), t)
    return _UP.sub(lambda m: "°" if m[3] == "°" else _script(next(g for g in m.groups() if g is not None), _SUP, "^"), t)


def _structure(t: str) -> str:
    """Scripts, fractions and roots, from the inside out."""
    for _ in range(6):
        before = t
        t = _up(t)
        t = _DOWN.sub(lambda m: _script(next(g for g in m.groups() if g is not None), _SUB, "_"), t)
        t = re.sub(rf"\\(?:{_WRAPPERS})\s*{_GROUP}", r"\1", t)
        t = re.sub(rf"\\[dt]?frac\s*{_GROUP}\s*{_GROUP}", r"(\1)/(\2)", t)
        t = re.sub(rf"\\sqrt\s*\[\s*3\s*\]\s*{_GROUP}", r"∛(\1)", t)
        t = re.sub(rf"\\sqrt\s*{_GROUP}", r"√(\1)", t)
        if t == before:
            break
    t = re.sub(r"\bsqrt\s*\(", "√(", t)
    return re.sub(r"\\([A-Za-z]+)", r"\1", t)


_WORDS = re.compile(r"(?:[A-Za-z][a-z]{3,})(?:[ -][A-Za-z][a-z]+)*")


def formula(t: str) -> str:
    t = re.sub("[\u2010\u2011\u2012\u2013]", "-", t)
    t = _structure(_latex(t)).replace("{", "(").replace("}", ")").replace("\\", "")
    for a, b in (("<=", "≤"), (">=", "≥"), ("!=", "≠"), ("->", "→"), ("*", "×")):
        t = t.replace(a, b)
    t = re.sub(r"_(?=[₀-₉₊-₎ₐ-ₜᵢ-ᵥⱼ])|\^(?=[⁰¹²³⁴-ⁿ])", "", t)  # "]_₀³": lowered already
    return re.sub(r"[ \t]{2,}", " ", t).strip()


def clean(text, limit: int = 1200) -> str:
    """Formulas (between backticks or $ signs) in the one way of writing; stray LaTeX and x^2 outside them too."""
    t = str(text or "").strip()
    t = re.sub(r"```(?:\w*\n)?(.*?)```", lambda m: "\n".join(f"`{x.strip()}`" for x in m[1].splitlines() if x.strip()), t, flags=re.S)
    t = re.sub(r"\\+[()\[\]]|\$\$?", "`", t)
    t = re.sub(r"`{2,}", "`", t)
    if t.count("`") % 2:
        t = t.replace("`", "")
    parts = t.split("`")
    for i, p in enumerate(parts):
        if i % 2:
            parts[i] = formula(p)
            if _WORDS.fullmatch(parts[i]):  # `velocity` is a word, not a formula
                parts[i] = "\0" + parts[i] + "\0"
        else:
            p = _structure(_latex(p)) if "\\" in p else _up(p)
            parts[i] = re.sub(r"(?<=[∫Σ])_(\w+)", lambda m: _script(m[1], _SUB, "_"), p)
    t = "`".join(parts).replace("`\0", "").replace("\0`", "")
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0]
        if t.count("`") % 2:
            t = t[:t.rindex("`")].rstrip()
    return t
