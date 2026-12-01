"""OLS peak vs N. Writes a NEW timestamped JSON. Does not overwrite inputs."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def ols(xs: list[float], ys: list[float]) -> dict:
    n = len(xs)
    if n < 2:
        return {"n": n, "slope": None, "intercept": None, "r2": None}
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    slope = num / den if den else 0.0
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = 1.0 - ss_res / ss_tot if ss_tot else 1.0
    return {
        "n": n,
        "slope": round(slope, 4),
        "intercept": round(intercept, 2),
        "r2": round(r2, 6),
        "xs": xs,
        "ys": ys,
    }


def load_rows(paths: list[Path]) -> list[dict]:
    rows = []
    for p in paths:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for r in data:
                r = dict(r)
                r["_src"] = p.name
                rows.append(r)
    return rows


def main() -> int:
    paths = [Path(a) for a in sys.argv[1:] if not a.startswith("-")] or [
        ROOT / "analysis" / "horizon_oracle_20260816T162358Z.json",
        ROOT / "analysis" / "horizon_oracle_20260816T170238Z.json",
        ROOT / "analysis" / "horizon_oracle_20260816T170340Z.json",
    ]
    rows = load_rows(paths)
    out: dict = {"sources": [p.name for p in paths], "fits": {}}
    for cond in ("C0", "C4"):
        include_fail = "--include-fail" in sys.argv
        pts = [
            (int(r["horizon"]), int(r["peak_tokens"]))
            for r in rows
            if r.get("condition") == cond
            and (r.get("success") is True or (include_fail and cond == "C0"))
        ]
        # unique N: average peaks if several seeds
        by_n: dict[int, list[int]] = {}
        for n, pk in pts:
            by_n.setdefault(n, []).append(pk)
        xs = sorted(by_n)
        ys = [sum(by_n[n]) / len(by_n[n]) for n in xs]
        fit = ols([float(x) for x in xs], ys)
        fit["points"] = {str(n): by_n[n] for n in xs}
        out["fits"][cond] = fit
    c0 = out["fits"]["C0"].get("slope")
    c4 = out["fits"]["C4"].get("slope")
    out["slope_ratio_c0_over_c4"] = (
        round(c0 / c4, 2) if c0 and c4 else None
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = ROOT / "analysis" / f"horizon_slopes_{stamp}.json"
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out["fits"], indent=2))
    print("ratio C0/C4 slope", out["slope_ratio_c0_over_c4"])
    print("wrote", dest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
