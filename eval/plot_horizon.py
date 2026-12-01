"""Read analysis/horizon_oracle.json → CSV + markdown (+ optional SVG).

No extra pip deps. Numbers come only from the JSON on disk.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eval.horizon import HORIZONS, _nstar


def load_rows(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "rows" in data:
        data = data["rows"]
    if not isinstance(data, list):
        raise SystemExit(f"{path} is not a JSON list of run records")
    return data


def _horizons(rows: list[dict]) -> list[int]:
    found = sorted({int(r["horizon"]) for r in rows if "horizon" in r})
    return found or list(HORIZONS)


def _conds(rows: list[dict]) -> list[str]:
    order = ["C0", "C1", "C2", "C3", "C4", "C5", "C6"]
    have = {str(r.get("condition")) for r in rows}
    return [c for c in order if c in have] + sorted(have - set(order))


def _seeds(rows: list[dict]) -> list[int]:
    return sorted({int(r.get("seed", 0)) for r in rows})


def write_csv(rows: list[dict], path: Path) -> None:
    fields = [
        "seed",
        "horizon",
        "condition",
        "success",
        "peak_tokens",
        "total_tokens",
        "steps",
        "reason",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(
                {
                    "seed": int(r.get("seed", 0)),
                    "horizon": r.get("horizon"),
                    "condition": r.get("condition"),
                    "success": bool(r.get("success")),
                    "peak_tokens": r.get("peak_tokens"),
                    "total_tokens": r.get("total_tokens"),
                    "steps": r.get("steps"),
                    "reason": r.get("reason"),
                }
            )


def _lookup(rows: list[dict], n: int, cond: str, seed: int) -> dict | None:
    for r in rows:
        if r.get("horizon") == n and r.get("condition") == cond and int(r.get("seed", 0)) == seed:
            return r
    return None


def write_md(rows: list[dict], json_path: Path, path: Path) -> None:
    horizons = _horizons(rows)
    conds = _conds(rows)
    seeds = _seeds(rows)
    hz_t = tuple(horizons)
    lines = [
        "# Peak vs N (oracle packet-chain)",
        "",
        f"Source: `{json_path.as_posix()}`.",
        "Every cell is copied from that JSON. Oracle only.",
        "",
        "## N* (first N in the sweep where success is false)",
        "",
        "| seed | condition | N* | fail reason | last success |",
        "| --- | --- | --- | --- | --- |",
    ]
    for seed in seeds:
        for cond in conds:
            info = _nstar(rows, cond, seed, hz_t)
            nstar = info["nstar"] if info["nstar"] is not None else f"> {horizons[-1]}"
            reason = info["reason"] or "—"
            last = info["last_success"] if info["last_success"] is not None else "—"
            lines.append(f"| {seed} | {cond} | {nstar} | {reason} | {last} |")

    for seed in seeds:
        lines += [
            "",
            f"## Peak tokens vs N (seed {seed})",
            "",
            "| N | " + " | ".join(conds) + " |",
            "| --- | " + " | ".join("---" for _ in conds) + " |",
        ]
        for n in horizons:
            cells = [str(n)]
            for cond in conds:
                hit = _lookup(rows, n, cond, seed)
                cells.append("—" if hit is None else str(hit.get("peak_tokens")))
            lines.append("| " + " | ".join(cells) + " |")

        lines += [
            "",
            f"## Success vs N (seed {seed})",
            "",
            "| N | " + " | ".join(conds) + " |",
            "| --- | " + " | ".join("---" for _ in conds) + " |",
        ]
        for n in horizons:
            cells = [str(n)]
            for cond in conds:
                hit = _lookup(rows, n, cond, seed)
                if hit is None:
                    cells.append("—")
                elif hit.get("success"):
                    cells.append("pass")
                else:
                    cells.append(f"FAIL ({hit.get('reason')})")
            lines.append("| " + " | ".join(cells) + " |")

        lines += [
            "",
            f"## C4 vs C0 peak (seed {seed}, both must succeed)",
            "",
            "| N | C0 peak | C4 peak | save |",
            "| --- | --- | --- | --- |",
        ]
        for n in horizons:
            c0 = _lookup(rows, n, "C0", seed)
            c4 = _lookup(rows, n, "C4", seed)
            if not (c0 and c4 and c0.get("success") and c4.get("success") and c0.get("peak_tokens")):
                lines.append(f"| {n} | — | — | — |")
                continue
            save = 100.0 * (1 - c4["peak_tokens"] / c0["peak_tokens"])
            lines.append(
                f"| {n} | {c0['peak_tokens']} | {c4['peak_tokens']} | {save:.1f}% |"
            )

    lines += [
        "",
        "This is a constructed identifier chain, not AppWorld / official NQ.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_svg(rows: list[dict], path: Path, seed: int = 0) -> None:
    horizons = _horizons(rows)
    conds = _conds(rows)
    series: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for cond in conds:
        for n in horizons:
            hit = _lookup(rows, n, cond, seed)
            if hit and hit.get("peak_tokens") is not None:
                series[cond].append((n, int(hit["peak_tokens"])))
    xs = horizons
    ys = [p for pts in series.values() for _, p in pts]
    if not xs or not ys:
        path.write_text("<svg xmlns='http://www.w3.org/2000/svg'></svg>\n", encoding="utf-8")
        return
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = 0, max(ys)
    if xmax == xmin:
        xmax = xmin + 1
    if ymax == ymin:
        ymax = ymin + 1
    W, H, L, R, T, B = 820, 420, 70, 24, 28, 48
    pw, ph = W - L - R, H - T - B

    def sx(x: float) -> float:
        return L + (x - xmin) / (xmax - xmin) * pw

    def sy(y: float) -> float:
        return T + (1 - (y - ymin) / (ymax - ymin)) * ph

    palette = {
        "C0": "#444444",
        "C1": "#d97706",
        "C2": "#7c3aed",
        "C3": "#2563eb",
        "C4": "#15803d",
        "C5": "#dc2626",
        "C6": "#0891b2",
    }
    parts = [
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' "
        f"viewBox='0 0 {W} {H}' font-family='system-ui,sans-serif' font-size='12'>",
        "<rect width='100%' height='100%' fill='#fff'/>",
        f"<text x='{W/2}' y='18' text-anchor='middle' font-weight='600'>"
        f"oracle peak tokens vs N (seed {seed})</text>",
        f"<line x1='{L}' y1='{T}' x2='{L}' y2='{T+ph}' stroke='#333'/>",
        f"<line x1='{L}' y1='{T+ph}' x2='{L+pw}' y2='{T+ph}' stroke='#333'/>",
    ]
    for n in xs:
        parts.append(
            f"<text x='{sx(n):.1f}' y='{T+ph+16:.1f}' text-anchor='middle'>{n}</text>"
        )
    parts.append(
        f"<text x='{L+pw/2:.1f}' y='{H-8}' text-anchor='middle'>N (packet-chain length)</text>"
    )
    for frac, label in ((0, ymin), (0.5, (ymin + ymax) / 2), (1, ymax)):
        y = sy(ymin + frac * (ymax - ymin))
        parts.append(
            f"<line x1='{L}' y1='{y:.1f}' x2='{L+pw}' y2='{y:.1f}' "
            f"stroke='#eee'/><text x='{L-8}' y='{y+4:.1f}' text-anchor='end'>"
            f"{int(label)}</text>"
        )
    legend_x, legend_y = L + 12, T + 14
    for i, cond in enumerate(conds):
        pts = series.get(cond) or []
        if len(pts) < 1:
            continue
        color = palette.get(cond, "#111")
        d = " ".join(
            f"{'M' if j == 0 else 'L'}{sx(x):.1f},{sy(y):.1f}" for j, (x, y) in enumerate(pts)
        )
        parts.append(f"<path d='{d}' fill='none' stroke='{color}' stroke-width='2'/>")
        for x, y in pts:
            hit = _lookup(rows, x, cond, seed)
            fill = color if (hit and hit.get("success")) else "#fff"
            parts.append(
                f"<circle cx='{sx(x):.1f}' cy='{sy(y):.1f}' r='3.5' "
                f"fill='{fill}' stroke='{color}'/>"
            )
        ly = legend_y + i * 16
        parts.append(
            f"<rect x='{legend_x}' y='{ly-8}' width='10' height='10' fill='{color}'/>"
            f"<text x='{legend_x+16}' y='{ly}'>{cond}</text>"
        )
    parts.append("</svg>\n")
    path.write_text("".join(parts), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Plot oracle N* JSON")
    p.add_argument(
        "--json",
        default=str(ROOT / "analysis" / "horizon_oracle.json"),
        help="path to horizon_oracle.json",
    )
    args = p.parse_args(argv)
    json_path = Path(args.json)
    rows = load_rows(json_path)
    analysis = ROOT / "analysis"
    csv_path = analysis / "horizon_peak_vs_n.csv"
    md_path = analysis / "horizon_peak_vs_n.md"
    svg_path = analysis / "horizon_peak_vs_n.svg"
    write_csv(rows, csv_path)
    write_md(rows, json_path, md_path)
    seeds = _seeds(rows)
    write_svg(rows, svg_path, seed=seeds[0] if seeds else 0)
    print("wrote", csv_path)
    print("wrote", md_path)
    print("wrote", svg_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
