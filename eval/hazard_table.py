"""Hazard table for Track C' (PREREG_C section 6), from JSON only.

Reads one or more eval.hazard_probe summary JSONs (analysis/hazard_probe_<stamp>.json,
or the .jsonl row files) and writes analysis/HAZARD_TABLE_<stamp>.md and .json with:
  - per (state, k): h = REREAD-OUT-OF-WINDOW rate with a Wilson 95% interval;
  - pooled h(k) over states (Wilson);
  - monotonicity: number of states whose h is non-increasing in k, and the K2 count
    (states with a strict increase whose Wilson intervals do not overlap);
  - one-sided Fisher exact test between adjacent k pooled over states,
    H1: h(k) > h(k_next) (scipy.stats.fisher_exact, alternative="greater");
  - Cochran-Armitage trend per state over the k ranks (normal approximation).

Also classify5(): maps the OLD divergence_probe rows (fields variant, sample, action,
path) to the 5-way label using the source run's read order, and check_old() which
reproduces the Gate W2 numbers (act 17/20, reread 3/20 on the two recorded variants of
analysis/divergence_probe_20260915T064822Z.json and ...065814Z.json).

Usage:
  python -m eval.hazard_table analysis/hazard_probe_<stamp>.json [...] [--out-dir analysis]
  python -m eval.hazard_table --check-old analysis/divergence_probe_20260915T064822Z.json analysis/divergence_probe_20260915T065814Z.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.hazard_probe import LABELS, LOOP_LABEL, label5, norm_path  # noqa: E402

_HDR = re.compile(r"^(\S+) lines (\d+)-(\d+) of (\d+)")
Z95 = 1.959963984540054


# ----------------------------------------------------------------------------- statistics


def wilson(x: int, n: int, z: float = Z95) -> dict[str, float | None]:
    """Wilson score interval for x successes in n trials."""
    if n <= 0:
        return {"p": None, "lo": None, "hi": None}
    p = x / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return {"p": p, "lo": max(0.0, centre - half), "hi": min(1.0, centre + half)}


def k_key(k: str) -> tuple[int, int]:
    return (1, 10**9) if str(k) == "all" else (0, int(k))


def fisher_one_sided(a: int, n1: int, b: int, n2: int) -> float | None:
    """P(h1 > h2) one-sided Fisher exact on [[a, n1-a], [b, n2-b]]."""
    if n1 <= 0 or n2 <= 0:
        return None
    from scipy.stats import fisher_exact

    _, p = fisher_exact([[a, n1 - a], [b, n2 - b]], alternative="greater")
    return float(p)


def cochran_armitage(counts: list[int], ns: list[int], scores: list[float] | None = None) -> dict[str, float | None]:
    """Cochran-Armitage trend test across ordered groups (normal approximation).

    z < 0 means the success rate falls with the score (h decreasing in k when scores
    are the k ranks). p_decreasing is the one-sided p for that direction.
    """
    if scores is None:
        scores = [float(i) for i in range(len(counts))]
    N = sum(ns)
    X = sum(counts)
    if N <= 0 or X <= 0 or X >= N or len(counts) < 2:
        return {"z": None, "p_two_sided": None, "p_decreasing": None}
    pbar = X / N
    T = sum(t * (x - n * pbar) for t, x, n in zip(scores, counts, ns))
    var = pbar * (1 - pbar) * (sum(n * t * t for t, n in zip(scores, ns)) - (sum(n * t for t, n in zip(scores, ns)) ** 2) / N)
    if var <= 0:
        return {"z": None, "p_two_sided": None, "p_decreasing": None}
    from scipy.stats import norm

    z = T / math.sqrt(var)
    return {"z": float(z), "p_two_sided": float(2 * norm.sf(abs(z))), "p_decreasing": float(norm.cdf(z))}


# ----------------------------------------------------------------------------- loading


def _cells_from_rows(rows: list[dict]) -> list[dict]:
    agg: dict[tuple[str, int, str], dict[str, Any]] = {}
    for r in rows:
        if "label" not in r:
            continue
        key = (str(r.get("mode", "recency")), int(r["state"]), str(r["k"]))
        c = agg.setdefault(key, {"state": key[1], "k": key[2], "mode": key[0], "n": 0, "counts": {lab: 0 for lab in LABELS}, "prompt_tokens_sum": 0})
        c["n"] += 1
        c["counts"][r["label"]] = c["counts"].get(r["label"], 0) + 1
        c["prompt_tokens_sum"] += int(r.get("prompt_tokens") or 0)
    return list(agg.values())


def load_probe(path: Path) -> dict[str, Any]:
    """One probe file -> {'meta': ..., 'cells': [...]}; accepts the summary .json or the .jsonl rows."""
    path = Path(path)
    if path.suffix == ".jsonl":
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        return {"meta": {"file": path.name, "source": "jsonl"}, "cells": _cells_from_rows(rows)}
    d = json.loads(path.read_text(encoding="utf-8"))
    meta = {k: v for k, v in d.items() if k not in {"cells", "state_tags", "dry_run_cells", "transport_rows"}}
    meta["file"] = path.name
    meta["transport_rows"] = len(d.get("transport_rows") or [])
    cells = [c for c in (d.get("cells") or []) if int(c.get("n") or 0) > 0]
    return {"meta": meta, "cells": cells}


def aggregate(probes: list[dict]) -> dict[tuple[str, int, str], dict[str, Any]]:
    """Merge cells across files by (mode, state, k), summing counts."""
    agg: dict[tuple[str, int, str], dict[str, Any]] = {}
    for pr in probes:
        for c in pr["cells"]:
            key = (str(c.get("mode", "recency")), int(c["state"]), str(c["k"]))
            a = agg.setdefault(key, {"mode": key[0], "state": key[1], "k": key[2], "n": 0, "counts": {lab: 0 for lab in LABELS}, "files": [], "k_effective": c.get("k_effective")})
            a["n"] += int(c.get("n") or 0)
            for lab, v in (c.get("counts") or {}).items():
                a["counts"][lab] = a["counts"].get(lab, 0) + int(v)
            a["files"].append(pr["meta"].get("file"))
    return agg


# ----------------------------------------------------------------------------- report


def build_report(probes: list[dict]) -> dict[str, Any]:
    agg = aggregate(probes)
    modes = sorted({k[0] for k in agg})
    report: dict[str, Any] = {"inputs": [p["meta"] for p in probes], "modes": {}, "loop_label": LOOP_LABEL}
    for mode in modes:
        cells = {k: v for k, v in agg.items() if k[0] == mode}
        states = sorted({k[1] for k in cells})
        ks = sorted({k[2] for k in cells}, key=k_key)
        per_state: dict[str, dict[str, Any]] = {}
        for j in states:
            row: dict[str, Any] = {}
            for k in ks:
                c = cells.get((mode, j, k))
                if c is None:
                    continue
                loop = int(c["counts"].get(LOOP_LABEL, 0))
                w = wilson(loop, c["n"])
                row[k] = {"loop": loop, "n": c["n"], "h": w["p"], "lo": w["lo"], "hi": w["hi"], "counts": c["counts"], "k_effective": c.get("k_effective")}
            per_state[str(j)] = row
        pooled: dict[str, Any] = {}
        for k in ks:
            loop = sum(int(cells[(mode, j, k)]["counts"].get(LOOP_LABEL, 0)) for j in states if (mode, j, k) in cells)
            n = sum(int(cells[(mode, j, k)]["n"]) for j in states if (mode, j, k) in cells)
            w = wilson(loop, n)
            pooled[k] = {"loop": loop, "n": n, "h": w["p"], "lo": w["lo"], "hi": w["hi"]}
        # monotonicity per state
        mono: dict[str, Any] = {}
        n_nonincreasing = 0
        n_k2 = 0
        for j in states:
            row = per_state[str(j)]
            present = [k for k in ks if k in row]
            hs = [row[k]["h"] for k in present]
            nonincr = all(hs[i + 1] <= hs[i] for i in range(len(hs) - 1)) if len(hs) >= 2 else True
            strict_up_nonoverlap = any(row[present[i + 1]]["lo"] > row[present[i]]["hi"] for i in range(len(present) - 1)) if len(present) >= 2 else False
            ca = cochran_armitage([row[k]["loop"] for k in present], [row[k]["n"] for k in present])
            mono[str(j)] = {"ks": present, "h": hs, "nonincreasing": nonincr, "strict_increase_nonoverlapping_ci": strict_up_nonoverlap, "cochran_armitage": ca}
            n_nonincreasing += int(nonincr)
            n_k2 += int(strict_up_nonoverlap)
        fisher = []
        for i in range(len(ks) - 1):
            a, b = pooled[ks[i]], pooled[ks[i + 1]]
            fisher.append({"k": ks[i], "k_next": ks[i + 1], "table": [[a["loop"], a["n"] - a["loop"]], [b["loop"], b["n"] - b["loop"]]], "p_one_sided": fisher_one_sided(a["loop"], a["n"], b["loop"], b["n"])})
        pooled_ca = cochran_armitage([pooled[k]["loop"] for k in ks], [pooled[k]["n"] for k in ks])
        report["modes"][mode] = {
            "states": states,
            "ks": ks,
            "per_state": per_state,
            "pooled": pooled,
            "monotonicity": {"n_states": len(states), "n_nonincreasing": n_nonincreasing, "n_strict_increase_nonoverlapping_ci": n_k2, "per_state": mono},
            "fisher_adjacent": fisher,
            "pooled_cochran_armitage": pooled_ca,
        }
    return report


def _fmt(w: dict[str, Any]) -> str:
    if w.get("h") is None:
        return "-"
    return f"{w['loop']}/{w['n']} = {w['h']:.3f} [{w['lo']:.3f}, {w['hi']:.3f}]"


def render_md(report: dict[str, Any], stamp: str) -> str:
    out = [f"# HAZARD TABLE {stamp}", "", f"Loop-entry label: {report['loop_label']}. Wilson 95% intervals. From JSON only.", ""]
    out.append("## Inputs")
    for m in report["inputs"]:
        out.append(f"- `{m.get('file')}`: run {m.get('run_dir', '?')}, model {m.get('model', '?')}, T={m.get('temperature', '?')}, mode {m.get('mode', '?')}, n={m.get('n', '?')}, keep_actions={m.get('keep_actions', '?')}, stopped={json.dumps(m.get('stopped')) if m.get('stopped') else '?'}, ledger={json.dumps(m.get('ledger')) if m.get('ledger') else '?'}, transport rows {m.get('transport_rows', 0)}")
    out.append("")
    for mode, R in report["modes"].items():
        ks = R["ks"]
        out.append(f"## mode = {mode}")
        out.append("")
        out.append("| state | " + " | ".join(f"k={k}" for k in ks) + " | non-increasing | CA z (p decreasing) |")
        out.append("|---|" + "---|" * len(ks) + "---|---|")
        for j in R["states"]:
            row = R["per_state"][str(j)]
            mono = R["monotonicity"]["per_state"][str(j)]
            ca = mono["cochran_armitage"]
            ca_s = "-" if ca["z"] is None else f"{ca['z']:.2f} ({ca['p_decreasing']:.3f})"
            out.append(f"| {j} | " + " | ".join(_fmt(row[k]) if k in row else "-" for k in ks) + f" | {'yes' if mono['nonincreasing'] else 'no'} | {ca_s} |")
        pca = R["pooled_cochran_armitage"]
        pca_s = "-" if pca["z"] is None else f"{pca['z']:.2f} ({pca['p_decreasing']:.3f})"
        out.append("| pooled | " + " | ".join(_fmt(R["pooled"][k]) for k in ks) + f" | {R['monotonicity']['n_nonincreasing']}/{R['monotonicity']['n_states']} | {pca_s} |")
        out.append("")
        out.append(f"Monotonicity: h non-increasing in k at {R['monotonicity']['n_nonincreasing']}/{R['monotonicity']['n_states']} states; strict increase with non-overlapping CIs (K2 count) at {R['monotonicity']['n_strict_increase_nonoverlapping_ci']}/{R['monotonicity']['n_states']}.")
        out.append("")
        out.append("One-sided Fisher exact, pooled over states, H1: h(k) > h(k_next):")
        out.append("")
        out.append("| k | k_next | table [[loop, no], [loop, no]] | p |")
        out.append("|---|---|---|---|")
        for f in R["fisher_adjacent"]:
            p = "-" if f["p_one_sided"] is None else f"{f['p_one_sided']:.4f}"
            out.append(f"| {f['k']} | {f['k_next']} | {f['table']} | {p} |")
        out.append("")
        out.append("Per-cell 5-way counts:")
        out.append("")
        out.append("| state | k | n | " + " | ".join(LABELS) + " |")
        out.append("|---|---|---|" + "---|" * len(LABELS))
        for j in R["states"]:
            for k in ks:
                c = R["per_state"][str(j)].get(k)
                if c:
                    out.append(f"| {j} | {k} | {c['n']} | " + " | ".join(str(c["counts"].get(lab, 0)) for lab in LABELS) + " |")
        out.append("")
    return "\n".join(out) + "\n"


def write_tables(report: dict[str, Any], out_dir: Path, stamp: str | None = None) -> tuple[Path, Path]:
    stamp = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / f"HAZARD_TABLE_{stamp}.md"
    js = out_dir / f"HAZARD_TABLE_{stamp}.json"
    md.write_text(render_md(report, stamp), encoding="utf-8")
    js.write_text(json.dumps({"stamp": stamp, **report}, indent=1), encoding="utf-8")
    return md, js


# ----------------------------------------------------------------------------- old probe rows (Gate W2)


def old_read_order(run_dir: Path) -> list[str]:
    """Read order of the old probe's source run up to and including the evidence/e08.md read,
    exactly as eval.divergence_probe.read_order walks it (paths only)."""
    tr = [json.loads(l) for l in (run_dir / "workspace" / ".trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    seq: list[str] = []
    for r in tr:
        if r.get("tool") == "read_file" and isinstance(r.get("args"), dict):
            seq.append(norm_path(r["args"].get("path")))
        if str((r.get("args") or {}).get("path", "")).endswith("e08.md"):
            break
    return seq


def old_recorded_raw(run_dir: Path) -> list[str] | None:
    """Pages raw in the recorded decision prompt (the prompt after the evidence/e08.md read)."""
    pf = run_dir / "workspace" / ".prompts.jsonl"
    if not pf.exists():
        return None
    hit = None
    for line in pf.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        p = json.loads(line)
        tools = [m for m in p.get("messages", []) if m.get("role") == "tool"]
        if tools and str(tools[-1].get("content", "")).startswith("evidence/e08.md lines"):
            hit = p
    if hit is None:
        return None
    return [norm_path(_HDR.match(str(m["content"])).group(1)) for m in hit["messages"] if m.get("role") == "tool" and _HDR.match(str(m.get("content", "")))]


def variant_raw(variant: str, seq: list[str], recorded_raw: list[str] | None, k_recorded: int) -> set[str]:
    if variant == "recorded":
        return set(recorded_raw) if recorded_raw is not None else set(seq[-k_recorded:] if k_recorded else [])
    m = re.match(r"^k=(\d+)$", variant)
    if not m:
        raise ValueError(f"unknown variant {variant!r}")
    k = int(m.group(1))
    return set(seq[-k:]) if k else set()


def classify5(row: dict[str, Any], read_before: set[str], raw: set[str]) -> str:
    """Map an OLD divergence_probe row {variant, sample, action, path} to the 5-way label.

    The old classify() folded read_file/grep/list_dir into 'reread'; a 'reread' with a
    file-like path is treated as read_file (the only tool the recorded rows used), a
    'reread' of '' or '.' (list_dir / grep root) as OTHER.
    """
    action = str(row.get("action") or "")
    path = norm_path(row.get("path"))
    if action == "act":
        return "ACT"
    if action == "text":
        return "TEXT"
    if action == "reread":
        if path in ("", "."):
            return "OTHER"
        return label5("read_file", path, read_before, raw)
    return "OTHER"


def old_rows_5way(json_path: Path, trajectories: Path | None = None) -> dict[str, Any]:
    d = json.loads(Path(json_path).read_text(encoding="utf-8"))
    run_dir = (trajectories or ROOT / "trajectories") / d["run_dir"]
    seq = old_read_order(run_dir)
    read_before = set(seq)
    rec_raw = old_recorded_raw(run_dir)
    k_rec = int(d.get("k_recorded") or 0)
    rows = []
    per_variant: dict[str, dict[str, int]] = {}
    for r in d["results"]:
        raw = variant_raw(str(r["variant"]), seq, rec_raw, k_rec)
        lab = classify5(r, read_before, raw)
        rows.append({**r, "label5": lab, "raw": sorted(raw)})
        pv = per_variant.setdefault(str(r["variant"]), {lab: 0 for lab in LABELS})
        pv[lab] = pv.get(lab, 0) + 1
    return {"file": Path(json_path).name, "run_dir": d["run_dir"], "decision_step": d.get("decision_step"), "read_order": seq, "recorded_raw": rec_raw, "k_recorded": k_rec, "per_variant": per_variant, "rows": rows}


def check_old(paths: list[Path], trajectories: Path | None = None) -> dict[str, Any]:
    """Gate W2: over the 'recorded' variants of the given files, ACT == 17/20 and
    REREAD (in + out of window) == 3/20."""
    per_file = [old_rows_5way(p, trajectories) for p in paths]
    rec = {lab: 0 for lab in LABELS}
    n = 0
    for pf in per_file:
        for r in pf["rows"]:
            if r["variant"] == "recorded":
                rec[r["label5"]] += 1
                n += 1
    reread = rec["REREAD-IN-WINDOW"] + rec["REREAD-OUT-OF-WINDOW"]
    return {
        "per_file": [{k: v for k, v in pf.items() if k != "rows"} for pf in per_file],
        "recorded_pooled": {**rec, "REREAD": reread, "n": n},
        "gate_w2": {"expected": {"ACT": 17, "REREAD": 3, "n": 20}, "got": {"ACT": rec["ACT"], "REREAD": reread, "n": n}, "pass": rec["ACT"] == 17 and reread == 3 and n == 20},
    }


# ----------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="hazard_probe summary .json (or .jsonl) files")
    ap.add_argument("--out-dir", default=str(ROOT / "analysis"))
    ap.add_argument("--check-old", nargs="+", default=None, help="old divergence_probe JSONs to re-label 5-way (Gate W2)")
    args = ap.parse_args(argv)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if args.check_old:
        res = check_old([Path(p) for p in args.check_old])
        for pf in res["per_file"]:
            print(f"{pf['file']}: run {pf['run_dir']} step {pf['decision_step']} | read order ({len(pf['read_order'])}): {','.join(pf['read_order'])} | recorded raw: {pf['recorded_raw']}")
            for v, counts in pf["per_variant"].items():
                print(f"  {v:9s} " + " ".join(f"{lab}={counts.get(lab, 0)}" for lab in LABELS))
        g = res["gate_w2"]
        print(f"recorded pooled: {json.dumps(res['recorded_pooled'])}")
        print(f"Gate W2 expected {g['expected']} got {g['got']} -> {'PASS' if g['pass'] else 'FAIL'}")
        out = Path(args.out_dir) / f"hazard_classify5_check_{stamp}.json"
        out.write_text(json.dumps(res, indent=1), encoding="utf-8")
        print("wrote", out)
        return 0 if g["pass"] else 1
    if not args.files:
        ap.error("give hazard_probe summary files or --check-old")
    probes = [load_probe(Path(f)) for f in args.files]
    report = build_report(probes)
    md, js = write_tables(report, Path(args.out_dir), stamp)
    for mode, R in report["modes"].items():
        print(f"mode {mode}: states {R['states']} ks {R['ks']}")
        for k in R["ks"]:
            print(f"  pooled h({k}) = {_fmt(R['pooled'][k])}")
        print(f"  non-increasing at {R['monotonicity']['n_nonincreasing']}/{R['monotonicity']['n_states']} states; K2 count {R['monotonicity']['n_strict_increase_nonoverlapping_ci']}")
        for f in R["fisher_adjacent"]:
            print(f"  Fisher h({f['k']}) > h({f['k_next']}): p = {f['p_one_sided']}")
    print("wrote", md)
    print("wrote", js)
    return 0


if __name__ == "__main__":
    sys.exit(main())
