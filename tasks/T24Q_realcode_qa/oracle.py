"""T24Q oracle plug-in for eval/oracle_agent.py::_task_plugin.

SCRIPT: read the questions, then work through them in order. The first question that needs a file
makes the agent page through that whole file at 200 lines a page; a later question about the same
file reads nothing, because the agent has already seen it. That second kind of question is the
interesting one: by then the file text may have been deleted from the conversation, and the answer
survives only if the policy kept it.

finalize: answer every question ONLY from whatever survived compaction, exactly as T22 and T24 do.
An answer that did not survive stays null and verify.py fails it. That is the whole test.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE / "workspace"
PAGE = 200

# (question id, the constant that answers it, the file it lives in) - kept in step with build_t24q
QUESTIONS = [
    ("Q1", "MAX_LENGTH_TRUNCATE_CONTENT", "src/local_python_executor.py"),
    ("Q2", "MAX_OPERATIONS", "src/local_python_executor.py"),
    ("Q3", "DEFAULT_MAX_LEN_OUTPUT", "src/local_python_executor.py"),
    ("Q4", "CACHE_SCHEMA_VERSION", "src/analysis_utils.py"),
    ("Q5", "TIMEOUT_DURATION", "src/env.py"),
    ("Q6", "ACTION_EXEC", "src/env.py"),
    ("Q7", "DEFAULT_MODEL", "src/eval_main.py"),
    ("Q8", "DEFAULT_RESULT_DIR", "src/eval_main.py"),
]


def _pages(rel: str) -> list[tuple[str, dict]]:
    n = len((WS / rel).read_text(encoding="utf-8", errors="replace").splitlines())
    rows, off = [], 1
    while True:
        rows.append(("read_file", {"path": rel, "offset": off, "limit": PAGE}))
        if off + PAGE - 1 >= n:
            return rows
        off += PAGE


SCRIPT: list[tuple[str, dict]] = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "questions.md", "offset": 1, "limit": 60}),
    ("list_dir", {"path": "src"}),
]
_read: set[str] = set()
for _q, _name, _rel in QUESTIONS:
    if _rel not in _read:                     # only the first question about a file reads it
        _read.add(_rel)
        SCRIPT.extend(_pages(_rel))


def _context_blob(messages: list[dict]) -> str:
    return "\n".join(str(m.get("content")) for m in messages if m.get("content"))


def _write_trace(ws: Path) -> None:
    """run_oracle writes no trace; hop coverage scores from one, so record the script here."""
    with (ws / ".trace.jsonl").open("w", encoding="utf-8") as fh:
        for tool, args in SCRIPT:
            fh.write(json.dumps({"tool": tool, "hint": args.get("path", ""), "exit": 0,
                                 "args": args, "assistant": "", "source": "oracle_traced"}) + "\n")


def finalize(messages: list[dict], tools) -> tuple[str, int]:
    blob = _context_blob(messages)
    out: dict[str, str | None] = {}
    for qid, name, _rel in QUESTIONS:
        val = None
        # a raw source line that survived, e.g. `MAX_OPERATIONS = 10000000`
        for m in re.finditer(rf"^(?:\d+\|)?{name}\s*=\s*(.+?)\s*(?:#.*)?$", blob, re.M):
            cand = m.group(1).strip()
            if cand and cand != "None":
                val = cand
                break
        if val is None:
            # or a slot fact the policy kept: `const:<file>:<NAME>:<value>`
            for m in re.finditer(rf"const:([^\s:]*):{name}:(\S+)", blob):
                if m.group(2).strip() not in ("None", "null"):
                    val = m.group(2).strip()
                    break
        out[qid] = val
    (tools.workspace / "answers.json").write_text(
        json.dumps(out, indent=1) + "\n", encoding="utf-8")
    try:
        _write_trace(tools.workspace)
    except OSError:
        pass
    answered = sum(1 for v in out.values() if v is not None)
    return f"wrote answers.json ({answered} of {len(QUESTIONS)} questions answered)", 0
