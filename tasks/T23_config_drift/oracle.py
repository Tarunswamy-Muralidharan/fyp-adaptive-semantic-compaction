"""T23 config_drift oracle plug-in for eval/oracle_agent.py::_task_plugin.

Exports SCRIPT (rows shaped like T22_SCRIPT) and finalize(messages, tools) -> (text, exit)
shaped like _act_t22. Nothing here edits eval/oracle_agent.py.

SCRIPT: the same preamble as T22 (list_dir, README, tests, target, list_dir refs), then every
ref in 200-line read_file pages until EOF. run_oracle consumes SCRIPT as a static (tool, args)
table, so the page table is derived here from the task workspace's line counts -- the same N the
page header `<path> lines a-b of N` reports at run time (the run workspace is a byte copy). Deep
refs (>200 lines) get two pages (offset 1 and 201); shallow refs get one. With ASCC_ORACLE_PAGES=1
run_oracle would add continuation pages after a short read; none are needed because every page
here already reaches EOF, so the trace is identical either way.

finalize: answer ONLY from the compacted context (mirror of _act_t22). Pull the 16 authoritative
RATE_Rnn values from whatever survived compaction -- raw `RATE_R01 = 173` or slot fact
`const:r01.py:RATE_R01:173`. The negative lookahead excludes _LEGACY/_PROPOSED. A missing value
becomes 0, so a dropped fact fails pytest; that is the isolation. It also records the dispatched
SCRIPT as workspace/.trace.jsonl (see _write_trace) because run_oracle writes no trace and
bench/metrics/hop_coverage.py scores from one.

What separates the arms (measured, not assumed): code-constant harvesting into slots, NOT the
depth of the authoritative line. Arms WITHOUT harvesting -- A0_baseline, K4_shipped_kraw4,
C7_full -- reach finalize holding only the raw tail, which covers the LAST FIVE refs
(refs/r12..r16) and nothing else, so they answer 0 for r01..r11 and write
`RATES = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 853, 919, 967, 281, 347]`. Arms WITH it --
C3_consts_fullread and C4_consts_visited, the only two of the five that set code_harvest=True --
carry all 16 values as `const:rNN.py:RATE_RNN:<v>` slot facts and write the full list, so they
pass. Depth is uncorrelated with survival: the five survivors are deep (r12, r14, r15) and
shallow (r13, r16) alike, and the eleven losses are deep (r02, r03, r06, r07, r09) and shallow
(r01, r04, r05, r08, r10, r11) alike.

The multi-page ref geometry is a real task PROPERTY, not the failure cause: 8 of 16 refs carry
the authoritative line past line 200 (r02 l.208, r03 l.219, r06 l.232, r07 l.247, r09 l.258,
r12 l.271, r14 l.285, r15 l.298), which forces paging to EOF and, in the opt-in
code_harvest_full_read arm, decides WHICH dump
compactor/policies.py::_strict_const_attribution certifies for a const fact -- it does not decide
whether an arm passes.

Reproduce (oracle backend, zero model calls):
  python -m eval.knob_sweep T23 oracle A0_baseline,C3_consts_fullread,C4_consts_visited,
  K4_shipped_kraw4,C7_full   (one line, no space after the commas)
  -> A0_baseline FAIL peak 6568 / C3_consts_fullread PASS 3654 / C4_consts_visited PASS 3886 /
     K4_shipped_kraw4 FAIL 6553 / C7_full FAIL 6553 (2026-09-20).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WS = HERE / "workspace"
N = 16
PAGE = 200
_ZERO = "RATES = [" + ", ".join(["0"] * N) + "]"
_RATE_RE = re.compile(r"RATE_R(\d{2})(?![_A-Za-z])\s*[=:]\s*(\d+)")


def _n_lines(rel: str) -> int:
    return len((WS / rel).read_text(encoding="utf-8").splitlines())


def _pages(rel: str) -> list[tuple[str, dict]]:
    """read_file pages (offset 1, 201, ...) until the last page reaches EOF."""
    n = _n_lines(rel)
    rows: list[tuple[str, dict]] = []
    off = 1
    while True:
        rows.append(("read_file", {"path": rel, "offset": off, "limit": PAGE}))
        if off + PAGE - 1 >= n:
            return rows
        off += PAGE


SCRIPT: list[tuple[str, dict]] = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "README.md", "offset": 1, "limit": 40}),
    ("read_file", {"path": "tests/test_target.py", "offset": 1, "limit": 40}),
    ("read_file", {"path": "target.py", "offset": 1, "limit": 40}),
    ("list_dir", {"path": "refs"}),
]
for _i in range(1, N + 1):
    SCRIPT.extend(_pages(f"refs/r{_i:02d}.py"))


def _context_blob(messages: list[dict]) -> str:
    parts = []
    for msg in messages:
        c = msg.get("content")
        if c:
            parts.append(str(c))
    return "\n".join(parts)


def _write_trace(ws: Path) -> None:
    """Record the SCRIPT rows run_oracle just dispatched, in order, as workspace/.trace.jsonl.

    Only harness/agent.py writes a trace; the oracle path in eval/oracle_agent.py does not, and
    this plug-in cannot hook dispatch. The rows are the static SCRIPT (what run_oracle executed)
    with the agent trace's field names; exit is re-derived from the read-only workspace (a
    read_file of a missing file is exit 1 in Toolbelt). pt/est are 0: no API call, no estimate.
    The hop-coverage EOF check re-executes each read against the preserved workspace, so it
    validates these rows independently of this file. Flagged source=oracle_script.
    """
    rows = []
    for name, args in SCRIPT:
        hint = str(args.get("path") or "")[:80]
        target = ws / hint
        if name == "read_file":
            exit_code = 0 if target.is_file() else 1
        elif name == "list_dir":
            exit_code = 0 if target.exists() else 1
        else:
            exit_code = 0
        rows.append({"tool": name, "hint": hint, "exit": exit_code, "args": dict(args),
                     "assistant": f"script {name}", "pt": 0, "est": 0, "source": "oracle_script"})
    (ws / ".trace.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def finalize(messages: list[dict], tools) -> tuple[str, int]:
    blob = _context_blob(messages)
    found: dict[int, int] = {}
    for m in _RATE_RE.finditer(blob):
        found.setdefault(int(m.group(1)), int(m.group(2)))
    rates = [found.get(i, 0) for i in range(1, N + 1)]
    tgt = tools.workspace / "target.py"
    src = tgt.read_text(encoding="utf-8")
    tgt.write_text(src.replace(_ZERO, f"RATES = {rates}"), encoding="utf-8")
    try:
        _write_trace(tools.workspace)
    except OSError:
        pass
    out, code, _ = tools.dispatch("shell", {"command": "python -m pytest -q"})
    return out, code
