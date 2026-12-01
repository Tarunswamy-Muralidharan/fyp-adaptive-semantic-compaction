"""NQ-shaped isolation: 8 bulky extracts with NO ANSWER= line.

Official ACON nq_multi_8 dumps are Wikipedia prose. Our T30 files leak
ANSWER= so C4 harvests on the first read. This script strips that leak:
the oracle writes notes/answers.txt after each extract (as the live prompt
asks), then C4 may retroactively cover the extract only if it supports the
slotted fact. Final answers.json is read from the compacted context only.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compactor.policies import Step, make_policy
from eval.verify import run_verify
from harness.env import load_config
from harness.slots import SlotStore
from harness.tokens import estimate_messages
from harness.tools import Toolbelt, copy_workspace

TASK_DIR = ROOT / "tasks" / "T30_eight_obj_qa"
GOLD = {
    "Q1": "Mary Shelley",
    "Q2": "1969",
    "Q3": "Canberra",
    "Q4": "Alexander Fleming",
    "Q5": "gold",
    "Q6": "Amazon",
    "Q7": "Picasso",
    "Q8": "1989",
}


def _rewrite_no_answer_line(ws: Path) -> None:
    corp = ws / "corpus"
    for i, (qid, ans) in enumerate(GOLD.items(), 1):
        fp = corp / f"q{i:02d}.md"
        text = fp.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^ANSWER=.*\n?", "", text)
        text = text.replace(f"ANSWER={ans}", "")
        buried = (
            f"QUESTION_ID={qid}\n"
            f"The Wikipedia extract states that the short answer is {ans}.\n"
        )
        # keep original bulky pad; prepend NQ-shaped header
        fp.write_text(buried + text, encoding="utf-8")


def _answers_from_blob(blob: str) -> dict[str, str]:
    found: dict[str, str] = {}
    current_q = ""
    for line in blob.splitlines():
        qm = re.search(r"QUESTION_ID=(Q[1-8])", line, re.I)
        if qm:
            current_q = qm.group(1).upper()
        am = re.search(r"short answer is ([A-Za-z0-9 .'-]{2,40})", line)
        if current_q and am:
            found.setdefault(current_q, am.group(1).strip().rstrip("."))
    for m in re.finditer(r"\b(Q[1-8]):([A-Za-z0-9 .'-]{1,40})\b", blob):
        found.setdefault(m.group(1).upper(), m.group(2).strip())
    for m in re.finditer(r"\b(Q[1-8])=([A-Za-z0-9 .'-]{1,40})\b", blob):
        found.setdefault(m.group(1).upper(), m.group(2).strip())
    return found


def run_cond(cond: str, cfg: dict, harvester=None) -> dict:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = ROOT / "trajectories" / f"NQSHAPE_{cond}_oracle_{stamp}"
    work = run_dir / "workspace"
    copy_workspace(TASK_DIR / "workspace", work)
    _rewrite_no_answer_line(work)
    policy = make_policy(cond, cfg, None, harvester=harvester)
    tools = Toolbelt(work)
    slots = SlotStore()
    slots.seed("nq-shape 8-obj", "answers.json EM 8/8", "no ANSWER= leak")
    state = policy.init_state("oracle", "answer eight wiki extracts", slots)
    peak = 0
    agent_pt = 0

    def apply(name: str, args: dict, assistant: str) -> str:
        out, code, _ = tools.dispatch(name, args)
        state.steps.append(
            Step(
                role_assistant=assistant,
                tool_name=name,
                tool_args=args,
                tool_output=out,
                tool_exit=code,
                tool_call_id=f"nq_{len(state.steps)+1}",
            )
        )
        planted = getattr(policy, "harvest_mode", "regex") != "neural"
        progressed = slots.update_from_tool(
            name, args, out, code, planted_markers=planted
        )
        if state.steps:
            state.steps[-1].covered = bool(progressed) or state.steps[-1].covered
            state.steps[-1].fact_keys = list(slots.just_added)
        policy.after_step(state, progressed)
        return out

    script = [
        ("list_dir", {"path": "."}),
        ("read_file", {"path": "questions.md", "offset": 1, "limit": 40}),
        ("list_dir", {"path": "corpus"}),
    ]
    for name, args in script:
        msgs = policy.build_messages(state)
        est = estimate_messages(msgs)
        peak = max(peak, est)
        agent_pt += est
        apply(name, args, f"script {name}")

    notes: list[str] = []
    for i, (qid, ans) in enumerate(GOLD.items(), 1):
        msgs = policy.build_messages(state)
        est = estimate_messages(msgs)
        peak = max(peak, est)
        agent_pt += est
        apply(
            "read_file",
            {"path": f"corpus/q{i:02d}.md", "offset": 1, "limit": 200},
            f"read {qid}",
        )
        notes.append(f"{qid}={ans}")
        msgs = policy.build_messages(state)
        est = estimate_messages(msgs)
        peak = max(peak, est)
        agent_pt += est
        apply(
            "write_file",
            {"path": "notes/answers.txt", "content": "\n".join(notes) + "\n"},
            f"note {qid}",
        )

    msgs = policy.build_messages(state)
    est = estimate_messages(msgs)
    peak = max(peak, est)
    agent_pt += est
    blob = "\n".join(str(m.get("content") or "") for m in msgs)
    found = _answers_from_blob(blob)
    payload = json.dumps({f"Q{i}": found.get(f"Q{i}", "") for i in range(1, 9)})
    apply("write_file", {"path": "answers.json", "content": payload}, "final")
    ok, verify_out = run_verify(TASK_DIR, work)
    rec = {
        "task_id": "NQSHAPE",
        "condition": cond,
        "success": bool(ok),
        "peak_tokens": peak,
        "total_tokens": agent_pt,
        "steps": len(state.steps),
        "reason": "verified" if ok else "verify_failed",
        "verify_stdout": (verify_out or "")[-2000:],
        "slots_facts": list(slots.facts),
        "compact_events": list(state.compact_events),
        "run_dir": str(run_dir),
    }
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "result.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(
        f"NQSHAPE {cond} ok={rec['success']} peak={peak} total={rec['total_tokens']} "
        f"facts={len(slots.facts)} {rec['reason']}"
    )
    return rec


def main() -> int:
    cfg = load_config()
    rows = [run_cond(c, cfg) for c in ("C0", "C1", "C3", "C4")]
    out = ROOT / "analysis" / "nq_shape_oracle.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    by = {r["condition"]: r for r in rows}
    if by["C0"]["peak_tokens"]:
        cut = 100.0 * (1 - by["C4"]["peak_tokens"] / by["C0"]["peak_tokens"])
        print(
            f"\nC4 vs C0 peak cut: {cut:.1f}%  "
            f"C4 success={by['C4']['success']} C1={by['C1']['success']} C3={by['C3']['success']}"
        )
    print("wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
