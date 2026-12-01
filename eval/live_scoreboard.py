"""Build a live C0/C4/C6 scoreboard from existing matrix_llm JSON files.

Does not call InferX. Writes a NEW timestamped JSON only.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WANTED = {
    ("T20", "C0"),
    ("T20", "C4"),
    ("T20", "C6"),
    ("T30", "C0"),
    ("T30", "C4"),
    ("T30", "C6"),
    ("T31", "C0"),
    ("T31", "C4"),
    ("T31", "C6"),
}


def main() -> int:
    rows = []
    for fp in sorted((ROOT / "analysis").glob("matrix_llm_*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(data, list):
            continue
        for rec in data:
            if not isinstance(rec, dict):
                continue
            key = (rec.get("task_id"), rec.get("condition"))
            if key not in WANTED:
                continue
            rows.append(
                {
                    "task_id": rec.get("task_id"),
                    "condition": rec.get("condition"),
                    "model": rec.get("model"),
                    "success": rec.get("success"),
                    "reason": rec.get("reason"),
                    "peak_tokens": rec.get("peak_tokens"),
                    "total_tokens": rec.get("total_tokens"),
                    "steps": rec.get("steps"),
                    "src": fp.name,
                }
            )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = ROOT / "analysis" / f"live_scoreboard_{stamp}.json"
    dest.write_text(json.dumps({"n": len(rows), "rows": rows}, indent=2), encoding="utf-8")
    print(f"{'task':<6}{'C':<5}{'ok':<6}{'peak':>8}{'total':>10}{'steps':>6}  model  reason  src")
    for r in rows:
        print(
            f"{str(r['task_id']):<6}{str(r['condition']):<5}{str(r['success']):<6}"
            f"{r.get('peak_tokens') or 0:>8}{r.get('total_tokens') or 0:>10}"
            f"{r.get('steps') or 0:>6}  {r.get('model')}  {r.get('reason')}  {r['src']}"
        )
    print("wrote", dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
