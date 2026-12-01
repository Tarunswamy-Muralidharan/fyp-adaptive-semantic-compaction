"""Pretty-print the newest analysis/matrix_<backend>_<stamp>.json.

2026-09-20: this used to read the rolling alias analysis/matrix_latest.json.  That alias is
a frozen pre-existing artifact (eval.matrix no longer writes it, see eval/matrix.py), so
reading it would now print stale 2026-09-15 rows.  The newest timestamped matrix file is
used instead; pass an explicit path to read any other one.

Usage:
  python -m eval.summarize [analysis/matrix_oracle_20260919T141531Z.json]
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STAMPED = re.compile(r"^matrix_(?:oracle|llm)_(\d{8}T\d{6}Z)\.json$")


def newest_matrix_file() -> Path:
    """Newest analysis/matrix_<backend>_<stamp>.json by stamp, else the frozen alias."""
    adir = ROOT / "analysis"
    stamped = []
    for p in adir.glob("matrix_*.json"):
        m = STAMPED.match(p.name)
        if m:
            stamped.append((m.group(1), p))
    if stamped:
        return max(stamped, key=lambda t: t[0])[1]
    return adir / "matrix_latest.json"


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv:
        path = Path(argv[0])
        if not path.exists() and not path.is_absolute():
            path = ROOT / path
    else:
        path = newest_matrix_file()
    print("reading", path)
    rows = json.loads(path.read_text(encoding="utf-8"))
    print(f"{'task':<6}{'C':<4}{'be':<8}{'ok':<5}{'peak':>8}{'total':>10}{'steps':>7}  reason")
    for r in rows:
        print(
            f"{r.get('task_id','?'):<6}{r.get('condition','?'):<4}"
            f"{r.get('backend','?'):<8}{str(r.get('success')):<5}"
            f"{r.get('peak_tokens',0):>8}{r.get('total_tokens',0):>10}"
            f"{r.get('steps',0):>7}  {r.get('reason','')}"
        )
    for tid in ("T02", "T20", "T21"):
        subset = [r for r in rows if r.get("task_id") == tid]
        by_c = {r["condition"]: r for r in subset if "condition" in r}
        if "C0" in by_c and "C4" in by_c and by_c["C0"].get("peak_tokens"):
            c0, c4 = by_c["C0"], by_c["C4"]
            if c0["peak_tokens"]:
                save = 100.0 * (1 - c4["peak_tokens"] / c0["peak_tokens"])
                print(
                    f"\n{tid} peak save C4 vs C0: {save:.1f}%  "
                    f"(C0={c0['peak_tokens']} C4={c4['peak_tokens']})"
                )
                print(
                    f"{tid} success C0={c0.get('success')} "
                    f"C1={by_c.get('C1', {}).get('success')} C4={c4.get('success')}"
                )


if __name__ == "__main__":
    main()
