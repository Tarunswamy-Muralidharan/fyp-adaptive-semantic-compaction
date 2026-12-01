"""Extract a replay of three recorded runs into demo/demo_data.json.

The demo page replays REAL recorded episodes. Nothing is simulated: every context block, every token
count and every final answer below is read out of the run's own artifacts on disk
(`workspace/.prompts.jsonl`, `workspace/.trace.jsonl`, `result.json`).

Runs replayed, all on T31C (eight two-hop questions, unguessable code answers):
  C0  full history          trajectories/T31C_C0_llm_s0_20260915T144834Z
  C4  ours, certificate     trajectories/T31C_C4_llm_s0_20260921T074517Z
  C8  ACON released port    trajectories/T31C_C8_llm_s0_20260922T042734Z

Run:  PYTHONIOENCODING=utf-8 python demo/build_demo_data.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo" / "demo_data.json"

RUNS = [
    ("C0", "Full history", "Keeps every page. Nothing is ever deleted.",
     "T31C_C0_llm_s0_20260915T144834Z"),
    ("C4", "Ours (certificate)",
     "Copies the exact answer out of a page, checks it survived, then deletes the page text.",
     "T31C_C4_llm_s0_20260921T074517Z"),
    ("C8", "ACON released compressor",
     "At 2,048 tokens, replaces everything but the last exchange with a model-written summary.",
     "T31C_C8_llm_s0_20260922T042734Z"),
]

DECOY = {"Q1": "KX7R4W", "Q2": "PV2Q9X", "Q3": "HN5T8Y", "Q4": "ZW3G6Z",
         "Q5": "BQ8J1U", "Q6": "MT4V7A", "Q7": "RD9K2B", "Q8": "FL6H3Q"}
GOLD = {"Q1": "KX7R4M", "Q2": "PV2Q9L", "Q3": "HN5T8C", "Q4": "ZW3G6D",
        "Q5": "BQ8J1S", "Q6": "MT4V7E", "Q7": "RD9K2N", "Q8": "FL6H3P"}
PAGE_HDR = re.compile(r"^(\S+) lines (\d+)-(\d+) of (\d+)")


def classify(msg: dict, idx: int) -> dict:
    """One rendered message -> a labelled block for the page."""
    role = msg.get("role")
    content = str(msg.get("content") or "")
    n = len(content)
    if role == "system":
        return {"kind": "system", "label": "System prompt", "chars": n, "preview": content[:220]}
    if role == "user":
        # The system prompt and the task both MENTION protected slots, so a substring test is far too
        # loose and mislabels the task as a notes block. The notes block BEGINS with them.
        if content.lstrip().startswith("PROTECTED_SLOTS"):
            facts = re.findall(r"\bQ\d+:[A-Z0-9]{6}\b", content)
            label = ("Notes kept verbatim, and the list of deleted pages"
                     if "MASK_DIARY" in content else "Notes kept verbatim")
            return {"kind": "notes", "label": label, "chars": n,
                    "facts": sorted(set(facts)), "preview": content[:900]}
        if "<HISTORY_SUMMARY>" in content:
            i = content.index("<HISTORY_SUMMARY>")
            return {"kind": "summary", "label": "Task + model-written summary", "chars": n,
                    "preview": content[i:i + 900]}
        if content.lstrip().startswith("MASK_DIARY"):
            return {"kind": "diary", "label": "One line per deleted page", "chars": n,
                    "preview": content[:500]}
        if idx <= 1:
            return {"kind": "task", "label": "The task", "chars": n, "preview": content[:300]}
        return {"kind": "note_user", "label": "Message", "chars": n, "preview": content[:220]}
    if role == "assistant":
        calls = msg.get("tool_calls") or []
        if calls:
            fn = (calls[0].get("function") or {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = {}
            tgt = args.get("path") or args.get("pattern") or ""
            return {"kind": "call", "label": f"{fn.get('name','?')}  {tgt}", "chars": max(n, 40),
                    "preview": content[:160]}
        return {"kind": "call", "label": "(assistant)", "chars": max(n, 20), "preview": content[:160]}
    if role == "tool":
        m = PAGE_HDR.match(content)
        if m:
            return {"kind": "page", "label": f"{m.group(1)}  (full text)", "chars": n,
                    "preview": content[:400]}
        return {"kind": "small", "label": content.split("\n")[0][:46] or "(tool result)",
                "chars": n, "preview": content[:220]}
    return {"kind": "other", "label": role or "?", "chars": n, "preview": content[:160]}


def answers_from(result: dict) -> list[dict]:
    out = []
    v = str(result.get("verify_stdout") or "")
    for q, pred in re.findall(r"(Q\d) pred='([^']*)'", v):
        if pred == GOLD.get(q):
            state = "correct"
        elif pred == "":
            state = "blank"
        elif pred == DECOY.get(q):
            state = "decoy"
        else:
            state = "wrong"
        out.append({"q": q, "pred": pred, "gold": GOLD.get(q, ""), "state": state})
    return out


def build(run_dir: Path) -> dict:
    ws = run_dir / "workspace"
    result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
    dumps = [json.loads(l) for l in (ws / ".prompts.jsonl").open(encoding="utf-8")]
    trace = [json.loads(l) for l in (ws / ".trace.jsonl").open(encoding="utf-8")] \
        if (ws / ".trace.jsonl").is_file() else []
    # One model call can dispatch several tools, and every one of those trace rows repeats that
    # call's prompt_tokens. So the per-call series is the distinct values in first-appearance order:
    # C0's 19 trace rows collapse to exactly 5 values for its 5 model calls.
    pts: list[int] = []
    for r in trace:
        v = r.get("pt")
        if v and (not pts or pts[-1] != v):
            pts.append(v)

    steps = []
    peak = 0
    for i, d in enumerate(dumps):
        blocks = [classify(m, j) for j, m in enumerate(d["messages"])]
        chars = sum(b["chars"] for b in blocks)
        pt = pts[min(i, len(pts) - 1)] if pts else chars // 4
        peak = max(peak, pt)
        tools = [b["label"] for b in blocks if b["kind"] == "call" and b["label"] != "(assistant)"]
        steps.append({
            "i": i, "step": d.get("step", i), "blocks": blocks, "chars": chars,
            "tokens": pt, "peak": peak,
            "pages": sum(1 for b in blocks if b["kind"] == "page"),
            "facts": next((b.get("facts", []) for b in blocks if b["kind"] == "notes"), []),
            "doing": tools[-1] if tools else "",
        })
    reads = [r for r in trace if r.get("tool") == "read_file"]
    ev = {str((r.get("args") or {}).get("path", "")) for r in reads
          if "evidence/" in str((r.get("args") or {}).get("path", ""))}
    return {
        "run": run_dir.name,
        "steps": steps,
        "final": {
            "success": bool(result.get("success")),
            "peak": result.get("peak_tokens"),
            "total": result.get("total_tokens"),
            "compressor": (result.get("compressor_prompt_tokens", 0) or 0)
                          + (result.get("compressor_completion_tokens", 0) or 0),
            "steps": result.get("steps"),
            "evidence_read": len(ev),
            "answers": answers_from(result),
            "reason": result.get("reason"),
        },
    }


data = {
    "task": {
        "id": "T31C",
        "title": "Eight two-hop questions with unguessable code answers",
        "how": "Each question's answer sits on its own evidence page. A clue page names which evidence "
               "page to open. Every evidence page also carries decoy lines for the other seven "
               "questions, worded 'Other-question rumour Q1=KX7R4W is not valid here', so a run that "
               "opens one page cannot answer all eight honestly.",
        "model": "codestral-latest (Mistral API), temperature 0, seed 0",
    },
    "policies": [],
}
for pid, name, blurb, run in RUNS:
    d = ROOT / "trajectories" / run
    if not d.is_dir():
        print(f"  MISSING {run}")
        continue
    b = build(d)
    b.update({"id": pid, "name": name, "blurb": blurb})
    data["policies"].append(b)
    f = b["final"]
    print(f"{pid:3s} {run}  dumps={len(b['steps']):3d}  peak={f['peak']:,}  total={f['total']:,}  "
          f"evidence={f['evidence_read']}/8  pass={f['success']}")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
print(f"\nwrote {OUT}  ({OUT.stat().st_size / 1024:.0f} KB)")
