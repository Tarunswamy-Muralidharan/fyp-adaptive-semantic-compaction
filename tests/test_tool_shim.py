from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.agent import _parse_text_tool, _sanitize_tool_name  # noqa: E402


def test_sanitize_keeps_known_names():
    assert _sanitize_tool_name("write_file") == "write_file"


def test_sanitize_recovers_polluted_name():
    n = "wrote notes/answers.txt (11 chars)##PROGRESS: Q1 found.##write_file"
    assert _sanitize_tool_name(n) == "write_file"
    assert _sanitize_tool_name("DIR  brief 0 DIR decoy 0 FILE gold.txt 50 read_file") == "read_file"


def test_sanitize_leaves_unknown_alone():
    assert _sanitize_tool_name("frobnicate") == "frobnicate"


def test_parse_text_tool_call():
    txt = 'read_file{"path": "packets/p02.md", "offset": 1, "limit": 200}# PROGRESS: p01 done'
    assert _parse_text_tool(txt) == ("read_file", {"path": "packets/p02.md", "offset": 1, "limit": 200})


def test_parse_text_tool_rejects_prose():
    assert _parse_text_tool("I will now read the file.") is None


def test_parse_text_tool_call_with_parentheses():
    txt = 'read_file({"path": "packets/p03.md", "offset": 1, "limit": 200})'
    assert _parse_text_tool(txt) == ("read_file", {"path": "packets/p03.md", "offset": 1, "limit": 200})
