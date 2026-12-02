"""Check explicit numerical equations without executing the surrounding text."""

from __future__ import annotations

import ast
import operator
import re
from fractions import Fraction

OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
             ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv}
ALIASES = str.maketrans({"×": "*", "✕": "*", "÷": "/", "−": "-", "﹣": "-",
                        "₹": " ", "$": " ", "£": " ", "€": " ", "\u00a0": " ", "\u202f": " "})
EQUALS = re.compile(r"(?<![=!<>])=(?![=>])")
LEFT = re.compile(r"(?P<expr>(?:min|max|[0-9.,()+*/\- \t]){1,160})$")
RIGHT = re.compile(r"[ \t]*([+-]?[ \t]*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[+-]?[ \t]*\.\d+)")
GROUPS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
FUNCTION = re.compile(r"\b(?:min|max)\s*\(")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
ROUNDING = re.compile(r"\b(?:approximat\w*|round\w*|floor\w*|ceil\w*|truncat\w*)\b", re.I)
MARKUP = re.compile(r"\x60|\*\*|__")
LIST_MARKER = re.compile(r"^\s*(?:>\s*)*(?:[-+*]|[0-9]+[.)])[ \t]+")
AMOUNT = r"[+-]?[0-9]{1,20}(?:\.[0-9]{1,20})?"
CHANGE = re.compile(
    r"\b(?P<direction>reduce[sd]?|lower(?:s|ed)?|decrease[sd]?|increase[sd]?|raise[sd]?)\b"
    r"[^0-9.;\r\n]{0,65}?\bfrom[ \t]+(?P<before>" + AMOUNT + r")[ \t]+to[ \t]+(?P<after>" + AMOUNT + r")(?![0-9,])",
    re.I,
)
NEGATED = re.compile(r"(?:\b(?:not|never|cannot)|n['’]t)(?:[ \t]+\w+)?[ \t]*$", re.I)
LIMIT = 10**20


def _evaluate(node: ast.AST) -> Fraction:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        result = Fraction(str(node.value))
    elif isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
        value = _evaluate(node.operand)
        result = -value if isinstance(node.op, ast.USub) else value
    elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        result = Fraction(OPERATORS[type(node.op)](left, right))
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
          and node.func.id in {"min", "max"} and 2 <= len(node.args) <= 8 and not node.keywords):
        reduce_values = min if node.func.id == "min" else max
        result = reduce_values(_evaluate(arg) for arg in node.args)
    else:
        raise ValueError("Not a numerical expression")
    if abs(result.numerator) > LIMIT or result.denominator > LIMIT:
        raise ValueError("Numerical expression exceeds review limits")
    return result


def _ambiguous_expression(prefix: str, expr: str, tail: str) -> bool:
    previous = prefix.rstrip()[-1:]
    following = tail.lstrip()[:1]
    return (
        bool(prefix and (prefix[-1].isalnum() or prefix[-1] == "_"))
        or previous in {"+", "-", "*", "/", ".", "%", "_"}
        or (expr.startswith(("+", "-")) and bool(previous and (previous.isalnum() or previous in ")]")))
        or following in {"+", "-", "*", "/", "%", "="}
        or bool(tail and (tail[0].isalnum() or tail[0] == "_"))
        or bool(re.match(r",\d", tail))
        or bool(DATE.search(expr))
    )


def arithmetic_error(answer: str) -> str | None:
    """Describe the first clearly incorrect calculation, if one is present."""
    normalized = MARKUP.sub("", answer[:32_000]).translate(ALIASES)
    for line in normalized.splitlines():
        line = LIST_MARKER.sub("", line, count=1)
        for change in CHANGE.finditer(line):
            if NEGATED.search(line[:change.start()]):
                continue
            before, after = Fraction(change["before"]), Fraction(change["after"])
            increase = change["direction"].casefold().startswith(("increase", "raise"))
            if before == after:
                return f"The value stays at {before}. Describe it as unchanged."
            if (after > before) != increase:
                return f"Check the direction of the change from {before} to {after}."
        for equals in EQUALS.finditer(line):
            left = LEFT.search(line[max(0, equals.start() - 180):equals.start()])
            right = RIGHT.match(line, equals.end())
            if not left or not right:
                continue
            raw = left["expr"]
            expr = raw.strip()
            prefix = line[:equals.start() - len(raw.lstrip())]
            if not expr or _ambiguous_expression(prefix, expr, line[right.end():]):
                continue
            if expr.startswith("(") and expr.count("(") == expr.count(")") + 1:
                expr = expr[1:].strip()
            # Commas in function arguments delimit the arguments. Plain equations can use grouping commas.
            if not FUNCTION.search(expr):
                expr = GROUPS.sub("", expr)
            display = "".join(right[1].split()).replace(",", "")
            try:
                equation = ast.parse(expr, mode="eval").body
                if not isinstance(equation, (ast.BinOp, ast.Call)):
                    continue
                expected = _evaluate(equation)
                stated = Fraction(display)
            except (SyntaxError, ValueError, ArithmeticError, RecursionError):
                continue
            precision = len(display.partition(".")[2])
            difference = abs(expected - stated)
            if not difference:
                continue
            unit = Fraction(1, 10**precision)
            if expected.denominator != 1:
                context = line[max(0, equals.start() - 70):right.end() + 80]
                if (precision and difference <= unit / 2) or (difference < unit and ROUNDING.search(context)):
                    continue
            return f"The calculation {expr} gives {expected}. Recompute that step and any dependent result."
    return None
