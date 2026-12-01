"""Phase C4 probe: estimate a model's safe raw window k* WITHOUT running a task.

For k in K, build one T31-shaped context: system prompt, the task prompt, the PROTECTED_SLOTS
render holding a certified note (Qn=answer) for all eight questions, and a history in which the
last k evidence pages are RAW and the rest are sketches. Ask for the next action. If the model
re-reads (read_file) it did not trust the notes at that k; if it writes answers.json it acted.
k*_probe = smallest k at which >= 2/3 of samples act. Compare with the live working set
(T31 on Codestral: fixed k=2 -> 2/3 completion, k=4 -> 3/3).

Usage: python -m eval.window_probe [samples_per_k]    (env: ASCC_MODEL, ASCC_BASE_URL, ASCC_PROMPT)
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from compactor.extractive import sketch  # noqa: E402
from harness.agent import SYSTEM_PROMPT, SYSTEM_PROMPT_V2, XML_TOOL  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.llm import LLMClient  # noqa: E402
from harness.slots import SlotStore  # noqa: E402
from harness.tools import TOOL_SCHEMAS, Toolbelt  # noqa: E402

T31 = ROOT / "tasks" / "T31_twohop_qa"
WS = T31 / "workspace"
KS = [0, 1, 2, 3, 4, 6, 8]


def main() -> int:
    load_dotenv()
    n_per_k = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cfg = load_config()
    llm = LLMClient.from_config(cfg)
    tb = Toolbelt(WS)
    prompt = (T31 / "prompt.md").read_text(encoding="utf-8")
    task = json.loads(json.dumps({}))  # placeholder
    goal = "Answer the eight questions from clues and evidence and write answers.json."
    acc = "workspace/answers.json holds all eight answers."
    try:
        import yaml  # type: ignore

        ty = yaml.safe_load((T31 / "task.yaml").read_text(encoding="utf-8"))
        goal, acc = ty.get("goal", goal), ty.get("acceptance", acc)
    except Exception:  # noqa: BLE001
        pass
    pages = []
    for i in range(1, 9):
        rel = f"evidence/e{i:02d}.md"
        dump = tb.read_file(rel, 1, 200)
        m = re.search(r"^\d*\|?ANSWER=(.+)$", dump, re.M)
        ans = (m.group(1).strip() if m else "")
        pages.append((rel, dump, i, ans))
    system = (SYSTEM_PROMPT_V2 if os.environ.get("ASCC_PROMPT") == "v2" else SYSTEM_PROMPT) + "\n" + XML_TOOL
    results = []
    for k in KS:
        for s_i in range(n_per_k):
            slots = SlotStore()
            slots.seed(goal, acc, "Stay in workspace. Preserve IDs, paths, errors.")
            for rel, dump, i, ans in pages:
                if ans:
                    slots._add_fact(f"Q{i}", ans)
            msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}, {"role": "user", "content": slots.render()}]
            raw_from = len(pages) - k
            for j, (rel, dump, i, ans) in enumerate(pages):
                cid = f"probe_{i}"
                msgs.append({"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": rel, "offset": 1, "limit": 200})}}]})
                body = dump if j >= raw_from else sketch(rel, 0, len(dump), [f"Q{i}:{ans}"] if ans else [])
                msgs.append({"role": "tool", "tool_call_id": cid, "content": body})
            res = llm.complete(msgs, tools=TOOL_SCHEMAS)
            calls = res.tool_calls or []
            name = (calls[0].get("function") or {}).get("name") if calls else None
            args = (calls[0].get("function") or {}).get("arguments") if calls else None
            action = "act" if name in {"write_file", "finish"} else ("reread" if name in {"read_file", "grep", "list_dir"} else ("text" if not calls else name))
            results.append({"k": k, "sample": s_i, "action": action, "tool": name, "args": (args or "")[:120], "prompt_tokens": res.prompt_tokens, "content": (res.content or "")[:200]})
            print(f"k={k} sample={s_i} -> {action:6s} {name} {str(args)[:60]}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "analysis" / f"window_probe_{stamp}.json"
    summary = {}
    for k in KS:
        rs = [r for r in results if r["k"] == k]
        summary[k] = {"act": sum(1 for r in rs if r["action"] == "act"), "reread": sum(1 for r in rs if r["action"] == "reread"), "other": sum(1 for r in rs if r["action"] not in {"act", "reread"}), "n": len(rs)}
    kstar = next((k for k in KS if summary[k]["n"] and summary[k]["act"] / summary[k]["n"] >= 2 / 3), None)
    out.write_text(json.dumps({"model": llm.model, "prompt": os.environ.get("ASCC_PROMPT", "default"), "samples_per_k": n_per_k, "summary": summary, "k_star_probe": kstar, "results": results}, indent=1), encoding="utf-8")
    print("summary:", {k: f"act {v['act']}/{v['n']}" for k, v in summary.items()}, "| k*_probe =", kstar)
    print("wrote", out.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
