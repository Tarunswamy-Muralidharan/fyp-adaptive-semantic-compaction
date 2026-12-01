"""Build tests/fixtures/router_labels.json: labelled tool outputs sampled from our own corpora.
Labels come from the SOURCE (what kind of file it is), not from the classifier, so the test
measures whether the heuristic recovers the source class. Deterministic sample."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.tools import Toolbelt  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "router_labels.json"


def read(ws: Path, rel: str, limit: int = 200) -> str:
    return Toolbelt(ws).read_file(rel, 1, limit)


def main() -> int:
    samples: list[dict] = []
    t20 = ROOT / "tasks/T20_packet_chain/workspace"
    for i in (1, 4, 7, 10):
        samples.append({"src": f"T20 packets/p{i:02d}.md", "tool": "read_file", "label": "STRUCTURED", "text": read(t20, f"packets/p{i:02d}.md")})
    t22 = ROOT / "tasks/T22_ref_chain/workspace"
    for i in (1, 3, 6, 8):
        samples.append({"src": f"T22 refs/r{i:02d}.py", "tool": "read_file", "label": "STRUCTURED", "text": read(t22, f"refs/r{i:02d}.py")})
    samples.append({"src": "T22 target.py", "tool": "read_file", "label": "STRUCTURED", "text": read(t22, "target.py")})
    samples.append({"src": "T22 tests/test_target.py", "tool": "read_file", "label": "STRUCTURED", "text": read(t22, "tests/test_target.py")})
    t30 = ROOT / "tasks/T30_eight_obj_qa/workspace"
    for i in (1, 3, 5, 8):
        samples.append({"src": f"T30 corpus/q{i:02d}.md", "tool": "read_file", "label": "STRUCTURED", "text": read(t30, f"corpus/q{i:02d}.md")})
    t31 = ROOT / "tasks/T31_twohop_qa/workspace"
    for i in (2, 5):
        samples.append({"src": f"T31 clues/c{i:02d}.md", "tool": "read_file", "label": "STRUCTURED", "text": read(t31, f"clues/c{i:02d}.md")})
        samples.append({"src": f"T31 evidence/e{i:02d}.md", "tool": "read_file", "label": "STRUCTURED", "text": read(t31, f"evidence/e{i:02d}.md")})
    t21 = ROOT / "tasks/T21_pipeline_fix/workspace" if (ROOT / "tasks/T21_pipeline_fix").exists() else None
    if t21 is None:
        cands = sorted((ROOT / "tasks").glob("T21*"))
        t21 = cands[0] / "workspace" if cands else None
    if t21:
        for rel in ("README.md", "pipeline/emit.py", "pipeline/skus.py", "tests/test_pipeline.py"):
            try:
                lab = "STRUCTURED" if rel.endswith(".py") else "UNKNOWN"
                samples.append({"src": f"T21 {rel}", "tool": "read_file", "label": lab, "text": read(t21, rel)})
            except Exception:  # noqa: BLE001
                pass
    wiki = sorted((ROOT / "analysis" / "wiki_cache").glob("*.txt"))
    picked = 0
    for p in wiki:
        txt = p.read_text(encoding="utf-8", errors="replace")
        # real prose only: skip misses and pad-dominated extracts (their source class is not PROSE)
        real = txt.replace("context_pad", "")
        if "(no wiki hit)" in txt or len(real.strip()) < 900 or p.name.endswith("_.txt"):
            continue
        picked += 1
        if picked > 10:
            break
        # the agent sees the extract as a read_file dump: mimic the header + line prefixes
        lines = txt.splitlines()[:60]
        body = "\n".join(f"{i+1}|{ln}" for i, ln in enumerate(lines))
        samples.append({"src": f"wiki {p.name}", "tool": "read_file", "label": "PROSE", "text": f"{p.name} lines 1-{len(lines)} of {len(lines)}\n{body}"})
    acks = ["wrote notes/seals.txt (44 chars)", "wrote ticket.json (45 chars)", "edited pipeline/emit.py (1 replacement)", "wrote answers.json (162 chars)"]
    for a in acks:
        samples.append({"src": "ack", "tool": "write_file", "label": "ACK", "text": a})
    pytest_out = "..F...FF                                                                 [100%]\n=================================== FAILURES ===================================\n__________________ test_normalize_sku_strips_and_keeps_eight __________________\n\n    def test_normalize_sku_strips_and_keeps_eight():\n>       assert normalize_sku(\"ab-123456789\") == \"AB123456\"\nE       AssertionError: assert 'AB1' == 'AB123456'\n"
    samples.append({"src": "pytest", "tool": "shell", "label": "UNKNOWN", "text": pytest_out})
    logtxt = "\n".join(f"2026-08-14 12:0{i%10}:00 ERROR request_id=req-{i:04d} endpoint=/api/v2/checkout status=500" for i in range(20))
    samples.append({"src": "log", "tool": "read_file", "label": "LOG", "text": "log.txt lines 1-20 of 20\n" + "\n".join(f"{i+1}|{ln}" for i, ln in enumerate(logtxt.splitlines()))})
    listing = "DIR  refs 0\nDIR  tests 0\nFILE pytest.ini 26\nFILE README.md 323\nFILE target.py 165"
    samples.append({"src": "list_dir", "tool": "list_dir", "label": "UNKNOWN", "text": listing})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(samples, indent=1), encoding="utf-8")
    print(f"wrote {OUT} with {len(samples)} samples")
    return 0


if __name__ == "__main__":
    sys.exit(main())
