"""Replay-probe at the recorded divergence step.

Take the exact prompt a live T31 run sent at the decision step (the model call right after the
evidence/e08.md read) and sample the model N times: act (write/finish) vs re-read. Then rebuild the
history from the run's own read order with the last k observation pages RAW (pages outside the
window are absent from the history, exactly as the policy's diary mode renders them) for k in
{4, 10} and sample again. Page text is re-read from the run's own workspace.

Usage: python -m eval.divergence_probe <run_dir> [N]   (env ASCC_MODEL / ASCC_BASE_URL select the model)
"""
from __future__ import annotations

import copy
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from harness.env import load_config  # noqa: E402
from harness.llm import LLMClient  # noqa: E402
from harness.tools import TOOL_SCHEMAS, Toolbelt  # noqa: E402

_HDR = re.compile(r"^(\S+) lines (\d+)-(\d+) of (\d+)")


def decision_prompt(run_dir: Path) -> dict:
    pr = [json.loads(l) for l in open(run_dir / "workspace" / ".prompts.jsonl", encoding="utf-8")]
    hit = None
    for p in pr:
        tools = [m for m in p["messages"] if m["role"] == "tool"]
        if tools and str(tools[-1].get("content", "")).startswith("evidence/e08.md lines"):
            hit = p
    if hit is None:
        raise SystemExit("decision prompt (after evidence/e08.md read) not found")
    return hit


def read_order(run_dir: Path) -> list[tuple[str, int, int]]:
    tr = [json.loads(l) for l in open(run_dir / "workspace" / ".trace.jsonl", encoding="utf-8")]
    seq = []
    for r in tr:
        if r.get("tool") == "read_file" and isinstance(r.get("args"), dict):
            a = r["args"]
            seq.append((str(a.get("path")), int(a.get("offset") or 1), int(a.get("limit") or 200)))
        if str((r.get("args") or {}).get("path", "")).endswith("e08.md"):
            break
    return seq


def rebuild(base: list[dict], seq: list[tuple[str, int, int]], k: int, tb: Toolbelt) -> list[dict]:
    """system, task, slots render (as recorded) + the last k reads raw, earlier reads absent."""
    head = copy.deepcopy(base[:3])
    msgs = list(head)
    for i, (path, off, lim) in enumerate(seq):
        if i < len(seq) - k:
            continue
        cid = f"probe{i:02d}xx"
        msgs.append({"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": path, "offset": off, "limit": lim})}}]})
        msgs.append({"role": "tool", "tool_call_id": cid, "content": tb.read_file(path, off, lim)})
    return msgs


def classify(res) -> tuple[str, str]:
    calls = res.tool_calls or []
    if not calls:
        return "text", ""
    fn = calls[0].get("function") or {}
    name = fn.get("name") or ""
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except Exception:  # noqa: BLE001
        args = {}
    if name in {"write_file", "finish"}:
        return "act", str(args.get("path") or "")
    if name in {"read_file", "grep", "list_dir"}:
        return "reread", str(args.get("path") or "")
    return name, ""


def main() -> int:
    load_dotenv()
    run_dir = Path(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    cfg = load_config()
    llm = LLMClient.from_config(cfg)
    import os as _os
    if _os.environ.get("ASCC_PROBE_TEMPERATURE"):
        llm.temperature = float(_os.environ["ASCC_PROBE_TEMPERATURE"])  # probe as a sample, not an argmax
    tb = Toolbelt(run_dir / "workspace")
    p = decision_prompt(run_dir)
    base = p["messages"]
    k_rec = sum(1 for m in base if m["role"] == "tool" and _HDR.match(str(m.get("content", ""))))
    seq = read_order(run_dir)
    print(f"model {llm.model} | decision step {p['step']} | {k_rec} raw pages as recorded | read order {len(seq)} pages")
    variants = {"recorded": base}
    ks = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [4, len(seq)]
    for k in ks:
        variants[f"k={k}"] = rebuild(base, seq, k, tb)
    results = []
    for name, msgs in variants.items():
        acts = rereads = 0
        for s in range(n):
            res = llm.complete(msgs, tools=TOOL_SCHEMAS)
            action, path = classify(res)
            acts += action == "act"
            rereads += action == "reread"
            results.append({"variant": name, "sample": s, "action": action, "path": path, "prompt_tokens": res.prompt_tokens})
            print(f"  {name:9s} sample {s}: {action:6s} {path}")
        print(f"{name}: act {acts}/{n}, reread {rereads}/{n}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "analysis" / f"divergence_probe_{stamp}.json"
    summary = {v: {"act": sum(1 for r in results if r["variant"] == v and r["action"] == "act"), "reread": sum(1 for r in results if r["variant"] == v and r["action"] == "reread"), "n": n, "prompt_tokens": max((r["prompt_tokens"] for r in results if r["variant"] == v), default=0)} for v in variants}
    out.write_text(json.dumps({"run_dir": run_dir.name, "decision_step": p["step"], "k_recorded": k_rec, "model": llm.model, "summary": summary, "results": results}, indent=1), encoding="utf-8")
    print("summary", json.dumps(summary))
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
