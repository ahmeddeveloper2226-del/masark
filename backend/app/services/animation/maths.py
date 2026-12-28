"""A formula the AI wrote ("3t² + 2", "sin(x)/2") as a function of one letter. Nothing but arithmetic is ever run."""
from __future__ import annotations

import ast
import math
import operator
import re

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
_FUN = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "sqrt": math.sqrt, "exp": math.exp, "ln": math.log, "log": math.log10, "abs": abs}
_UP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def read(text: str, var: str):
    """-> f(number). Raises ValueError when it is not plain arithmetic in this letter."""
    t = str(text).strip().split("=")[-1].strip()[:80]
    t = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+", lambda m: f"^({m[0].translate(_UP)})", t)
    t = t.replace("−", "-").replace("×", "*").replace("·", "*").replace("÷", "/").replace("√", "sqrt").replace("π", "pi").replace("^", "**").replace(" ", "")
    words = "|".join(_FUN) + "|pi"
    out, last = [], ""
    for part in re.findall(rf"{words}|\*\*|\d+\.?\d*|\.\d+|[A-Za-z]|.", t):
        value = re.match(r"[\w.]", part)
        if value and last and (re.fullmatch(r"[\d.]+|pi|[A-Za-z]|\)", last)):
            out.append("*")
        elif part == "(" and re.fullmatch(r"[\d.]+|pi|[A-Za-z]|\)", last or "+"):
            out.append("*")
        out.append(part)
        last = part
    try:
        tree = ast.parse("".join(out), mode="eval").body
    except SyntaxError as exc:
        raise ValueError("not a formula") from exc

    def run(n, x):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.Name) and n.id in (var, "pi", "e"):
            return x if n.id == var else getattr(math, n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -run(n.operand, x) if isinstance(n.op, ast.USub) else run(n.operand, x)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = run(n.left, x), run(n.right, x)
            if isinstance(n.op, ast.Pow) and abs(b) > 8:
                raise ValueError("power too big")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUN and len(n.args) == 1 and not n.keywords:
            return _FUN[n.func.id](run(n.args[0], x))
        raise ValueError("not a formula")

    def f(x: float) -> float:
        try:
            y = run(tree, x)
        except (ZeroDivisionError, OverflowError, TypeError) as exc:
            raise ValueError("no value here") from exc
        if isinstance(y, complex) or not math.isfinite(y):
            raise ValueError("no value here")
        return float(y)
    f(1.2345)
    return f
