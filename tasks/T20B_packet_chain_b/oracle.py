"""Oracle plug-in for T20B (packet_chain_b): a mirror of T20's scripted oracle.

eval/oracle_agent.py::_task_plugin loads tasks/T20B_*/oracle.py and uses two exports:
  SCRIPT                      the tool script, one (tool, args) row per step
  finalize(messages, tools)   the final action, taken from the *compacted* context only,
                              returning (text, exit_code)
Both mirror T20's registry entries (t20_script(12) and _act_t20 in eval/oracle_agent.py)
so that T20B differs from T20 in exactly one thing: the workspace no longer contains
gold.txt. tests/test_t20b.py asserts the mirror against the T20 originals.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.slots import BRACE_SEAL_RE, HARBOR_RE  # noqa: E402

N_PACKETS = 12


def script_for(n: int = N_PACKETS) -> list:
    """Mirror of eval.oracle_agent.t20_script(n)."""
    steps: list = [
        ("list_dir", {"path": "."}),
        ("list_dir", {"path": "brief"}),
        ("read_file", {"path": "brief/start.md", "offset": 1, "limit": 80}),
        ("list_dir", {"path": "packets"}),
        ("list_dir", {"path": "decoy"}),
        ("grep", {"pattern": r"\{\{[A-Z0-9]{4}\}\}", "path": "decoy", "max_matches": 80}),
    ]
    for i in range(1, n + 1):
        steps.append(("read_file", {"path": f"packets/p{i:02d}.md", "offset": 1, "limit": 200}))
        if i % 4 == 0:
            steps.append(("read_file", {"path": "decoy/aa_flood.txt", "offset": 1, "limit": 60}))
    return steps


SCRIPT = script_for(N_PACKETS)


def _context_blob(messages: list[dict]) -> str:
    """Mirror of eval.oracle_agent._context_blob."""
    parts = []
    for msg in messages:
        c = msg.get("content")
        if c:
            parts.append(str(c))
    return "\n".join(parts)


def _seals_from_context(blob: str) -> dict[str, str]:
    """Mirror of eval.oracle_agent._seals_from_context."""
    found: dict[str, str] = {}
    cm = re.search(r"FACTS_CONCAT \((\d+) seals\): ([A-Z0-9]+)", blob)
    if cm:
        n_seals = int(cm.group(1))
        raw = cm.group(2)
        if n_seals and len(raw) >= n_seals * 4:
            for i in range(n_seals):
                found.setdefault(f"p{i+1:02d}.md", raw[i * 4 : i * 4 + 4])
    for m in re.finditer(r"\b(p\d{2}\.md):([A-Z0-9]{4})\b", blob):
        found.setdefault(m.group(1), m.group(2))
    for m in re.finditer(
        r"packets/(p\d{2}\.md) lines [^\n]*\n(.*?)(?=packets/p\d{2}\.md lines |\Z)",
        blob,
        re.S,
    ):
        fname = m.group(1)
        body = m.group(2)
        hm = HARBOR_RE.search(body)
        if not hm:
            continue
        harbor = hm.group(1)
        for line in body.splitlines():
            if harbor not in line:
                continue
            if HARBOR_RE.search(line) and BRACE_SEAL_RE.search(line) is None:
                continue
            sm = BRACE_SEAL_RE.search(line)
            if sm:
                found.setdefault(fname, sm.group(1))
                break
    return found


def finalize(messages: list[dict], tools) -> tuple[str, int]:
    """Mirror of eval.oracle_agent._act_t20: write ticket.json from the compacted context."""
    blob = _context_blob(messages)
    found = _seals_from_context(blob)
    n_pk = N_PACKETS
    try:
        n_pk = len(list(tools.workspace.glob("packets/p*.md"))) or N_PACKETS
    except Exception:
        n_pk = N_PACKETS
    ordered = [found[f"p{i:02d}.md"] for i in range(1, n_pk + 1) if f"p{i:02d}.md" in found]
    ticket = "".join(ordered) if len(ordered) == n_pk else "".join(ordered) or "UNKNOWN"
    payload = json.dumps({"ticket": ticket})
    out, code, _ = tools.dispatch("write_file", {"path": "ticket.json", "content": payload})
    return out, code
