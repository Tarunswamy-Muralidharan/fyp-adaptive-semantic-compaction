"""Horizon sweep: at what N do published-style policies fail while C4 still works?

This is the number ACON / AgentDiet do not report: critical chain length N*.
Oracle only. Does not call InferX / --backend llm.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tasks.T20_packet_chain.make_packets import generate
from compactor.policies import POLICIES, make_policy
from eval.oracle_agent import run_oracle
from eval.verify import run_verify
from harness.env import load_config
from harness.tools import copy_workspace

TASK_DIR = ROOT / "tasks" / "T20_packet_chain"
HORIZONS = (6, 9, 12, 15, 18, 24, 30)
CORE_CONDS = ("C0", "C1", "C2", "C3", "C4", "C5")


def sweep_conditions(extra: str | None = None) -> tuple[str, ...]:
    """C0–C5 always. C6 only if registered in POLICIES (P2 hook)."""
    conds = list(CORE_CONDS)
    if extra:
        requested = [c.strip() for c in extra.split(",") if c.strip()]
        unknown = [c for c in requested if c not in POLICIES]
        if unknown:
            raise SystemExit(f"unknown conditions (not in POLICIES): {unknown}")
        return tuple(requested)
    if "C6" in POLICIES:
        conds.append("C6")
    return tuple(conds)


def _parse_ints(raw: str, default: tuple[int, ...]) -> tuple[int, ...]:
    if not raw:
        return default
    return tuple(int(x.strip()) for x in raw.split(",") if x.strip())


def _nstar(rows: list[dict], cond: str, seed: int, horizons: tuple[int, ...]) -> dict:
    fail_at = None
    fail_reason = None
    last_ok = None
    for n in horizons:
        hit = next(
            (
                r
                for r in rows
                if r.get("horizon") == n
                and r.get("condition") == cond
                and int(r.get("seed", 0)) == seed
            ),
            None,
        )
        if hit is None:
            continue
        if hit.get("success"):
            last_ok = n
            continue
        fail_at = n
        fail_reason = hit.get("reason")
        break
    return {
        "condition": cond,
        "seed": seed,
        "nstar": fail_at,
        "reason": fail_reason,
        "last_success": last_ok,
        "label": f"N*={fail_at}" if fail_at is not None else "no fail in sweep",
    }


def run_sweep(
    *,
    horizons: tuple[int, ...],
    conditions: tuple[str, ...],
    seeds: tuple[int, ...],
    cfg: dict,
    prior: list[dict] | None = None,
) -> list[dict]:
    src = ROOT / "trajectories" / "_horizon_src"
    rows: list[dict] = []
    prior = list(prior or [])
    try:
        for seed in seeds:
            for n in horizons:
                generate(n, src, seed=seed)
                for cond in conditions:
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                    run_dir = ROOT / "trajectories" / f"HZ{n}_{cond}_s{seed}_oracle_{stamp}"
                    work = run_dir / "workspace"
                    copy_workspace(src, work)
                    policy = make_policy(cond, cfg, summariser=None)
                    result = run_oracle(
                        task_id="T20",
                        workspace=work,
                        user_task=f"Follow {n} packets and write ticket.json.",
                        goal="reconstruct ticket from authentic seals",
                        acceptance="ticket.json matches gold.txt",
                        seed=seed,
                        policy=policy,
                        verify_fn=lambda ws: run_verify(TASK_DIR, ws),
                        cfg=cfg,
                    )
                    rec = result.as_dict()
                    rec["horizon"] = n
                    rec["backend"] = "oracle"
                    rec["seed"] = seed
                    rows.append(rec)
                    print(
                        f"seed={seed} N={n:<3} {cond} ok={rec['success']} "
                        f"peak={rec['peak_tokens']} total={rec['total_tokens']} "
                        f"{rec['reason']}",
                        flush=True,
                    )
    finally:
        # Restore default 12-packet T20 (canonical SEALS_12, seed 0).
        generate(12, TASK_DIR / "workspace", seed=0)
        if src.exists():
            shutil.rmtree(src, ignore_errors=True)
    return rows


def write_outputs(
    rows: list[dict],
    horizons: tuple[int, ...],
    conditions: tuple[str, ...],
    stamp_only: bool = False,
) -> Path:
    analysis = ROOT / "analysis"
    analysis.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stamped = analysis / f"horizon_oracle_{stamp}.json"
    out = analysis / "horizon_oracle.json"
    payload = json.dumps(rows, indent=2)
    stamped.write_text(payload, encoding="utf-8")
    if not stamp_only:
        out.write_text(payload, encoding="utf-8")

    print("\n=== critical horizon (first N where success is False) ===")
    seeds = sorted({int(r.get("seed", 0)) for r in rows})
    for seed in seeds:
        print(f"  -- seed {seed} --")
        for cond in conditions:
            info = _nstar(rows, cond, seed, horizons)
            extra = f" ({info['reason']})" if info["reason"] else ""
            print(f"    {cond}: {info['label']}{extra}")

    print("\n=== peak save C4 vs C0 (success only) ===")
    for seed in seeds:
        for n in horizons:
            try:
                c0 = next(
                    r
                    for r in rows
                    if r["horizon"] == n and r["condition"] == "C0" and int(r.get("seed", 0)) == seed
                )
                c4 = next(
                    r
                    for r in rows
                    if r["horizon"] == n and r["condition"] == "C4" and int(r.get("seed", 0)) == seed
                )
            except StopIteration:
                continue
            if c0["success"] and c4["success"] and c0["peak_tokens"]:
                save = 100.0 * (1 - c4["peak_tokens"] / c0["peak_tokens"])
                print(
                    f"  seed={seed} N={n}: C4 peak {c4['peak_tokens']} vs C0 "
                    f"{c0['peak_tokens']}  ({save:.1f}% )"
                )
    print("wrote", stamped)
    if not stamp_only:
        print("wrote", out)
    return stamped if stamp_only else out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Oracle N* sweep on T20 packet-chain")
    p.add_argument(
        "--seeds",
        default="0",
        help="comma-separated seeds (default 0). Use 0,1 for a second chain on N>12.",
    )
    p.add_argument(
        "--horizons",
        default=",".join(str(n) for n in HORIZONS),
        help="comma-separated packet counts",
    )
    p.add_argument(
        "--conditions",
        default="",
        help="comma-separated policies; default C0–C5 plus C6 if registered",
    )
    p.add_argument(
        "--append",
        action="store_true",
        help="keep existing analysis/horizon_oracle.json rows and add this run",
    )
    p.add_argument(
        "--stamp-only",
        action="store_true",
        help="write only a new timestamped JSON; do not overwrite horizon_oracle.json",
    )
    args = p.parse_args(argv)

    horizons = _parse_ints(args.horizons, HORIZONS)
    seeds = _parse_ints(args.seeds, (0,))
    conditions = sweep_conditions(args.conditions or None)
    if "C6" not in POLICIES and (not args.conditions or "C6" not in args.conditions):
        print("C6 not in POLICIES; skipped (hook).", flush=True)

    cfg = load_config()
    prior: list[dict] = []
    prev_path = ROOT / "analysis" / "horizon_oracle.json"
    if args.append and prev_path.is_file():
        try:
            loaded = json.loads(prev_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            loaded = []
        if isinstance(loaded, list):
            incoming = {(n, c, s) for n in horizons for c in conditions for s in seeds}
            prior = [
                r
                for r in loaded
                if (r.get("horizon"), r.get("condition"), int(r.get("seed", 0))) not in incoming
            ]
    rows = run_sweep(
        horizons=horizons, conditions=conditions, seeds=seeds, cfg=cfg, prior=prior
    )
    write_outputs(prior + rows, horizons, conditions, stamp_only=args.stamp_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
