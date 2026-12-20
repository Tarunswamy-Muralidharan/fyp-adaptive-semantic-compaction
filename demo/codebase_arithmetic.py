"""Check explicit numerical equations without executing the surrounding text."""

from __future__ import annotations

import ast
import operator
import re
from collections import defaultdict
from dataclasses import dataclass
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
COMPARISONS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
               "==": operator.eq, "!=": operator.ne}
COMPARISON = re.compile(
    rf"(?<![\w.,+*/%<>-])({AMOUNT})[ \t]*(<=|>=|==|!=|<|>)[ \t]*({AMOUNT})"
    r"[ \t]*\)?[ \t]*(?:is|=|->|→|:|evaluates to)[ \t]*(true|false)\b", re.I
)
CHANGE = re.compile(
    r"\b(?P<direction>reduce[sd]?|lower(?:s|ed)?|decrease[sd]?|increase[sd]?|raise[sd]?)\b"
    r"[^0-9.;\r\n]{0,65}?\bfrom[ \t]+(?P<before>" + AMOUNT + r")[ \t]+to[ \t]+(?P<after>" + AMOUNT + r")(?![0-9,])",
    re.I,
)
NEGATED = re.compile(r"(?:\b(?:not|never|cannot)|n['’]t)(?:[ \t]+\w+)?[ \t]*$", re.I)
LIMIT = 10**20
NUMERIC_FIELD = re.compile(
    rf"^\s*(?:[-*]\s*)?([a-z][\w -]{{0,48}}?)\s*[:=]\s*({AMOUNT})(?=\s*(?:$|[a-z]|[([]))", re.I
)


def contradictory_revision(answer: str) -> bool:
    """Reject drafts that retain incompatible labelled results alongside a correction."""
    if not re.search(r"\b(?:recalculat\w*|let me correct|correction|wait,|actually\b)", answer, re.I):
        return False
    fields = {}
    for line in MARKUP.sub("", answer[:32000]).splitlines():
        match = NUMERIC_FIELD.match(line)
        if match:
            name = match[1].casefold().replace("_", " ")
            value = Fraction(match[2])
            if fields.setdefault(name, value) != value:
                return True
    return False


def inconsistent_charge(answer: str) -> bool:
    """Check a denial of free service against a single explicit, zero-valued fee field."""
    text = MARKUP.sub("", answer[:32000]).casefold()
    for service in re.findall(
        r"\b(?:not|never|doesn['’]t|isn['’]t|cannot) (?:qualify for |eligible for |receive |get )?free ([a-z]{3,30})\b",
        text,
    ):
        amounts = re.findall(
            rf"(?m)^\s*(?:-\s*)?{service}[ _-](?:fee|charge|cost)\s*[:=]\s*({AMOUNT})\s*$", text)
        if amounts and all(Fraction(value) == 0 for value in amounts):
            return True
    return False


@dataclass(frozen=True)
class NumericGuard:
    path: str
    line: int
    variable: str
    comparison: str
    threshold: int
    target: str
    otherwise: int

    def describe(self):
        return (f"{self.path}:{self.line}  If {self.variable} {self.comparison} {self.threshold} "
                f"is false, the else branch sets {self.target} = {self.otherwise}.")


def numeric_guards(observed):
    """Read a narrow Python assignment pattern as syntax. Never execute the upload.

    A failed member of an AND is sufficient to determine the else branch.
    A successful member alone says nothing about the remaining conditions.
    """
    ops = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
    constants = defaultdict(list)
    candidates = []
    for path, lines in observed.items():
        if not path.endswith(".py"):
            continue
        for n, line in lines.items():
            match = re.fullmatch(r"([A-Z][A-Z0-9_]*)\s*=\s*(\d{1,15})\s*(?:#.*)?", line)
            if match:
                constants[match[1]].append(int(match[2]))
            if len(line) < 1024 and " if " in line and " else " in line and len(candidates) < 64:
                candidates.append((path, n, line.strip()))
    for path, n, line in candidates:
        try:
            statement, = ast.parse(line).body
        except (ValueError, SyntaxError, RecursionError):
            continue
        if not (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name) and isinstance(statement.value, ast.IfExp)):
            continue
        test, other = statement.value.test, statement.value.orelse
        if not isinstance(other, ast.Constant) or type(other.value) is not int:
            continue
        terms = test.values if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And) else [test]
        for term in terms:
            if not (isinstance(term, ast.Compare) and len(term.ops) == 1
                    and type(term.ops[0]) in ops and isinstance(term.left, ast.Name)):
                continue
            rhs = term.comparators[0]
            if isinstance(rhs, ast.Constant) and type(rhs.value) is int:
                threshold = rhs.value
            elif isinstance(rhs, ast.Name) and len(constants.get(rhs.id, [])) == 1:
                threshold = constants[rhs.id][0]
            else:
                continue
            yield NumericGuard(path, n, term.left.id, ops[type(term.ops[0])], threshold,
                               statement.targets[0].id, other.value)


def guard_feedback(answer, observed, references):
    """Check explicit, single-valued intermediate and result fields against cited guards."""
    text = MARKUP.sub("", answer[:32000])

    def labelled(field):
        label = re.escape(field).replace("_", "[_ ]")
        amounts = re.findall(rf"\b{label}\b[ \t]*(?:=|:|is)[ \t]*({AMOUNT})(?![\w.,]|\s*[+*/−×÷-])", text, re.I)
        values = {Fraction(value) for value in amounts}
        return values.pop() if len(values) == 1 else None

    for rule in numeric_guards(observed):
        if not any(ref["path"] == rule.path and ref["start"] <= rule.line <= ref["end"] for ref in references):
            continue
        operand = labelled(rule.variable)
        output = labelled(rule.target)
        if (operand is not None and output is not None and output != rule.otherwise
                and not COMPARISONS[rule.comparison](operand, rule.threshold)):
            return (f"{rule.describe()} Your stated {rule.variable} is {operand}, so that test fails. "
                    "Verify the input, choose the correct branch and recompute all affected values.")
    return ""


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
    if contradictory_revision(answer):
        return "The response gives conflicting results for the same field. Return only the final corrected values."
    if inconsistent_charge(answer):
        return ("The explanation denies free service while the matching charge is zero. Recheck the "
                "condition and explain the actual charge without making unsupported eligibility claims.")
    normalized = MARKUP.sub("", answer[:32_000]).translate(ALIASES)
    for line in normalized.splitlines():
        line = LIST_MARKER.sub("", line, count=1)
        for comparison in COMPARISON.finditer(line.replace("≤", "<=").replace("≥", ">=")):
            a, op, b, verdict = comparison.groups()
            prefix = comparison.string[:comparison.start()]
            if re.search(r"(?:[+\-*/%<>]|\bnot|\band|\bor|&&|\|\|)\s*\(?\s*$", prefix, re.I):
                continue
            expected = COMPARISONS[op](Fraction(a), Fraction(b))
            if expected != (verdict.lower() == "true"):
                return f"{a} {op} {b} is {expected}. Check the chosen branch and recompute its outputs."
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
