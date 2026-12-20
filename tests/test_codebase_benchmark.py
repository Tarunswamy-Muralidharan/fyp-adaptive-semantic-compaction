"""Regression checks for citation and evidence scoring in the matched benchmark."""

from eval.codebase_benchmark import CASES, canonical_citations, score


def test_single_file_line_labels_count_as_citations():
    case = next(c for c in CASES if c.name == "loan-limits")
    result = {
        "answer": "Both are in rules.mjs.\nThe open-loan limit is 3 (line 1).\n"
                  "The late-fee cap is 100 (line 2).",
        "sources": [{"path": "library-loans/rules.mjs", "start": 1, "end": 2}],
        "lookup_status": "answered",
    }
    assert score(case, result) == []
    result["sources"][0]["end"] = 1
    assert score(case, result) == ["missing citation through rules.mjs:2"]


def test_line_only_label_stays_unresolved_with_multiple_named_files():
    text = "See alpha.py and beta.py. It is assigned on line 7."
    assert canonical_citations(text) == text


def test_citing_a_correct_row_does_not_cancel_an_incorrect_row():
    case = next(c for c in CASES if c.name == "shuttle-waitlist")
    result = {"answer": "Waitlist. Short by 2 (routes.csv:5, routes.csv:6, booking.py:16).",
              "sources": [{"path": name, "start": line, "end": line} for name, line in case.refs]}
    assert "extra conflicting row for routes.csv" in score(case, result)


def test_numeric_expression_is_not_mistaken_for_missing_result():
    case = next(c for c in CASES if c.name == "shuttle-waitlist")
    result = {"answer": "Waitlist. Short by: 4 − 2 = 2 seats (routes.csv:6, booking.py:16).",
              "sources": [{"path": name, "start": line, "end": line} for name, line in case.refs]}
    assert score(case, result) == []
    result["answer"] = result["answer"].replace("4 − 2", "4 − 1")
    assert "incorrect or contradictory arithmetic" in score(case, result)


def test_a_correct_inventory_requires_the_requested_read_receipts():
    case = next(c for c in CASES if c.name == "long-read-settings")
    result = {
        "answer": "The limit is 50000 at local_python_executor.py:75. "
                  "The action is action_is_effective at env.py:23. "
                  "The tag is test at eval_main.py:20. "
                  "The cache schema is v2.2 at analysis_utils.py:44.",
        "sources": [{"path": name, "start": line, "end": line} for name, line in case.refs],
        "read_lines": {name: list(range(1, 121)) for name, _ in case.refs},
    }
    assert score(case, result) == []
    result["read_lines"]["env.py"].remove(120)
    assert score(case, result) == ["unread requested page in env.py"]
