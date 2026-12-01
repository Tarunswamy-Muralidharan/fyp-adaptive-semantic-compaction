"""P7: step inflation C4 vs C0 from JSON artifacts already on disk.

Does not run models. Only reads analysis/matrix_*.json that contain both C0 and C4.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis" / "step_inflation.json"


def _load_rows() -> list[dict]:
    rows = []
    for fp in sorted((ROOT / "analysis").glob("matrix_*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(data, list):
            continue
        for rec in data:
            if not isinstance(rec, dict):
                continue
            rec = dict(rec)
            rec["_src"] = fp.name
            rows.append(rec)
    return rows


def main() -> int:
    rows = _load_rows()
    pairs = []
    seen = set()
    for rec in rows:
        key = (rec.get("task_id"), rec.get("backend"), rec.get("seed"), rec.get("model"), rec.get("condition"))
        # latest-wins per key
        seen.add(key)
    # group by task/backend/seed/model
    buckets: dict[tuple, dict[str, dict]] = {}
    for rec in rows:
        if rec.get("condition") not in {"C0", "C4", "C4N"}:
            continue
        if rec.get("success") is not True:
            continue
        bkey = (
            rec.get("task_id"),
            rec.get("backend"),
            rec.get("seed"),
            rec.get("model") or "",
        )
        buckets.setdefault(bkey, {})[rec["condition"]] = rec

    for bkey, conds in sorted(buckets.items()):
        if "C0" not in conds or "C4" not in conds:
            continue
        c0, c4 = conds["C0"], conds["C4"]
        s0, s4 = int(c0.get("steps") or 0), int(c4.get("steps") or 0)
        if not s0:
            continue
        pairs.append(
            {
                "task_id": bkey[0],
                "backend": bkey[1],
                "seed": bkey[2],
                "model": bkey[3],
                "c0_steps": s0,
                "c4_steps": s4,
                "step_ratio": round(s4 / s0, 3),
                "c0_peak": c0.get("peak_tokens"),
                "c4_peak": c4.get("peak_tokens"),
                "c0_src": c0.get("_src"),
                "c4_src": c4.get("_src"),
            }
        )

    out = {"n_pairs": len(pairs), "pairs": pairs}
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"{'task':<8}{'be':<8}{'seed':<6}{'model':<28}{'C0':>6}{'C4':>6}{'ratio':>8}  src")
    for p in pairs:
        print(
            f"{str(p['task_id']):<8}{str(p['backend']):<8}{str(p['seed']):<6}"
            f"{str(p['model'])[:28]:<28}{p['c0_steps']:>6}{p['c4_steps']:>6}"
            f"{p['step_ratio']:>8.3f}  {p['c4_src']}"
        )
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
