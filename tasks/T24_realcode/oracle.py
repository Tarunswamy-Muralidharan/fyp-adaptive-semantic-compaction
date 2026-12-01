"""T24 realcode oracle plug-in for eval/oracle_agent.py::_task_plugin.

SCRIPT: read the README and target.py, list src/, then page through each real source file in
200-line pages to EOF. The files are 184 to 1,641 lines, so this is 19 read pages in total, which is
the point: a real file does not fit one page.

finalize: answer ONLY from the compacted context, exactly as _act_t22 does. Pull each constant from
whatever survived compaction, either a raw source line `MAX_OPERATIONS = 10000000` or a slot fact
`const:local_python_executor.py:MAX_OPERATIONS:10000000`. A constant that did not survive stays
`None`, and verify.py fails. That is the isolation the task is for.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE / "workspace"
PAGE = 200
FILES = ["src/local_python_executor.py", "src/analysis_utils.py", "src/env.py", "src/eval_main.py"]
NAMES = ["MAX_LENGTH_TRUNCATE_CONTENT", "DEFAULT_MAX_LEN_OUTPUT", "MAX_OPERATIONS",
         "CACHE_SCHEMA_VERSION", "TIMEOUT_DURATION", "ACTION_EXEC", "DEFAULT_MODEL", "DEFAULT_RESULT_DIR"]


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
    ("read_file", {"path": "README.md", "offset": 1, "limit": 60}),
    ("read_file", {"path": "target.py", "offset": 1, "limit": 40}),
    ("list_dir", {"path": "src"}),
]
for _f in FILES:
    SCRIPT.extend(_pages(_f))


def _context_blob(messages: list[dict]) -> str:
    parts = []
    for m in messages:
        c = m.get("content")
        if c:
            parts.append(str(c))
    return "\n".join(parts)


def _write_trace(ws: Path) -> None:
    """run_oracle writes no trace; hop coverage scores from one, so record the script here."""
    rows = []
    for tool, args in SCRIPT:
        rows.append({"tool": tool, "hint": args.get("path", ""), "exit": 0, "args": args,
                     "assistant": "", "source": "oracle_traced"})
    with (ws / ".trace.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def finalize(messages: list[dict], tools) -> tuple[str, int]:
    blob = _context_blob(messages)
    tgt = tools.workspace / "target.py"
    src = tgt.read_text(encoding="utf-8")
    for name in NAMES:
        # raw source line, or the slot fact `const:<file>:<NAME>:<value>`
        # target.py itself is in the context and carries `NAME = None`, so skip that value:
        # taking the first match would write None back and fail every constant.
        val = None
        for m in re.finditer(rf"^(?:\d+\|)?{name}\s*=\s*(.+?)\s*(?:#.*)?$", blob, re.M):
            cand = m.group(1).strip()
            if cand and cand != "None":
                val = cand
                break
        if val is None:
            # Same trap on the harvested-fact path: the agent also read target.py, so the slot store
            # legitimately holds `const:target.py:<NAME>:None` beside the real
            # `const:local_python_executor.py:<NAME>:20000`. Take the first fact that is not the
            # placeholder, and never one sourced from the file being written.
            for m in re.finditer(rf"const:([^\s:]*):{name}:(\S+)", blob):
                if m.group(1) != "target.py" and m.group(2).strip() != "None":
                    val = m.group(2).strip()
                    break
        if val is not None:
            src = re.sub(rf"^{name} = None$", f"{name} = {val}", src, count=1, flags=re.M)
    tgt.write_text(src, encoding="utf-8")
    try:
        _write_trace(tools.workspace)
    except OSError:
        pass
    return f"wrote target.py ({len(NAMES)} constants attempted)", 0
