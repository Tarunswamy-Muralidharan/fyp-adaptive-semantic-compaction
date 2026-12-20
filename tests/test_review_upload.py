"""Regression tests for upload fidelity and the live file question path."""

import io
import json
import zipfile

import pytest

from demo.codebase import ChatError, CodeTools, answer_question, import_files
from demo.codebase_arithmetic import arithmetic_error, guard_feedback, numeric_guards
from demo.codebase_review import ReviewResult
from demo.codebase_snapshot import document_read_hints
from demo.codebase_verified import (document_citation_feedback, related_lines,
                                    script_citation_feedback, verify_answer)
from eval.review_readiness import make_fixtures
from harness.llm import LLMResult


@pytest.fixture(scope="module")
def fixtures(tmp_path_factory):
    return make_fixtures(tmp_path_factory.mktemp("review-inputs"))


def test_document_bundle_keeps_sources_and_explains_skips(fixtures, tmp_path, monkeypatch):
    from demo import file_extract

    monkeypatch.setattr(file_extract, "recognize", lambda *args: "Synthetic scan line")
    details = []
    paths, skipped = import_files(tmp_path, [("review.zip", fixtures["packet"].read_bytes())], details)
    assert skipped == 0
    assert len(paths) == 7
    expected = {
        "agenda.pdf": "[Page 1] Orchid workshop: Maple Hall",
        "equipment.docx": "[Block 2, table row 2] Loaner projector | PROJ-672",
        "showcase.pptx": "[Slide 1] Venue: Studio Cedar",
        "supplies.xlsx": "[Sheet Allocation, row 2] A=Orbit Team | B=19",
        "contacts.csv": "AV desk,4816",
        "cabinet.png": "[Image, OCR] Synthetic scan line",
        "volunteer-scan.pdf": "[Page 1, OCR] Synthetic scan line",
    }
    for path, text in expected.items():
        assert text in (tmp_path / path).read_text(encoding="utf-8")
    assert all(item["status"] == "extracted" for item in details)
    corrupt = []
    with pytest.raises(ChatError, match="No readable files were found"):
        import_files(tmp_path, [("invalid.pdf", b"invalid")], corrupt)
    assert corrupt[0]["status"] == "skipped"


def test_regular_file_chat_resolves_follow_up_and_cites_exact_extracted_line(tmp_path):
    filename = "review agenda.pdf"
    (tmp_path / filename).write_text("[Page 2] Check-in for Orchid is 10:40 AM.\n", encoding="utf-8")

    class Client:
        def complete(self, messages, **kwargs):
            assert "Current question:" in messages[1]["content"]
            assert "Which workshop?" in messages[1]["content"]
            return LLMResult("Check-in is 10:40 AM on page 2 (`review agenda.pdf:1`).", [], 110, 30, "stop")

    result = answer_question(Client(), {}, tmp_path, "When is check-in?",
                             [("Which workshop?", "Orchid.")], lambda *args: None, file_chat=True)
    assert result["review_status"] == "citations_checked"
    assert result["sources"] == [
        {"path": filename, "start": 1, "end": 1, "excerpt": "1  [Page 2] Check-in for Orchid is 10:40 AM."}
    ]


def test_regular_file_chat_reports_missing_evidence_without_a_source(tmp_path):
    (tmp_path / "agenda.txt").write_text("Workshop: Orchid\n", encoding="utf-8")

    class Client:
        def complete(self, messages, **kwargs):
            return LLMResult("INSUFFICIENT_EVIDENCE", [], 100, 10, "stop")

    result = answer_question(Client(), {}, tmp_path, "What is the director's passport number?",
                             [], lambda *args: None, file_chat=True)
    assert result["answer_status"] == "insufficient_evidence"
    assert result["sources"] == []


def test_document_value_checks_the_cited_line():
    observed = {"showcase.pptx": {1: "[Slide 1] Evening Showcase", 2: "[Slide 1] Venue: Studio Cedar"}}
    question = "Where is the Evening Showcase?"
    answer = "The venue is Studio Cedar (`showcase.pptx:1`)."
    refs = [{"path": "showcase.pptx", "start": 1, "end": 1}]
    assert "`showcase.pptx:2`" in document_citation_feedback(answer, question, observed, refs)
    refs[0].update(start=2, end=2)
    assert document_citation_feedback(answer, question, observed, refs) == ""


def test_named_command_requires_the_invoked_script_as_evidence():
    observed = {"repo/main.py": {12: "make_order()"}, "repo/billing.py": {15: "def make_order(): ..."}}
    question = "What happens when I run python main.py --member?"
    assert "repo/main.py" in script_citation_feedback(question, observed, [{"path": "repo/billing.py"}])
    assert script_citation_feedback(question, observed, [{"path": "repo/main.py"}]) == ""


def test_price_citation_must_include_the_actual_json_value():
    observed = {"menu.json": {2: '  "latte": 180,', 4: '  "sandwich": 240,', 5: '  "tea": 80'}}
    answer = "A latte costs 180 and a sandwich costs 240 (`menu.json:2`, `menu.json:5`)."
    refs = [{"path": "menu.json", "start": n, "end": n} for n in (2, 5)]
    assert "`menu.json:4`" in document_citation_feedback(answer, "What are the prices?", observed, refs)


def zipped(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, value in entries.items():
            archive.writestr(name, value)
    return stream.getvalue()


def test_mixed_archives_have_namespaces_and_share_limits(tmp_path, monkeypatch):
    bundle = zipped({"src/app.py": "value = 1", ".env": "excluded", "old.zip": b"nested"})
    parts = [("one.zip", bundle), ("dir/two.zip", bundle), ("brief.txt", b"Hello")]
    paths, skipped = import_files(tmp_path, parts)
    assert paths == ["brief.txt", "dir/two/src/app.py", "one/src/app.py"] and skipped == 4
    monkeypatch.setattr("demo.codebase.MAX_FILES", 6)
    with pytest.raises(ChatError, match="entries"):
        import_files(tmp_path, parts)
    with pytest.raises(ChatError, match="invalid file path"):
        import_files(tmp_path, [("bad.zip", zipped({"../app.py": "x"})), ("brief", b"x")])


def test_lookup_finds_a_late_definition_and_read_only_records_whole_lines(tmp_path):
    file = tmp_path / "utility.py"
    file.write_text("# cached settings\n" * 600 + "def compute_due(date):\n    return date\n" + "x" * 15000,
                    encoding="utf-8")
    hints = json.loads(document_read_hints(tmp_path, "How does compute_due work?"))
    assert hints[0] == {"path": "utility.py", "offset": 598, "limit": 40}
    text = CodeTools(tmp_path).read_file("/utility.py", 600)
    assert "602|    return date" in text and "603|" not in text
    assert "Read limit reached" in text


def test_links_unique_declarations_rows_and_prices_only():
    observed = {"main.py": {1: 'basket = {"pear": 2}', 2: "if count >= LIMIT: return FEE"},
                "data.json": {7: '"pear": 21,'}, "rules.py": {3: "LIMIT = 20", 4: "FEE = 10"},
                "old.py": {4: "FEE = 99"}, "rows.csv": {2: "NORTH,5", 3: "SOUTH,10"}}
    refs = [{"path": "main.py", "start": 1, "end": 2}]
    assert related_lines("How much on NORTH?", "21 * 2 = 42", observed, refs) == [
        ("data.json", 7), ("rows.csv", 2), ("rules.py", 3)]
    assert related_lines("Northeast", "main.py:21", observed, refs) == [("rules.py", 3)]


def check_draft(text, observed, *, key="", client=None, question="Where is the event?"):
    result = {"answer": text, "total_tokens": 100, "model_calls": 1, "peak_tokens": 90}
    return verify_answer(client, key, question, result, observed, lambda _: None, file_chat=True)


def test_document_label_and_unique_value_both_reach_source_panel():
    observed = {"ticket.pdf": {1: "[Page 7, OCR] Gate code", 2: "[Page 7, OCR] AX-483"}}
    result = check_draft("Use AX-483 (ticket.pdf:1)", observed, question="What is the gate code?")
    assert "Page 7" in result["answer"]
    assert {s["start"] for s in result["sources"]} == {1, 2}
    assert "Page 7" not in check_draft("Use AX-483 (ticket.txt:1)", {"ticket.txt": observed["ticket.pdf"]})["answer"]


def test_review_limits_send_cited_excerpts_without_unseen_or_distant_lines(monkeypatch):
    def review(key, question, draft, evidence):
        lines = " ".join(evidence)
        assert "hall opens" in lines and "Tuesday" in lines and "outside" not in lines
        return ReviewResult("accepted", "passed", tokens=127, calls=1)

    monkeypatch.setattr("demo.codebase_verified.review_answer", review)
    result = check_draft("The hall opens Tuesday (info.txt:500)",
                         {"info.txt": {1: "outside" * 3600, 499: "hall opens", 500: "Tuesday"}}, key="fake")
    assert result["review_scope"] == "cited_excerpts"
    assert result["total_tokens"] == 227 and result["jev_calls"] == 1


def test_missing_named_price_inputs_trigger_repair_before_release():
    class Client:
        def complete(self, messages, **kwargs):
            assert "prices.json:2" in messages[-1]["content"]
            return LLMResult("Total: 4 + 3 = 7 (code.py:1)", [], 10, 20, "stop")

    result = check_draft("Total: 9 (code.py:1)", {"code.py": {1: "sum(prices)"},
                          "prices.json": {2: '"pear": 4,', 3: '"apple": 3'}},
                         client=Client(), question="Total for one pear and one apple?")
    assert result["repair_calls"] == 1 and "7" in result["answer"]
    assert len(result["sources"]) == 3


@pytest.mark.parametrize(("trace", "wrong"), [
    ("20 < 20 is true", True), ("-5 >= 2 = true", True), ("3 <= 3 is false", True),
    ("3 ≤ 3 → True", False), ("2 + 2 < 3 is false", False), ("1,000 > 42 is true", False),
])
def test_explicit_branch_traces(trace, wrong):
    assert bool(arithmetic_error(trace)) is wrong


def test_repair_must_fix_wrong_csv_citation_instead_of_appending_a_second_one():
    class Client:
        def complete(self, messages, **kwargs):
            assert "named data row is teams.csv:3" in messages[-1]["content"]
            return LLMResult("Pine has 3 members (teams.csv:3)", [], 20, 10, "stop")

    result = check_draft("Pine has 3 members (teams.csv:2)",
                         {"teams.csv": {1: "club,members", 2: "Basil,12", 3: "Pine,3"}},
                         question="How many members does Pine have?", client=Client())
    assert result["repair_calls"] == 1
    assert [s["start"] for s in result["sources"]] == [3]


def test_conditional_amounts_need_working_and_citation_ranges_are_not_subtraction():
    class Client:
        def complete(self, messages, **kwargs):
            assert "after all adjustments" in messages[-1]["content"]
            return LLMResult("40 - 8 = 32. 32 < 35 is true, so fee: 5 and total: 37 (pay.py:2-3).",
                             [], 20, 10, "stop")

    result = check_draft("fee: 0\ntotal: 32\npay.py:2-3",
                         {"pay.py": {2: "fee = 5 if adjusted < 35 else 0", 3: "total = adjusted + fee"}},
                         question="What is the fee and total?", client=Client())
    assert result["repair_calls"] == 1 and "total: 37" in result["answer"]


def test_conflicting_self_correction_is_rejected():
    assert arithmetic_error("Total: 15\nWait, recalculating.\nTotal: 17")
    assert not arithmetic_error("Morning\nTotal: 15\nEvening\nTotal: 17")
    assert arithmetic_error("Does not qualify for free shipping.\nshipping_cost: 0")
    assert not arithmetic_error("Does not qualify for free shipping.\nshipping_cost: 10\nhandling_fee: 0")


def test_numeric_guard_false_component_of_and_forces_else_but_true_is_inconclusive():
    observed = {"limits.py": {1: "CAP = 120"},
                "calc.py": {5: "bonus = SPECIAL if eligible and balance < CAP else 0"}}
    refs = [{"path": "calc.py", "start": 5, "end": 5}]
    assert "bonus = 0" in guard_feedback("balance = 120\nbonus: 25", observed, refs)
    assert not guard_feedback("balance = 110\nbonus: 0", observed, refs)
    assert not guard_feedback("balance = 120\nbonus: 25", observed, [])
    assert not arithmetic_error('mode == "paid" and 110 < 120 is false')
    observed["limits.py"][2] = "CAP = 180"
    assert not list(numeric_guards(observed))


@pytest.mark.parametrize("expression", ["flag or score < 5", "f(score) < 5", "score < get_max()", "0 < score < 5"])
def test_numeric_guard_skips_complex_terms(expression):
    assert not list(numeric_guards({"a.py": {1: f"value = 3 if {expression} else 0"}}))
