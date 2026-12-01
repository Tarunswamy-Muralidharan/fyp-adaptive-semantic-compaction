"""Run a condition × task matrix and write one NEW analysis/matrix_<backend>_<stamp>.json.

2026-09-20: this module used to also rewrite the rolling alias analysis/matrix_latest.json
on every run.  That file is a pre-existing analysis artifact and the build rules forbid
modifying any of them; a run on 2026-09-19T14:15:31Z overwrote it (its pre-overwrite bytes,
sha256 765ddab2..., were restored from backups/fyp_code_backup_20260919T135214Z.zip).
The alias is now on DO_NOT_WRITE and this module refuses to touch it -- the same rule
eval/matrix_traced.py already followed.  Read the newest timestamped file instead
(`python -m eval.summarize` picks it automatically).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compactor.policies import make_policy
from compactor.summarise import LLMSummariser
from eval.oracle_agent import run_oracle
from eval.tasks_index import load_task
from eval.verify import run_verify
from harness.agent import AgentRunner
from harness.env import load_config, load_dotenv
from harness.llm import LLMClient
from harness.tools import copy_workspace

# Pre-existing analysis artifacts this module must never rewrite (file names under analysis/).
DO_NOT_WRITE = frozenset({"matrix_latest.json"})


def write_rows(path: Path, rows: list[dict]) -> Path:
    """Write matrix rows to `path`, refusing any name on DO_NOT_WRITE."""
    if path.name in DO_NOT_WRITE:
        raise ValueError(
            f"refusing to write frozen analysis artifact {path.name}; "
            "write a NEW timestamped file instead"
        )
    path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return path


def run_one(task_id: str, condition: str, seed: int, backend: str, cfg: dict) -> dict:
    task = load_task(task_id)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = ROOT / "trajectories" / f"{task.id}_{condition}_{backend}_s{seed}_{stamp}"
    work = run_dir / "workspace"
    copy_workspace(task.workspace, work)
    run_dir.mkdir(parents=True, exist_ok=True)

    summariser = None
    llm = None
    harvester = None
    need_llm = backend == "llm" or condition == "C4N"
    if need_llm:
        llm = LLMClient.from_config(cfg)
        if condition in {"C2", "C3", "C8"}:
            # C8 is the ACON history-compressor port (compactor/acon_port.py). It does NOT call
            # LLMSummariser.summarise (that clips at 14k chars and sends our own prompt); it uses
            # summariser.client directly with ACON's system prompt and template. Without this
            # line the port has no client, logs `acon_no_compressor` and compacts to a placeholder,
            # which is how six runs on 2026-09-22 were wasted. tests/test_c8_acon.py pins it.
            summariser = LLMSummariser(llm)
        elif condition == "C4" and (cfg.get("adaptive") or {}).get("llm_strong"):
            summariser = LLMSummariser(llm)
        if condition == "C4N":
            import os

            from compactor.harvest import NeuralHarvester

            hid = os.environ.get("ASCC_HARVEST_PROMPT", "v1")
            harvester = NeuralHarvester(llm, prompt_id=hid)
    policy = make_policy(condition, cfg, summariser, harvester=harvester)
    verify = lambda ws: run_verify(task.dir, ws)

    if backend == "oracle":
        result = run_oracle(
            task_id=task.id,
            workspace=work,
            user_task=task.prompt,
            goal=task.goal,
            acceptance=task.acceptance,
            seed=seed,
            policy=policy,
            verify_fn=verify,
            cfg=cfg,
        )
    else:
        assert llm is not None
        runner = AgentRunner(llm, policy, cfg)
        result = runner.run(
            task_id=task.id,
            workspace=work,
            user_task=task.prompt,
            goal=task.goal,
            acceptance=task.acceptance,
            seed=seed,
            verify_fn=verify,
        )
    payload = result.as_dict()
    payload["backend"] = backend
    payload["run_dir"] = str(run_dir)
    (run_dir / "result.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"{task.id} {condition} {backend} success={payload['success']} "
        f"peak={payload['peak_tokens']} total={payload['total_tokens']} "
        f"steps={payload['steps']} reason={payload['reason']}"
    )
    return payload


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser()
    p.add_argument("--tasks", default="T02,T07,T01")
    p.add_argument("--conditions", default="C0,C1,C2,C3,C4")
    p.add_argument("--backend", default="oracle", choices=["oracle", "llm"])
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args(argv)

    cfg = load_config()
    rows = []
    for task_id in [t.strip() for t in args.tasks.split(",") if t.strip()]:
        for cond in [c.strip() for c in args.conditions.split(",") if c.strip()]:
            try:
                rows.append(run_one(task_id, cond, args.seed, args.backend, cfg))
                if args.backend == "llm":
                    time.sleep(2)
            except Exception as exc:  # noqa: BLE001
                print(f"ERROR {task_id} {cond}: {type(exc).__name__}: {exc}")
                rows.append(
                    {
                        "task_id": task_id,
                        "condition": cond,
                        "backend": args.backend,
                        "success": False,
                        "reason": f"crash:{exc}",
                    }
                )

    out_dir = ROOT / "analysis"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = write_rows(out_dir / f"matrix_{args.backend}_{stamp}.json", rows)

    print("\n=== table ===")
    print(f"{'task':<6}{'C':<4}{'ok':<5}{'peak':>8}{'total':>10}{'steps':>7}  reason")
    for r in rows:
        print(
            f"{r.get('task_id', '?'):<6}{r.get('condition', '?'):<4}"
            f"{str(r.get('success')):<5}{r.get('peak_tokens', 0):>8}"
            f"{r.get('total_tokens', 0):>10}{r.get('steps', 0):>7}  {r.get('reason', '')}"
        )
    print("wrote", path)
    print("note: analysis/matrix_latest.json is frozen and is no longer written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
