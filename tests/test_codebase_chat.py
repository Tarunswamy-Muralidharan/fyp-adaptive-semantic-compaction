import io
import json
import stat
import zipfile

import pytest

from demo import codebase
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
