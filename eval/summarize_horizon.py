"""Print N* table from a horizon JSON artifact."""

from __future__ import annotations

import json
import sys
from pathlib import Path

CONDS = ("C0", "C1", "C2", "C3", "C4", "C5", "C6")


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "analysis/horizon_oracle_20260816T162004Z.json")
    rows = json.loads(path.read_text(encoding="utf-8"))
    hs = sorted({r["horizon"] for r in rows})
    conds = [c for c in CONDS if any(r["condition"] == c for r in rows)]
    print("artifact", path, "n_rows", len(rows), "horizons", hs, "conds", conds)
    header = f"{'N':<5}" + "".join(f"{c:<12}" for c in conds)
    print(header)
    for n in hs:
        line = f"{n:<5}"
        for c in conds:
            hits = [r for r in rows if r["horizon"] == n and r["condition"] == c]
            if not hits:
                line += f"{'--':<12}"
                continue
            r = hits[0]
            mark = "PASS" if r["success"] else "FAIL"
            line += f"{mark} {r['peak_tokens']:<7}"
        print(line)
    print("N* first fail:")
    for c in conds:
        fail = None
        for n in hs:
            hits = [r for r in rows if r["horizon"] == n and r["condition"] == c]
            if hits and not hits[0]["success"]:
                fail = n
                break
        print(f"  {c}: {fail if fail is not None else 'no fail in sweep'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
