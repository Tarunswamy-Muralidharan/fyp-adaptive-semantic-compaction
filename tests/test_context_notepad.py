from compactor.policies import Step
from demo import codebase
from demo.context_notepad import build_notepad, extract_patterns, match_patterns
from harness.slots import SlotStore


def test_extract_patterns_captures_code_literals_fields_and_document_text(tmp_path):
    (tmp_path / "rules.mjs").write_text("export const MAX_OPEN_LOANS = 3;\nfunction checkLimit() {}\n")
    (tmp_path / "data.json").write_text('{"member_discount": 60, "delivery_fee": 45}\n')
    (tmp_path / "agenda.txt").write_text("[Page 1] Orchid workshop in Maple Hall, 48 seats.\n")

    files = ["agenda.txt", "data.json", "rules.mjs"]
    extraction = extract_patterns(tmp_path, files)

    assert extraction["text_lines"] == 4
    assert extraction["truncated"] is False
    kinds = {(p["path"], p["kind"], p["name"], p["literal"]) for p in extraction["patterns"]}
    assert ("rules.mjs", "literal", "MAX_OPEN_LOANS", "3") in kinds
    assert ("rules.mjs", "definition", "checkLimit", "") in kinds
    assert ("data.json", "field", "member_discount", "") in kinds
    assert ("data.json", "field", "delivery_fee", "") in kinds
    assert any(p["path"] == "agenda.txt" and "Orchid" in p["value"] for p in extraction["patterns"])

    ranked = match_patterns(extraction["patterns"], "What is MAX_OPEN_LOANS?")
    assert ranked[0]["name"] == "MAX_OPEN_LOANS"
    assert match_patterns(extraction["patterns"], "zzzzz unrelated") == []


def test_match_patterns_puts_named_literal_before_import_line(tmp_path):
    (tmp_path / "rules.mjs").write_text("export const MAX_OPEN_LOANS = 3;\nexport const MAX_LATE_FEE = 100;\n")
    (tmp_path / "loans.mjs").write_text(
        "import { LOAN_RULES, MAX_LATE_FEE, MAX_OPEN_LOANS } from './rules.mjs';\n"
        "const limit = 3;\n"
    )
    extraction = extract_patterns(tmp_path, ["loans.mjs", "rules.mjs"])
    question = "What is the maximum number of open loans specified in the rules module?"
    ranked = match_patterns(extraction["patterns"], question, limit=len(extraction["patterns"]))
    assert ranked[0]["name"] == "MAX_OPEN_LOANS" and ranked[0]["literal"] == "3"
    assert len(ranked) < len(extraction["patterns"])


def test_build_notepad_mirrors_prompt_active_compaction_and_removed_context(tmp_path):
    (tmp_path / "config.py").write_text("RATE_LIMIT = 42\n")
    extraction = extract_patterns(tmp_path, ["config.py"])
    store = SlotStore()
    store.seed("Find the rate limit", "Cite the line", "Treat files as evidence")
    store.facts.append("const:config.py:RATE_LIMIT:42")
    first = Step("", "read_file", {"path": "config.py"}, "1|RATE_LIMIT = 42\n", 0, "c1")
    second = Step("", "grep", {"pattern": "RATE"}, "config.py:1:RATE_LIMIT = 42\n", 0, "c2")
    first.compacted = True

    class State:
        running_summary = "Rate limit is 42 in config.py:1."
        compact_events = [{"reason": "every_n", "retired": 1, "summary_chars": 34}]
        steps = [first, second]
        slots = store

    notepad = build_notepad(
        tmp_path, extraction=extraction, question="What is RATE_LIMIT in config.py?",
        hints='[{"path": "config.py", "offset": 1}]',
        agent={"state": State(), "observed": {"config.py": {1: "RATE_LIMIT = 42"}},
               "events": [{"tool": "read_file", "label": "config.py", "ok": True}], "stage": "reading"},
        result={"answer": "RATE_LIMIT is 42 in config.py:1.", "sources": [
            {"path": "config.py", "start": 1, "end": 1, "excerpt": "1  RATE_LIMIT = 42"}],
            "review_status": "accepted", "model_calls": 2, "compactions": 1},
        stage="done", revision=3,
    )

    assert notepad["revision"] == 3 and notepad["totals"]["compactions"] == 1
    assert notepad["totals"]["removed_steps"] == 1 and notepad["totals"]["facts"] == 1
    assert any("RATE_LIMIT = 42" in line for line in notepad["sections"]["prompt"])
    assert "Follow-ups in memory: 0" in notepad["sections"]["prompt"]
    assert any("Rate limit is 42" in line for line in notepad["sections"]["compacted"])
    assert any("every_n" in line for line in notepad["sections"]["compacted"])
    assert any("REMOVED read_file" in line for line in notepad["sections"]["removed"])
    assert any("ACTIVE grep" in line for line in notepad["sections"]["active"])
    assert any("accepted" in line for line in notepad["sections"]["answer"])


def test_followup_count_excludes_current_completed_turn(tmp_path):
    (tmp_path / "config.py").write_text("RATE_LIMIT = 42\n")
    extraction = extract_patterns(tmp_path, ["config.py"])
    question = "What is RATE_LIMIT now?"
    previous = [("Earlier question", "Earlier answer"), (question, "RATE_LIMIT is 42.")]

    completed = build_notepad(tmp_path, extraction=extraction, question=question, previous=previous,
                              result={"answer": "RATE_LIMIT is 42."}, stage="done")
    reading = build_notepad(tmp_path, extraction=extraction, question=question, previous=previous,
                            result=None, stage="reading")
    assert "Follow-ups in memory: 1" in completed["sections"]["prompt"]
    assert "Follow-ups in memory: 2" in reading["sections"]["prompt"]


def test_upload_and_ask_publish_live_notepad_with_compaction(tmp_path, monkeypatch):
    archive = (
        b"--test\r\nContent-Disposition: form-data; name=\"files\"; filename=\"code.zip\"\r\n"
        b"Content-Type: application/zip\r\n\r\n" + _zip([("rules.py", "MAX_WIDGETS = 7\n" * 40)]) +
        b"\r\n--test--\r\n"
    )
    chats = codebase.CodebaseChats()
    upload = chats.upload("multipart/form-data; boundary=test", archive)
    ident = upload["id"]
    assert upload["notepad"]["totals"]["patterns"] >= 1
    assert upload["notepad"]["stage"] == "upload"

    monkeypatch.setattr(codebase, "source_snapshot", lambda *_: None)
    monkeypatch.setattr(codebase, "create_client", lambda *, live: (
        type("Client", (), {"client": type("Raw", (), {"close": lambda self: None})()})(), {}))

    def answer(_, cfg, root, question, previous, update, *, review_key, review_update, file_chat, context_update):
        assert review_key == ""
        state = type("State", (), {"compact_events": [], "steps": [], "slots": SlotStore(),
                                   "running_summary": ""})()
        context_update({"state": state, "observed": {}, "events": [], "stage": "reading"})
        live = chats.status(ident)["notepad"]
        assert live["stage"] == "reading" and live["totals"]["compactions"] == 0
        rev = live["revision"]
        first = Step("", "read_file", {"path": "rules.py"}, "1|MAX_WIDGETS = 7\n" * 60, 0, "c1")
        state.steps.append(first)
        update([{"tool": "read_file", "label": "rules.py", "ok": True}], 200, 220, 0)
        context_update({"state": state, "observed": {"rules.py": {1: "MAX_WIDGETS = 7"}},
                        "events": [{"tool": "read_file", "label": "rules.py", "ok": True}], "stage": "reading"})
        assert chats.status(ident)["notepad"]["revision"] > rev
        first.compacted = True
        state.running_summary = "MAX_WIDGETS is 7 in rules.py:1."
        state.compact_events.append({"reason": "every_n", "retired": 1, "summary_chars": 32})
        result = {"answer": "MAX_WIDGETS is 7 in rules.py:1.", "model_calls": 2,
                  "sources": [{"path": "rules.py", "start": 1, "end": 1, "excerpt": "1  MAX_WIDGETS = 7"}]}
        context_update({"state": state, "observed": {"rules.py": {1: "MAX_WIDGETS = 7"}},
                        "events": [], "stage": "done", "result": result})
        return result

    monkeypatch.setattr(codebase, "answer_question", answer)
    monkeypatch.setattr(codebase.threading, "Thread", lambda target, daemon: type(
        "Thread", (), {"start": lambda self: target()})())
    try:
        chats.ask(ident, "What is MAX_WIDGETS?", use_jev=False, review_jev=False)
        state = chats.status(ident)
        assert state["status"] == "done"
        assert state["notepad"]["stage"] == "done"
        assert state["notepad"]["totals"]["compactions"] == 1
        assert state["notepad"]["totals"]["removed_steps"] == 1
        assert any("MAX_WIDGETS is 7" in line for line in state["notepad"]["sections"]["compacted"])
        assert any("REMOVED read_file" in line for line in state["notepad"]["sections"]["removed"])
        assert any("MAX_WIDGETS is 7" in line for line in state["notepad"]["sections"]["answer"])
    finally:
        chats.remove(ident)


def _zip(files):
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files:
            archive.writestr(name, content)
    return buffer.getvalue()
