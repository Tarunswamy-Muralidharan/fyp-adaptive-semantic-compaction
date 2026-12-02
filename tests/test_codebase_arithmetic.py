"""Arithmetic regressions for grounded answer review."""

import pytest

from demo.codebase_arithmetic import arithmetic_error


@pytest.mark.parametrize(
    ("draft", "correct"),
    [
        ("The subtotal is 180 + 240 + 160 = 600.", "580"),
        ("Subtotal = `180 + 240 + 160 = 600`", "580"),
        ("| Tea (×2) | 80 × 2 = 180 |", "160"),
        ("**645 * 10 // 100 = 65**", "64"),
        ("`min(150,100) = 150`", "100"),
        ("The result is 25 * max(100,150) = 2500", "3750"),
        ("The cost is ₹1,000 + ₹20 = **₹1,200**", "1020"),
        ("The outcome is 45 − 22 = 42.", "23"),
        ("The split is 1 / 3 = 0.", "1/3"),
        ("- 180 + 240 + 160 = 600, so no delivery fee.", "580"),
    ],
)
def test_arithmetic_flags_clear_numeric_errors(draft, correct):
    assert f"gives {correct}." in arithmetic_error(draft)


@pytest.mark.parametrize(
    "draft",
    [
        "2 × 80 = 160",
        "645 * 10 // 100 = 64",
        "The cap is min(150, 100) = 100.",
        "The difference is 0.3 - 0.2 = 0.1.",
        "Divide 1 ÷ 3 = 0.33.",
        "The discount is 645 * 10 / 100 = 64 (rounded down).",
        "The total is discount + 180 + 240 = 600.",
        "The total is HTTP_COST_180 + 240 + 160 = 600.",
        "fee = base + (2 * 3) = cost",
        "180 + 240 + 160 =",
        "180 + 240 + 160 = …",
        "The cost is 180 + 240 + 160 = 5xx.",
        "Use 2 * 3 == 7 to compare.",
        "Skip process.argv and `__import__('os').system('whoami') = 1`.",
        "The dates are 2026-08-19 = 2026-08-19.",
        "Clause 1. 80 × 2 = 160.",
        "> - 180 + 240 + 160 = 580.",
    ],
)
def test_arithmetic_does_not_flag_valid_or_symbolic_expressions(draft):
    assert arithmetic_error(draft) is None


def test_change_descriptions_agree_with_the_numbers():
    assert "unchanged" in arithmetic_error("The cap reduces the fee from 50 to 50.")
    assert "direction" in arithmetic_error("The rate increased from 10 to 5.")
    assert arithmetic_error("The cap does not reduce the fee from 50 to 50.") is None
    assert arithmetic_error("The cap reduces the fee from 150 to 100.") is None
