"""Oracle-only matrix runner with a per-run .trace.jsonl and a NEW output file only.

Why this exists (2026-09-19, T32C build):
  1. eval.oracle_agent.run_oracle never writes workspace/.trace.jsonl (only harness/agent.py does,
     for live runs), so bench.metrics.hop_coverage reports `no_trace` / `-/N` on every oracle run.
     Here Toolbelt.dispatch is wrapped, in this process only, to append one row per dispatched tool
     call in the same row shape harness/agent.py writes ({tool, hint, exit, args, ...}); the rows
     carry "source": "oracle_traced" instead of the live pt/est usage fields. The finalizer's
     write_file is recorded too, exactly as a live agent's would be.
  2. eval.matrix.main rewrites analysis/matrix_latest.json on every run; the build rules forbid
     modifying any existing analysis/*.json, so this writes only analysis/matrix_oracle_<stamp>.json
     (same row payloads as eval.matrix, same file-name pattern).
Backend is fixed to oracle: this module cannot make a model call.

Usage:
  python -m eval.matrix_traced --tasks T32C --conditions C0,C1 [--seed 0]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness import tools as _tools  # noqa: E402


def install_trace() -> None:
    """Wrap Toolbelt.dispatch so every call appends a row to <workspace>/.trace.jsonl."""
    if getattr(_tools.Toolbelt.dispatch, "_oracle_traced", False):
        return
    orig = _tools.Toolbelt.dispatch

    def dispatch(self, name, args):
        out, code, is_finish = orig(self, name, args)
        hint = ""
        if isinstance(args, dict):
            hint = str(args.get("path") or args.get("pattern") or args.get("command") or "")[:80]
        row = {"tool": name, "hint": hint, "exit": code, "args": args if isinstance(args, dict) else {},
               "assistant": "", "source": "oracle_traced"}
        try:
            (self.workspace / ".trace.jsonl").open("a", encoding="utf-8").write(json.dumps(row) + "\n")
        except OSError:
            pass
        return out, code, is_finish

    dispatch._oracle_traced = True  # type: ignore[attr-defined]
    _tools.Toolbelt.dispatch = dispatch  # type: ignore[method-assign]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tasks", default="T32C")
    p.add_argument("--conditions", default="C0,C1")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args(argv)

    install_trace()
    from eval.matrix import run_one  # noqa: WPS433 - after the wrap; imports no client for oracle
    from harness.env import load_config  # noqa: WPS433

    cfg = load_config()
    rows = []
    for task_id in [t.strip() for t in args.tasks.split(",") if t.strip()]:
        for cond in [c.strip() for c in args.conditions.split(",") if c.strip()]:
            try:
                rows.append(run_one(task_id, cond, args.seed, "oracle", cfg))
            except Exception as exc:  # noqa: BLE001
                print(f"ERROR {task_id} {cond}: {type(exc).__name__}: {exc}")
                rows.append({"task_id": task_id, "condition": cond, "backend": "oracle",
                             "success": False, "reason": f"crash:{exc}"})

    out_dir = ROOT / "analysis"
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"matrix_oracle_{stamp}.json"
    path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    print("\n=== table ===")
    print(f"{'task':<6}{'C':<4}{'ok':<5}{'peak':>8}{'total':>10}{'steps':>7}  reason")
    for r in rows:
        print(f"{r.get('task_id', '?'):<6}{r.get('condition', '?'):<4}{str(r.get('success')):<5}"
              f"{r.get('peak_tokens', 0):>8}{r.get('total_tokens', 0):>10}{r.get('steps', 0):>7}  {r.get('reason', '')}")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
