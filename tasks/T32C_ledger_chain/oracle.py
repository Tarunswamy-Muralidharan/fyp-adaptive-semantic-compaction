"""Oracle plug-in for T32C ledger_chain, loaded by eval.oracle_agent._task_plugin.

SCRIPT is T31_SCRIPT from eval/oracle_agent.py extended from 8 to 12 clue/evidence pairs:
list the root, read questions.md, list clues/ and evidence/, read the first flood page, then
for n=01..12 read clues/cNN.md and evidence/eNN.md (one 200-line page each; every page fits).

finalize() is _act_t30 from eval/oracle_agent.py with Q1..Q8 widened to Q1..Q12: the answers
are pulled ONLY from the compacted message list the policy built (a QUESTION_ID= line followed
by an ANSWER= line in a raw or sketched page, or a `Qn:<code>` fact in PROTECTED_SLOTS). A
dropped fact becomes "" and verify.py fails, which is what isolates the compaction policy.
Stdlib only; `tools` is any object with dispatch(name, args) -> (out, exit_code, is_finish).
"""

from __future__ import annotations

import json
import re

H = 12

SCRIPT: list[tuple[str, dict]] = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "questions.md", "offset": 1, "limit": 40}),
    ("list_dir", {"path": "clues"}),
    ("list_dir", {"path": "evidence"}),
    ("read_file", {"path": "distractors/flood.txt", "offset": 1, "limit": 80}),
]
for _i in range(1, H + 1):
    SCRIPT.append(("read_file", {"path": f"clues/c{_i:02d}.md", "offset": 1, "limit": 200}))
    SCRIPT.append(("read_file", {"path": f"evidence/e{_i:02d}.md", "offset": 1, "limit": 200}))


def _context_blob(messages: list[dict]) -> str:
    parts = []
    for msg in messages:
        c = msg.get("content")
        if c:
            parts.append(str(c))
    return "\n".join(parts)


def _clean(raw: str) -> str:
    s = raw.strip().strip("[]\"'")
    s = s.split(" notes")[0].split(" for Q")[0].split("|")[0].strip()
    return s[:60]


def finalize(messages: list[dict], tools) -> tuple[str, int]:
    blob = _context_blob(messages)
    found: dict[str, str] = {}
    current_q = ""
    for line in blob.splitlines():
        qm = re.search(r"QUESTION_ID=(Q\d{1,2})\b", line, re.I)
        if qm:
            current_q = qm.group(1).upper()
        am = re.search(r"(?:^|\|)ANSWER=([^\n|]+)", line)
        if current_q and am:
            found.setdefault(current_q, _clean(am.group(1)))
    for m in re.finditer(r"\b(Q\d{1,2}):([A-Za-z0-9 .'-]{1,40})\b", blob):
        found.setdefault(m.group(1).upper(), _clean(m.group(2)))
    payload = json.dumps({f"Q{i}": found.get(f"Q{i}", "") for i in range(1, H + 1)})
    out, code, _ = tools.dispatch("write_file", {"path": "answers.json", "content": payload})
    return out, code
