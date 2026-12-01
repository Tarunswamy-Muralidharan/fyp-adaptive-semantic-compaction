"""Named-arm knob sweep for C4. Oracle only, ZERO model calls.

Does NOT edit configs/default.yaml. Each arm is a named override recorded in the
output artifact, per the freeze rule ("add a NEW named config, record it as a new arm").

Question: C4's T20 peak is 13668. What is actually paying for that -- the raw tail
(k_raw), or the per-dump extractive keep budget (ingest_chars)? And can we shred
harder without losing success?
"""
import copy
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.env import load_config, load_dotenv  # noqa: E402
from eval.matrix import run_one  # noqa: E402

ARMS = {
    "A0_baseline":        {"k_raw": 2, "ingest_chars": 1600},
    "C1_code_harvest":    {"k_raw": 2, "ingest_chars": 1600, "code_harvest": True},
    "C2_consts_only":     {"k_raw": 2, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False},
    "C3_consts_fullread": {"k_raw": 2, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False, "code_harvest_full_read": True},
    "C4_consts_visited":  {"k_raw": 2, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False, "visited_set": True},
    "V1_shipped_visited": {"k_raw": 2, "ingest_chars": 1600, "visited_set": True},
    "K4_shipped_kraw4":   {"k_raw": 4, "ingest_chars": 1600},
    "C7_off":             {"policy": "C7", "k_raw": 2, "ingest_chars": 1600},
    "C7_undo_only":       {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_undo": True, "raw_tail_obs_only": True},
    "C7_undo_kmax8":      {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_undo": True, "raw_tail_obs_only": True, "c7_k_max": 8},
    "C7_safe_narrow":     {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_undo": True, "raw_tail_obs_only": True, "c7_k_start": 4},
    "C7_router_only":     {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_router": True},
    "C7_loopbreak":       {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_undo": True, "raw_tail_obs_only": True, "c7_k_start": 4, "c7_loop_notice": True},
    "C7_full":            {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_router": True, "c7_undo": True, "raw_tail_obs_only": True, "c7_k_start": 4},
    "V2_shipped_hint":    {"k_raw": 2, "ingest_chars": 1600, "pointer_hint": True},
    "V4_shipped_noconcat": {"k_raw": 2, "ingest_chars": 1600, "concat_render": False},
    "V6_shipped_obsraw":  {"k_raw": 2, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "V7_obsraw_noconcat": {"k_raw": 2, "ingest_chars": 1600, "raw_tail_obs_only": True, "concat_render": False},
    "V5_hint_noconcat":   {"k_raw": 2, "ingest_chars": 1600, "pointer_hint": True, "concat_render": False},
    "V3_shipped_hint_vis": {"k_raw": 2, "ingest_chars": 1600, "pointer_hint": True, "visited_set": True},
    "C5_consts_vis_kraw4": {"k_raw": 4, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False, "visited_set": True},
    "C6_consts_vis_kraw8": {"k_raw": 8, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False, "visited_set": True},
    "K4_window4":         {"k_raw": 2, "win_k": 4},
    "K2_window2":         {"k_raw": 2, "win_k": 2},
    "K1_window1":         {"k_raw": 2, "win_k": 1},
    "K32_shipped":        {"k_raw": 2, "win_k": 32},
    "K32_consts":         {"k_raw": 2, "win_k": 32, "code_harvest": True, "code_harvest_defs": False},
    "A1_kraw1":           {"k_raw": 1, "ingest_chars": 1600},
    "A2_kraw0":           {"k_raw": 0, "ingest_chars": 1600},
    "A3_ingest800":       {"k_raw": 2, "ingest_chars": 800},
    "A4_ingest400":       {"k_raw": 2, "ingest_chars": 400},
    "A5_ingest200":       {"k_raw": 2, "ingest_chars": 200},
    "A6_kraw0_ingest400": {"k_raw": 0, "ingest_chars": 400},
    "A7_kraw0_ingest200": {"k_raw": 0, "ingest_chars": 200},
    "A8_kraw0_visited":   {"k_raw": 0, "ingest_chars": 1600, "visited_set": True},
    "A9_visited_extract": {"k_raw": 0, "ingest_chars": 1600, "visited_set": True, "last_extract_chars": 400},
    "B1_graded_2k":       {"k_raw": 0, "visited_set": True, "recency_extract": [2000, 800, 300]},
    "B2_graded_1k":       {"k_raw": 0, "visited_set": True, "recency_extract": [1000, 400]},
    "B4_graded_plain":    {"k_raw": 0, "visited_set": True, "recency_extract": [1000, 400], "plain_extract": True},
    "B3_graded_4k":       {"k_raw": 0, "visited_set": True, "recency_extract": [4000, 1500, 600]},
    "A10_hint":           {"k_raw": 0, "ingest_chars": 1600, "visited_set": True, "last_extract_chars": 400, "pointer_hint": True},
    # 2026-09-19 pre-registered arms (PREREG_C: obs-only fixed windows so live k = pages; PREREG_A/D: C1_k8_obs)
    "K1_obs":             {"k_raw": 1, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "K2_obs":             {"k_raw": 2, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "K3_obs":             {"k_raw": 3, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "K4_obs":             {"k_raw": 4, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "K5_obs":             {"k_raw": 5, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "K6_obs":             {"k_raw": 6, "ingest_chars": 1600, "raw_tail_obs_only": True},
    "C7_undo_kmax12":     {"policy": "C7", "k_raw": 2, "ingest_chars": 1600, "c7_undo": True, "raw_tail_obs_only": True, "c7_k_max": 12},
    "C1_k8_obs":          {"policy": "C1", "win_k": 8, "raw_tail_obs_only": True},
    # 2026-09-20: the zero-compressor last-k-observation baseline swept in k, so the point where
    # verbatim eviction stops carrying a chain can be located instead of asserted (oracle, $0).
    "C1_k4_obs":          {"policy": "C1", "win_k": 4, "raw_tail_obs_only": True},
    "C1_k6_obs":          {"policy": "C1", "win_k": 6, "raw_tail_obs_only": True},
    "C1_k10_obs":         {"policy": "C1", "win_k": 10, "raw_tail_obs_only": True},
    "C1_k12_obs":         {"policy": "C1", "win_k": 12, "raw_tail_obs_only": True},
    "C1_k16_obs":         {"policy": "C1", "win_k": 16, "raw_tail_obs_only": True},
    "C1_k24_obs":         {"policy": "C1", "win_k": 24, "raw_tail_obs_only": True},
    "C1_k32_obs":         {"policy": "C1", "win_k": 32, "raw_tail_obs_only": True},
    # 2026-10-21: the corrected certificate (certify_notes_only, compactor/policies.py), each paired
    # with the arm the recorded results used (analysis/PREREG_FREECHECKS_20261021.md).
    "N1_notes_check":     {"k_raw": 2, "ingest_chars": 1600, "certify_notes_only": True},
    "N2_consts_vis_notes": {"k_raw": 2, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False,
                            "visited_set": True, "certify_notes_only": True},
}


def main():
    load_dotenv()
    tasks = (sys.argv[1] if len(sys.argv) > 1 else "T20").split(",")
    backend = sys.argv[2] if len(sys.argv) > 2 else "oracle"
    only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
    base = load_config()
    rows = []
    for task in tasks:
        for arm, over in ARMS.items():
            if only and arm not in only:
                continue
            cfg = copy.deepcopy(base)
            win = {k[4:]: v for k, v in over.items() if k.startswith("win_")}
            policy_name = over.get("policy", "C4")
            cfg.setdefault("adaptive", {}).update(
                {k: v for k, v in over.items() if not k.startswith("win_") and k != "policy"}
            )
            if win:
                cfg.setdefault("window", {}).update(win)
            try:
                r = run_one(task, policy_name, 0, backend, cfg)
            except Exception as e:
                print(f"{task} {arm} ERROR {type(e).__name__}: {e}")
                continue
            rows.append({
                "task": task, "arm": arm, "backend": backend,
                "model": r.get("model"), "overrides": over,
                "success": r["success"], "peak_tokens": r["peak_tokens"],
                "total_tokens": r["total_tokens"], "steps": r["steps"],
                "reason": r["reason"], "run_dir": r["run_dir"],
            })
            print(f"  -> {task} {arm:22} ok={str(r['success']):5} peak={r['peak_tokens']:<7} "
                  f"total={r['total_tokens']:<8} {r['reason']}")

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = ROOT / "analysis" / f"knob_sweep_{stamp}.json"
    out.write_text(json.dumps({"arms": ARMS, "rows": rows}, indent=2), encoding="utf-8")

    print(f"\n{'task':6}{'arm':22}{'ok':7}{'peak':9}{'total':10}vs A0 peak")
    for task in tasks:
        a0 = next((r for r in rows if r["task"] == task and r["arm"] == "A0_baseline"), None)
        for r in [x for x in rows if x["task"] == task]:
            d = f"{(r['peak_tokens']-a0['peak_tokens'])/a0['peak_tokens']*100:+.1f}%" if a0 and a0["peak_tokens"] else "-"
            print(f"{r['task']:6}{r['arm']:22}{str(r['success']):7}{r['peak_tokens']:<9}{r['total_tokens']:<10}{d}")
    print(f"\nwrote {out.name}")


if __name__ == "__main__":
    main()
