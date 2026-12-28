import io
import json
import stat
import threading
import zipfile
from types import SimpleNamespace
from urllib.error import URLError

import pytest

from demo import codebase, codebase_jev, codebase_verified
from demo.codebase_review import ReviewResult
from harness.llm import LLMResult


def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, contents in files:
            archive.writestr(name, contents)
    return buffer.getvalue()


def test_upload_preserves_code_paths_and_skips_secrets_and_symlinks(tmp_path):
    link = zipfile.ZipInfo("repo/src/escape.py")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    src = make_zip([
        ("repo/src/module.py", "RATE = 13\n"),
        ("repo/.env", "SECRET=example"),
        ("repo/node_modules/dep/index.js", "console.log('dependency');"),
        ("repo/icon.png", b"\0\x01\xff"),
        (link, "outside.py"),
    ])

    files, skipped = codebase.import_files(tmp_path, [("repo.zip", src)])

    assert files == ["repo/src/module.py"]
    assert skipped == 4
    assert (tmp_path / "repo/src/module.py").read_text() == "RATE = 13\n"
    assert not (tmp_path / "repo/src/escape.py").exists()


@pytest.mark.parametrize("bad_path", ["../escape.py", "C:/escape.py", "src\\..\\escape.py", "/root.py", "src/NUL.py"])
def test_upload_rejects_paths_that_are_not_safe_relative_paths(tmp_path, bad_path):
    archive = make_zip([(bad_path, "print('example')")])

    with pytest.raises(codebase.ChatError, match="invalid file path"):
        codebase.import_files(tmp_path, [("repo.zip", archive)])


def test_code_tools_only_read_uploaded_files_and_search_literally(tmp_path):
    (tmp_path / "sample.py").write_text("def check():\n    return 'a[b]'\n")
    tools = codebase.CodeTools(tmp_path)

    assert tools.dispatch("grep", {"pattern": "a[b]"})[0].startswith("sample.py:2:")
    assert tools.dispatch("read_file", {"path": "../file.py"})[1] != 0
    assert tools.dispatch("write_file", {"path": "created.py", "content": "x"})[1] != 0
    assert tools.dispatch("shell", {"command": "dir"})[1] != 0
    assert not (tmp_path / "created.py").exists()


def tool_call(tool, **args):
    return {"id": "123456789", "function": {"name": tool, "arguments": json.dumps(args)}}


def test_codebase_answer_uses_follow_up_context_and_c4(tmp_path):
    sources = ["settings.py", "worker.py", "other.py"]
    for i, name in enumerate(sources):
        text = f"CONFIG_VALUE_{i} = {7 + i}\n" + ("# project details\n" * 96)
        (tmp_path / name).write_text(text)
    replies = [
        LLMResult("", [tool_call("read_file", path=name)], 100, 5, "tool_calls")
        for name in sources
    ]
    replies.append(LLMResult("The value is 7 in settings.py:1.", [], 180, 12, "stop"))

    class Client:
        def complete(self, messages, tools, *, attempts):
            assert "Earlier question" in messages[1]["content"]
            assert {item["function"]["name"] for item in tools} == codebase.ALLOWED_TOOLS
            return replies.pop(0)

    progress = []
    result = codebase.answer_question(
        Client(), {}, tmp_path, "What is the value?", [("Earlier question", "Earlier answer")],
        lambda events, peak, total, compact: progress.append((len(events), compact)),
    )

    assert [entry["path"] for entry in result["sources"]] == sources
    assert result["sources"][0]["excerpt"].startswith("1  CONFIG_VALUE_0 = 7")
    assert result["model_calls"] == 4
    assert result["total_tokens"] == 507
    assert result["compactions"] >= 1
    assert progress[-1][0] == 3


def test_no_answer_is_displayed_without_a_successful_file_read(tmp_path, monkeypatch):
    monkeypatch.setattr(codebase, "MAX_TURNS", 2)

    class Client:
        def complete(self, messages, tools, *, attempts):
            return LLMResult("A confident guess", [], 10, 5, "stop")

    with pytest.raises(codebase.ChatError, match="grounded answer"):
        codebase.answer_question(Client(), {}, tmp_path, "What does it do?", [], lambda *a: None)


def test_jev_candidates_exclude_reassigned_and_ambiguous_constants(tmp_path):
    (tmp_path / "settings.py").write_text(
        "MAX_LOANS: int = (\n    3\n)\nMAX_LIMIT = 4\nif flag:\n    MAX_LIMIT = 6\n"
    )
    (tmp_path / "other.mjs").write_text("export const ZOOM_LEVEL = 5;\n")
    (tmp_path / "fake.mjs").write_text("/*\nconst GHOST_VALUE = 6;\n*/\n")
    (tmp_path / "more.py").write_text("MIN_THREADS = 9\n")
    (tmp_path / "more.mjs").write_text("const MIN_THREADS = 8;\n")

    loan, = codebase_jev.literal_candidates(tmp_path, "MAX_LOANS")
    assert (loan.value, loan.source()["start"], loan.source()["end"]) == ("3", 1, 3)
    other, = codebase_jev.literal_candidates(tmp_path, "ZOOM_LEVEL")
    assert (other.path, other.value) == ("other.mjs", "5")
    assert all(fact.name != "MAX_LIMIT" for fact in codebase_jev.literal_candidates(tmp_path, "MAX_LIMIT"))
    assert codebase_jev.literal_candidates(tmp_path, "GHOST_VALUE") == []
    assert codebase_jev.literal_candidates(tmp_path, "MIN_THREADS") == []


@pytest.mark.parametrize("decision", ["accepted", "low confidence", "unavailable", "opted out", "lookup only"])
def test_jev_route_preserves_grounded_fallback(decision, monkeypatch):
    chats = codebase.CodebaseChats()
    archive = make_zip([("settings.py", "MAX_WIDGETS = 7\n")])
    body = (
        b'--test\r\nContent-Disposition: form-data; name="files"; filename="code.zip"\r\n'
        b"Content-Type: application/zip\r\n\r\n" + archive + b"\r\n--test--\r\n"
    )
    ident = chats.upload("multipart/form-data; boundary=test", body)["id"]
    monkeypatch.setenv("OPENROUTER_API_KEY", "fake-test-key")
    agent_calls = []
    decisions = []

    def select(_, question, candidates):
        decisions.append(question)
        if decision == "unavailable":
            raise URLError("connection failed")
        return {"candidate": candidates[0], "probability": .99 if decision == "accepted" else .3,
                "tokens": 100, "cost": .001}

    def create_client(*, live):
        assert live
        agent_calls.append(True)
        return SimpleNamespace(client=SimpleNamespace(close=lambda: None)), {}

    def answer(_, cfg, root, question, previous, update, *, review_key, review_update, file_chat, **kwargs):
        assert file_chat
        assert review_key == ("fake-test-key" if not previous and decision != "lookup only" else "")
        update([], 200, 220, 1)
        if kwargs.get("context_update"):
            kwargs["context_update"]({"stage": "done", "result": {"answer": "Agent answer"}})
        return {"answer": "Agent answer", "model_calls": 2, "total_tokens": 220}

    monkeypatch.setattr(codebase_jev, "select_literal", select)
    monkeypatch.setattr(codebase, "create_client", create_client)
    monkeypatch.setattr(codebase, "answer_question", answer)
    # Keep the test synchronous while exercising the service worker and session state.
    monkeypatch.setattr(threading, "Thread", lambda target, daemon: SimpleNamespace(start=target))
    try:
        chats.ask(ident, "What is the maximum number of widgets?", use_jev=decision != "opted out",
                  review_jev=decision != "lookup only")
        result = chats.status(ident)
        assert result["status"] == "done"
        if decision == "accepted":
            assert "MAX_WIDGETS as 7 in settings.py:1" in result["answer"]
            assert result["sources"][0]["excerpt"] == "1  MAX_WIDGETS = 7"
            assert result["model_calls"] == 0 and agent_calls == []
            assert result["total_tokens"] == 100
        else:
            assert result["answer"] == "Agent answer"
            assert agent_calls == [True]
            assert result["total_tokens"] == (320 if decision in {"low confidence", "lookup only"} else 220)
        assert len(decisions) == (0 if decision == "opted out" else 1)

        chats.ask(ident, "And what about MAX_WIDGETS?", use_jev=True)
        followup = chats.status(ident)
        assert followup["answer"] == "Agent answer"
        assert "lookup_status" not in followup
        assert len(decisions) == (0 if decision == "opted out" else 1)
    finally:
        chats.remove(ident)


@pytest.mark.parametrize("outcome", ["accepted", "repaired", "unverified", "unavailable"])
def test_jev_checks_fallback_without_publishing_rejected_drafts(outcome, tmp_path, monkeypatch):
    (tmp_path / "fees.py").write_text("# Fees\nMEMBER_TOTAL = 626\n", encoding="utf-8")
    monkeypatch.setattr(codebase, "source_snapshot", lambda *_: None)
    correct = "The total is 626 in `fees.py:2`."
    wrong = "The total is 210 in `fees.py:2`."
    draft = correct if outcome in {"accepted", "unavailable"} else wrong
    replies = [
        LLMResult("", [tool_call("read_file", path="fees.py")], 30, 5, "tool_calls"),
        LLMResult(draft, [], 60, 10, "stop"),
    ]
    if outcome in {"repaired", "unverified"}:
        replies.append(LLMResult(correct if outcome == "repaired" else wrong, [], 120, 12, "stop"))

    class Client:
        def complete(self, messages, tools, *, attempts):
            if len(replies) == 1 and outcome in {"repaired", "unverified"}:
                assert tools is None
                assert "2|MEMBER_TOTAL = 626" in messages[1]["content"]
                assert "Apply the member conditions." in messages[1]["content"]
            return replies.pop(0)

    checked = []

    def review(key, question, answer, observations):
        assert key == "test-key"
        assert observations == ["fees.py:\n1|# Fees\n2|MEMBER_TOTAL = 626"]
        checked.append(answer)
        if outcome == "unavailable":
            return ReviewResult("unavailable", "timeout", calls=1)
        if answer == correct:
            return ReviewResult("accepted", "passed", tokens=50, calls=1)
        return ReviewResult("retry", "conditions", "Apply the member conditions.", tokens=50, calls=1)

    monkeypatch.setattr(codebase_verified, "review_answer", review)
    progress = []
    result = codebase.answer_question(
        Client(), {}, tmp_path, "What is the total for a member?", [],
        lambda *args: None, review_key="test-key", review_update=lambda state: progress.append(dict(state)),
    )
    assert result["review_status"] == outcome
    assert all("answer" not in update for update in progress)
    if outcome in {"repaired", "accepted"}:
        assert result["answer"] == correct
        assert result["sources"] == [{"path": "fees.py", "start": 2, "end": 2, "excerpt": "2  MEMBER_TOTAL = 626"}]
    else:
        assert "answer" not in result
    if outcome in {"repaired", "unverified"}:
        assert result["repair_calls"] == 1 and result["model_calls"] == 3
        assert result["total_tokens"] == 337
        assert len(checked) == 2
    else:
        assert result["repair_calls"] == 0 and result["model_calls"] == 2
        assert len(checked) == 1


def test_checked_sources_reject_unread_lines_and_ambiguous_paths():
    read = {"a/config.py": {1: "A = 1", 3: "C = 3"}, "b/config.py": {1: "A = 2"}}
    assert codebase_verified.cited_sources("See `config.py:1`.", read) == []
    assert codebase_verified.cited_sources("See `a/config.py:1-3`.", read) == []
    assert codebase_verified.cited_sources("See `a/config.py:1` and `missing.py:1`.", read) == []
    assert codebase_verified.cited_sources("See `a/config.py:3`.", read)[0]["excerpt"] == "3  C = 3"
    assert codebase_verified.cited_sources("See a/config.py:3845 and `a/config.py:3`.", read) == []
    read["a/config.py"][2] = "B = 2"
    assert codebase_verified.cited_sources("See a/config.py:1‑3.", read)[0]["end"] == 3
    assert codebase_verified.cited_sources("See line 3 of `a/config.py`.", read)[0]["start"] == 3
    assert codebase_verified.cited_sources("See `a/config.py` (line 2).", read)[0]["start"] == 2
    assert codebase_verified.cited_sources("See line 99 of `a/config.py` and a/config.py:1.", read) == []


def test_review_checks_for_unsupported_currency():
    assert codebase_verified.unsupported_currency("The fee is presumably dollars.", "MAX_LATE_FEE = 100")
    assert codebase_verified.unsupported_currency("Total $100", 'const message = `Amount $value`')
    assert not codebase_verified.unsupported_currency("The applicable charge is 100 units.", "MAX_LATE_FEE = 100")
    assert not codebase_verified.unsupported_currency("The fee is ₹45.", "Shows totals in rupees.")


def test_small_upload_can_draft_with_numbered_source_in_one_call(tmp_path, monkeypatch):
    (tmp_path / "fees.py").write_text("MEMBER_TOTAL = 626\n", encoding="utf-8")
    (tmp_path / "tax.py").write_text("Tax = 3\n", encoding="utf-8")

    class Client:
        def complete(self, messages, tools, *, attempts):
            assert tools is None
            assert "fees.py:\n1|MEMBER_TOTAL = 626" in messages[1]["content"]
            assert "tax.py:\n1|Tax = 3" in messages[1]["content"]
            return LLMResult("The total is 629 using fees.py:1 and tax.py:1.", [], 80, 15, "stop")

    monkeypatch.setattr(codebase_verified, "review_answer", lambda *_:
                        ReviewResult("accepted", "passed", tokens=65, calls=1))
    result = codebase.answer_question(
        Client(), {}, tmp_path, "What is the member total with tax?", [],
        lambda *args: None, review_key="test-key",
    )
    assert result["review_status"] == "accepted" and result["source_mode"] == "bounded_snapshot"
    assert result["model_calls"] == 1 and result["total_tokens"] == 160
    assert {proof["path"] for proof in result["sources"]} == {"fees.py", "tax.py"}


def test_arithmetic_error_is_repaired_before_a_jev_review(monkeypatch):
    bad = "The subtotal is 180 + 240 + 160 = 600 from menu.json:1."
    correct = "The subtotal is 180 + 240 + 160 = 580 from menu.json:1."

    class Client:
        def complete(self, messages, tools, *, attempts):
            assert "580" in messages[-1]["content"]
            return LLMResult(correct, [], 80, 15, "stop")

    def review(key, question, answer, observed):
        assert answer == correct
        return ReviewResult("accepted", "passed", calls=1)

    monkeypatch.setattr(codebase_verified, "review_answer", review)
    result = codebase_verified.verify_answer(
        Client(), "test-key", "What is the subtotal?",
        {"answer": bad, "model_calls": 1, "peak_tokens": 50, "total_tokens": 60},
        {"menu.json": {1: '{"latte": 180, "sandwich": 240, "teas": 160}'}},
        lambda _: None,
    )
    assert result["answer"] == correct and result["review_status"] == "repaired"
    assert result["repair_calls"] == 1 and result["jev_calls"] == 1
