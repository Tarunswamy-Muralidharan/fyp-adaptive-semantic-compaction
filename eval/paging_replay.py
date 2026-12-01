"""Hindsight (offline) paging replay over recorded trajectories.

Framing (analysis/BREAKTHROUGH_PLAN.md): the raw window is a cache of k pages; every read_file
observation is a page; the agent's recorded reads are the request sequence. We replay each
trajectory's sequence against
  - LRU with cache k (pages counted by OBSERVATION),
  - Belady/OPT with cache k (evict the page whose next request is farthest; offline optimum
    for unit-cost misses),
  - the shipped C4 rule ("last k_raw STEPS of any kind are raw"), which is what actually ran,
and report misses, the working-set size k* (smallest k at which LRU has only compulsory
misses), and a token-weighted carried-context cost per k using page sizes re-derived from the
run's own workspace (chars/4, unit-free ratios).

Usage:  python -m eval.paging_replay            -> analysis/paging_replay_<ts>.json + PAGING_REPLAY.md
"""
from __future__ import annotations

import glob
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.tools import Toolbelt  # noqa: E402

OBS = {"read_file"}


def _arm_map() -> dict[str, dict]:
    """run_dir basename -> {arm, task, model, success, peak} from knob_sweep and matrix artifacts."""
    out: dict[str, dict] = {}
    for f in glob.glob(str(ROOT / "analysis" / "knob_sweep_*.json")):
        d = json.load(open(f, encoding="utf-8"))
        for r in (d if isinstance(d, list) else d.get("rows", d)):
            rd = r.get("run_dir")
            if rd:
                out[os.path.basename(str(rd))] = {"arm": r.get("arm"), "task": r.get("task"), "model": r.get("model"),
                                                  "success": r.get("success"), "peak": r.get("peak_tokens"), "src": os.path.basename(f)}
    for f in glob.glob(str(ROOT / "analysis" / "matrix_llm_*.json")):
        for r in json.load(open(f, encoding="utf-8")):
            rd = r.get("run_dir")
            if rd:
                out[os.path.basename(str(rd))] = {"arm": r.get("condition"), "task": r.get("task_id"), "model": r.get("model"),
                                                  "success": r.get("success"), "peak": r.get("peak_tokens"), "src": os.path.basename(f)}
    return out


def _requests(rows: list[dict]) -> list[tuple[int, tuple[str, int]]]:
    """(step_index, page) for every read_file with parsed args."""
    req = []
    for i, r in enumerate(rows):
        if r.get("tool") in OBS and isinstance(r.get("args"), dict) and r["args"].get("path"):
            req.append((i, (str(r["args"]["path"]).replace("\\", "/"), int(r["args"].get("offset") or 1))))
    return req


def _page_sizes(ws: Path, rows: list[dict], pages: set[tuple[str, int]]) -> dict[tuple[str, int], int]:
    tb = Toolbelt(ws)
    limit_of: dict[tuple[str, int], int] = {}
    for r in rows:
        if r.get("tool") in OBS and isinstance(r.get("args"), dict) and r["args"].get("path"):
            key = (str(r["args"]["path"]).replace("\\", "/"), int(r["args"].get("offset") or 1))
            limit_of.setdefault(key, int(r["args"].get("limit") or 200))
    sizes = {}
    for pg in pages:
        try:
            out = tb.read_file(pg[0], pg[1], limit_of.get(pg, 200))
            sizes[pg] = max(1, len(out) // 4)
        except Exception:  # noqa: BLE001 - file gone or unreadable: unknown size
            sizes[pg] = 0
    return sizes


def lru_misses(seq: list, k: int) -> tuple[int, list[set]]:
    cache: list = []
    misses = 0
    snaps = []
    for pg in seq:
        if pg in cache:
            cache.remove(pg)
            cache.append(pg)
        else:
            misses += 1
            cache.append(pg)
            if len(cache) > k:
                cache.pop(0)
        snaps.append(set(cache))
    return misses, snaps


def opt_misses(seq: list, k: int) -> tuple[int, list[set]]:
    """Belady: on a miss with a full cache evict the page whose next use is farthest (or never)."""
    cache: list = []
    misses = 0
    snaps = []
    n = len(seq)
    for t, pg in enumerate(seq):
        if pg not in cache:
            misses += 1
            if len(cache) >= k:
                def nxt(q):
                    for u in range(t + 1, n):
                        if seq[u] == q:
                            return u
                    return 10**9
                victim = max(cache, key=nxt)
                cache.remove(victim)
            cache.append(pg)
        snaps.append(set(cache))
    return misses, snaps


def c4_rule_misses(req: list[tuple[int, tuple[str, int]]], k_raw: int) -> int:
    """What actually ran: a page is raw iff its last read is among the last k_raw STEPS (any tool)."""
    last_step: dict[tuple[str, int], int] = {}
    misses = 0
    for step, pg in req:
        if pg in last_step:
            if step - last_step[pg] > k_raw:
                misses += 1
        else:
            misses += 1  # compulsory
        last_step[pg] = step
    return misses


def carried_cost(snaps: list[set], sizes: dict) -> int:
    return sum(sum(sizes.get(p, 0) for p in s) for s in snaps)


def replay_one(d: Path, meta: dict) -> dict | None:
    tr = d / "workspace" / ".trace.jsonl"
    if not tr.exists():
        return None
    rows = [json.loads(l) for l in open(tr, encoding="utf-8")]
    req = _requests(rows)
    if len(req) < 2:
        return None
    seq = [pg for _, pg in req]
    pages = set(seq)
    sizes = _page_sizes(d / "workspace", rows, pages)
    n_distinct = len(pages)
    ks = list(range(1, 9))
    lru = {}
    opt = {}
    cost_lru = {}
    cost_opt = {}
    for k in ks:
        m, snaps = lru_misses(seq, k)
        lru[k] = m
        cost_lru[k] = carried_cost(snaps, sizes)
        m2, snaps2 = opt_misses(seq, k)
        opt[k] = m2
        cost_opt[k] = carried_cost(snaps2, sizes)
    ws_k = next((k for k in ks if lru[k] == n_distinct), None)  # only compulsory misses
    try:
        res = json.load(open(d / "result.json", encoding="utf-8"))
    except Exception:  # noqa: BLE001
        res = {}
    ev = res.get("compact_events") or []
    live_misses = sum(1 for e in ev if e.get("reason") == "miss_widen") if any(e.get("reason") == "miss_widen" for e in ev) else None
    k_final = next((e.get("k_obs") for e in reversed(ev) if "k_obs" in e), None)
    return {
        "run_dir": d.name,
        "live_misses_c7": live_misses,
        "k_obs_final": k_final,
        "task": meta.get("task") or res.get("task_id"),
        "arm": meta.get("arm") or res.get("condition"),
        "model": (meta.get("model") or res.get("model") or ""),
        "success": meta.get("success", res.get("success")),
        "peak_tokens": meta.get("peak") or res.get("peak_tokens"),
        "steps": len(rows),
        "n_reads": len(seq),
        "n_distinct_pages": n_distinct,
        "n_rereads": len(seq) - n_distinct,
        "working_set_k": ws_k,
        "lru_misses": lru,
        "opt_misses": opt,
        "c4_rule_misses_k2": c4_rule_misses(req, 2),
        "c4_rule_misses_k4": c4_rule_misses(req, 4),
        "carried_cost_lru": cost_lru,
        "carried_cost_opt": cost_opt,
        "page_size_median": statistics.median(sizes.values()) if sizes else 0,
        # non-compulsory misses only, both sides (compulsory = one per distinct page)
        "ratio_c7_over_opt_kfinal": (round(live_misses / max(1, opt[min(8, max(1, k_final))] - n_distinct), 2) if (live_misses is not None and k_final) else None),
        "ratio_c7_over_lru_kfinal": (round(live_misses / max(1, lru[min(8, max(1, k_final))] - n_distinct), 2) if (live_misses is not None and k_final) else None),
    }


def main() -> int:
    meta = _arm_map()
    rows = []
    for d in sorted(glob.glob(str(ROOT / "trajectories" / "*"))):
        d = Path(d)
        r = replay_one(d, meta.get(d.name, {}))
        if r:
            rows.append(r)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outp = ROOT / "analysis" / f"paging_replay_{stamp}.json"
    outp.write_text(json.dumps(rows, indent=1), encoding="utf-8")

    # aggregate per (task, arm, model-family)
    def fam(m: str) -> str:
        m = (m or "").lower()
        return "codestral" if "codestral" in m else ("qwen" if "qwen" in m else ("deepseek" if "deepseek" in m else (m[:12] or "?")))

    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r["task"], r["arm"], fam(r["model"])), []).append(r)
    lines = [f"# Hindsight paging replay — {stamp}", "",
             f"{len(rows)} trajectories with parsed read logs. Pages = read_file observations (path, offset); sizes from the run's own workspace (chars/4).",
             "k* = smallest LRU cache (counted by observation) with only compulsory misses = the working set of the recorded sequence.",
             "C4 rule = what actually ran: raw iff read within the last k_raw STEPS of any kind (write acks included).",
             "", "| task | arm | model | n | pass | reads (med) | distinct | re-reads (med) | k* (med) | LRU(2) miss | OPT(2) miss | C4-rule(2) miss | LRU(4) | OPT(4) | C4-rule(4) |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    med = lambda xs: statistics.median(xs) if xs else 0  # noqa: E731
    for key in sorted(groups, key=lambda t: (str(t[0]), str(t[2]), str(t[1]))):
        g = groups[key]
        ok = sum(1 for r in g if r["success"])
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            key[0], key[1], key[2], len(g), ok, med([r["n_reads"] for r in g]), med([r["n_distinct_pages"] for r in g]),
            med([r["n_rereads"] for r in g]), med([r["working_set_k"] or 9 for r in g]),
            med([r["lru_misses"][2] for r in g]), med([r["opt_misses"][2] for r in g]), med([r["c4_rule_misses_k2"] for r in g]),
            med([r["lru_misses"][4] for r in g]), med([r["opt_misses"][4] for r in g]), med([r["c4_rule_misses_k4"] for r in g])))
    (ROOT / "analysis" / "PAGING_REPLAY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {outp.name} and PAGING_REPLAY.md ({len(rows)} trajectories, {len(groups)} groups)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
