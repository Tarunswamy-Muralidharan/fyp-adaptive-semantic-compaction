from pathlib import Path

import pytest

from demo import codebase_jev
from demo.codebase_jev import literal_candidates, try_jev_lookup


@pytest.mark.parametrize(
    "replacement",
    [
        "del MAX_LOAD",
        "from factory import current as MAX_LOAD",
        "class MAX_LOAD:\n    pass",
        "from factory import *",
    ],
)
def test_python_literal_omits_rebound_names(tmp_path, replacement):
    (tmp_path / "settings.py").write_text(f"MAX_LOAD = 10\n{replacement}\n", encoding="utf-8")
    assert literal_candidates(tmp_path, "What is MAX_LOAD?") == []


def test_literal_keeps_physical_line_numbers(tmp_path):
    (tmp_path / "settings.py").write_text('"""One\u2028logical line"""\nMAX_LOAD = 10\n', encoding="utf-8")
    fact, = literal_candidates(tmp_path, "What is MAX_LOAD?")
    assert fact.source() == {"path": "settings.py", "start": 2, "end": 2, "excerpt": "2  MAX_LOAD = 10"}


def test_guard_handles_conflicts_and_explicit_locations(tmp_path):
    (tmp_path / "defaults.py").write_text("MAX_LOAD = 10\n", encoding="utf-8")
    (tmp_path / "overrides.py").write_text("MAX_LOAD = int(input())\nOLD_MAX_LOAD = 7\n", encoding="utf-8")
    (tmp_path / "main.py").write_text("from defaults import MAX_LOAD\n", encoding="utf-8")
    assert literal_candidates(tmp_path, "What is MAX_LOAD?") == []
    assert literal_candidates(tmp_path, "What is MAX_LOAD in overrides.py?") == []
    assert literal_candidates(tmp_path, "What is MAX_LOAD in missing.py?") == []
    assert literal_candidates(tmp_path, "What is MAX_LOAD in missing.go?") == []
    assert literal_candidates(tmp_path, "What is MAX_LOAD in .env?") == []
    assert literal_candidates(tmp_path, "What is app.MAX_LOAD?") == []
    assert literal_candidates(tmp_path, "Compare MAX_LOAD and OLD_MAX_LOAD.") == []
    fact, = literal_candidates(tmp_path, "What is MAX_LOAD in ./defaults.py?")
    assert (fact.value, fact.path) == ("10", "defaults.py")


def test_explicit_basename_requires_one_matching_file(tmp_path):
    for folder, contents in (("worker", "MAX_LOAD = 10\n"), ("client", "CHUNK_SIZE = 20\n")):
        subdir = tmp_path / folder
        subdir.mkdir()
        (subdir / "settings.py").write_text(contents, encoding="utf-8")
    assert literal_candidates(tmp_path, "What is MAX_LOAD in settings.py?") == []
    fact, = literal_candidates(tmp_path, r"What is MAX_LOAD in worker\settings.py?")
    assert (fact.path, fact.value) == ("worker/settings.py", "10")


@pytest.mark.parametrize(
    "source",
    [
        "export const MAX_LOAD = 010;\n",
        "export const MAX_LOAD = 9007199254740993;\n",
        "export const MAX_LOAD = 10;\nfunction MAX_LOAD() {}\n",
    ],
)
def test_js_ambiguous_numeric_or_redeclared_literals_are_omitted(tmp_path: Path, source: str):
    (tmp_path / "settings.mjs").write_text(source, encoding="utf-8")
    assert literal_candidates(tmp_path, "What is MAX_LOAD?") == []


def test_uncertain_question_refers_to_no_candidate_without_provider(tmp_path, monkeypatch):
    (tmp_path / "settings.py").write_text("MAX_LOAD = 10\n", encoding="utf-8")

    def unexpected(*args):
        pytest.fail("A missing explicit constant must not trigger a provider call.")

    monkeypatch.setattr("demo.codebase_jev.select_literal", unexpected)
    result = try_jev_lookup("fake-key", tmp_path, "What is HARD_MAX_LOAD?", [])
    assert result["answer"] is None
    assert result["jev_calls"] == 0


@pytest.mark.parametrize(
    "question",
    [
        "How many cents is the delivery fee?",
        "What percentage is the weekend fare surcharge?",
        "What distance in miles is defined as the long trip cutoff?",
        "What's the timeout in milliseconds?",
    ],
)
def test_unproven_units_require_full_source_lookup(tmp_path, question):
    (tmp_path / "settings.py").write_text(
        "DELIVERY_FEE = 45\nWEEKEND_SURCHARGE = 10\nLONG_TRIP_KM = 10\nTIMEOUT_SECONDS = 20\n",
        encoding="utf-8",
    )
    assert literal_candidates(tmp_path, question) == []


def test_declared_unit_preserves_quick_lookup(tmp_path):
    (tmp_path / "settings.py").write_text("LONG_TRIP_KM = 10\n", encoding="utf-8")
    fact, = literal_candidates(tmp_path, "What distance in kilometers defines a long trip?")
    assert (fact.name, fact.value) == ("LONG_TRIP_KM", "10")


@pytest.mark.parametrize("mode", ["accept", "read_more", "low_score", "foreign_source", "duplicate", "coverage"])
def test_multiple_lookups_publish_only_when_all_clauses_are_covered(tmp_path, monkeypatch, mode):
    (tmp_path / "limits.py").write_text("MAX_WIDGETS = 7\nMAX_LOANS = 3\n", encoding="utf-8")
    requests = []

    def request(key, question, ids, questions):
        requests.append(list(questions))
        source_for = {fact.name: ident for ident, fact in ids.items()}
        first = source_for["MAX_WIDGETS"]
        second = source_for["MAX_LOANS"]
        if mode == "duplicate":
            second = first
        elif mode in {"read_more", "foreign_source"}:
            second = "read_more" if mode == "read_more" else "source_999"

        def verdict(choice, score=1):
            return {"choice": choice, "probabilities": {choice: score}}

        return {"coverage": verdict("read_more" if mode == "coverage" else "independent"),
                "part_1": verdict(first),
                "part_2": verdict(second, .7 if mode == "low_score" else 1)}, 700, 0.0001

    monkeypatch.setattr(codebase_jev, "request_decisions", request)
    result = try_jev_lookup("fake-key", tmp_path, "What is the maximum number of widgets? What is the maximum number of loans?", [])
    assert requests == [["coverage", "part_1", "part_2"]]
    assert result["jev_calls"] == 1 and result["total_tokens"] == 700
    if mode == "accept":
        assert [item["start"] for item in result["sources"]] == [1, 2]
        assert "MAX_WIDGETS as 7" in result["answer"] and "MAX_LOANS as 3" in result["answer"]
        assert result["model_calls"] == 0
    else:
        assert result["lookup_status"] == "read_more" and result["answer"] is None


def test_missing_batch_literal_routes_to_agent_without_a_partial_value(tmp_path, monkeypatch):
    (tmp_path / "limits.py").write_text("MAX_WIDGETS = 7\n", encoding="utf-8")
    monkeypatch.setattr(codebase_jev, "select_batch", lambda *args: pytest.fail("incomplete lookup called Jev"))
    result = try_jev_lookup("fake-key", tmp_path, "What is MAX_WIDGETS? What is MAX_LOANS?", [])
    assert result["answer"] is None and result["jev_calls"] == 0
