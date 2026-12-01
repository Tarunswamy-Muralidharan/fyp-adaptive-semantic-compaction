"""Run one (task, condition, seed) episode."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compactor.policies import make_policy
from compactor.summarise import LLMSummariser
from eval.tasks_index import load_task
from eval.verify import run_verify
from harness.agent import AgentRunner
from harness.env import load_config, load_dotenv
from harness.llm import LLMClient
from harness.tools import copy_workspace


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser()
    p.add_argument("--task", required=True, help="Task id, e.g. T02")
    p.add_argument("--condition", default="C0", choices=["C0", "C1", "C2", "C3", "C4"])
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--config", type=Path, default=None)
    args = p.parse_args(argv)

    cfg = load_config(args.config)
    task = load_task(args.task)
    llm = LLMClient.from_config(cfg)
    need_sum = args.condition in {"C2", "C3", "C4"}
    summariser = LLMSummariser(llm) if need_sum else None
    policy = make_policy(args.condition, cfg, summariser)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = ROOT / "trajectories" / f"{task.id}_{args.condition}_s{args.seed}_{stamp}"
    work = run_dir / "workspace"
    copy_workspace(task.workspace, work)
    run_dir.mkdir(parents=True, exist_ok=True)

    runner = AgentRunner(llm, policy, cfg)
    result = runner.run(
        task_id=task.id,
        workspace=work,
        user_task=task.prompt,
        goal=task.goal,
        acceptance=task.acceptance,
        seed=args.seed,
        verify_fn=lambda ws: run_verify(task.dir, ws),
    )
    out = result.as_dict()
    out["run_dir"] = str(run_dir)
    (run_dir / "result.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
