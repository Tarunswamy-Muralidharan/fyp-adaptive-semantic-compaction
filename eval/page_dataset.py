"""Offline page-hazard dataset (Track A' D1, Stage A prior; $0, no model call).

Replays every Codestral prompt-v2 episode on disk into ONE ROW PER OBSERVATION PAGE and
labels each page with whether it is re-read later in the episode AFTER it left the raw
window (a non-compulsory miss, in the paging sense of analysis/PAGING_THEORY.md).

Inputs (read-only): trajectories/<run>/result.json (model contains "codestral") plus that
run's workspace/.trace.jsonl. Tool output is NOT recorded in the trace, so every read is
RE-EXECUTED against the run's preserved workspace with the recorded offset/limit, exactly
as bench/metrics/hop_coverage.py and eval/paging_replay.py do.

Prompt-v2 boundary
------------------
Prompt v2 (harness/agent.py SYSTEM_PROMPT_V2, ASCC_PROMPT=v2) was introduced 2026-09-15
(analysis/SESSION_LOG.md ~L1241-1330). The mechanical rule used here is a STAMP THRESHOLD on
the run directory's trailing UTC stamp:

    prompt_v2 := run stamp >= PROMPT_V2_MIN_STAMP  (default 20260915T044158Z)

20260915T044158Z is the first episode of the first v2 core table (SESSION_LOG: "LAUNCH core
table on Codestral ... ASCC_PROMPT=v2", artifact matrix_llm_20260915T045251Z.json, whose six
episodes start at 044158Z). Everything earlier that day is the default-prompt / v2a mixture
described in the same log block and is EXCLUDED.

The rule is compared against the runs that carry workspace/.prompts.jsonl: the dumped system
message counts as v2 when it contains none of the old prompt's other-task literals
("ticket.json", "PROGRESS: found-request-id", "for example report.json") AND contains the
v2-only rule ("Every reply must be a tool call"). Both halves are required, so a third,
unseen prompt version that merely dropped the old literals does not pass.

WHAT THIS COMPARISON IS AND IS NOT. It is NOT a test the stamp rule could fail as long as no
EXCLUDED run carries a dump: with an empty negative class, agreement is arithmetically forced
and a rule that selected EVERY codestral run would score exactly the same. The artifact
therefore reports the two class sizes (`dumps_selected_side`, `dumps_excluded_side`), the
boolean `discriminative`, a `status` string, and the counterfactual scores of the two trivial
rules (`trivial_select_all_agree`, `trivial_select_none_agree`) next to `dumps_agree`, so the
agreement count can never be read as evidence on its own. On the corpus as of 2026-09-20 all
42 dumps sit ABOVE the boundary (earliest dump stamp 20260915T050454Z), so
`dumps_excluded_side` is 0 and `status` reads "confirmatory only".

Because the boundary is only confirmed on the dumped subset, anything fitted on this dataset
must report the dump-verified-only number beside the headline: `reporting_requirement` in the
artifact carries that instruction, and the pre-loop LOTO AUROC of
analysis/hazard_20260920T040112Z.json falls from 0.6504 (all 122 episodes) to 0.5759 (the 42
dump-verified episodes), which is the size of the exposure.

Runs without dumps cannot be compared at all; the artifact records how many those are
(`selected_without_dump`, 80 of the 122 selected episodes as of 2026-09-20).

Every Qwen (and every non-codestral) run is excluded by the model field.

Features (computable at the moment the page would leave the raw window; prefix-only)
------------------------------------------------------------------------------------
Each feature is a function of the episode prefix up to AND INCLUDING this step. Nothing from
a later step is read. Counters are taken STRICTLY BEFORE this step; content features come
from this step's own re-executed output.

  rc_ACK / rc_STRUCTURED / rc_PROSE / rc_LOG / rc_UNKNOWN
      one-hot of compactor.router.classify(tool, re-executed output)
  out_chars                 length of the re-executed output
  page_index                0-based ordinal of this observation among the episode's observations
  pages_read_so_far         read_file observations strictly before this step
  distinct_paths_so_far     distinct paths observed strictly before this step
  path_read_before          1 if this path was read earlier in the episode
  is_task_named             1 if the basename is a task-naming file (questions.md / target.py /
                            README*) - see TASK_NAMED_BASENAMES / TASK_NAMED_STEMS
  steps_since_write         trace steps since the last write_file/edit_file (steps since episode
                            start when there was none)
  harvest_hit               1 if replaying harness.slots.SlotStore.update_from_tool over the
                            prefix adds a fact AT THIS STEP (deterministic, $0)

`harvest_hit` is deliberately computed by PREFIX REPLAY of the deterministic slot harvester,
not from result.json `slots` / `compact_events`. The result.json fields are end-of-episode
state and using them would put future information in a feature. The end-of-episode version is
still recorded per row as `leaky_slots_fact_match` (diagnostic ONLY, never a feature) so the
two can be compared.

Grouping fields (task, arm, condition, run_dir, success, step, path, offset, limit) are
metadata and are never features.

Label
-----
Pages are cached by OBSERVATION (analysis/PAGING_REPLAY.md). A page is (path, offset) for
read_file and (tool, hint) for grep/list_dir/shell. For a reference cache of size k under LRU:

    label = 1  iff the NEXT request of this page after this step is a NON-COMPULSORY MISS
               (the page had been requested before and is no longer in the cache)

Labels are emitted for k in {2, 4, 8} over two sequences: `obs` (all observation steps occupy
a slot, which is what raw_tail_obs_only actually does) and `rf` (read_file only, the
eval/paging_replay.py convention). PRIMARY = obs_k4 (C7 k_start=4 / the shipped K4 arm).
The label does NOT depend on the episode's own arm, so C0 episodes contribute rows too.

`pre_loop[scheme]` is True for rows whose trace step is strictly before the step of the
episode's FIRST non-compulsory miss under that scheme (all rows when there is none).

Usage
-----
    python -m eval.page_dataset                      -> analysis/page_dataset_<stamp>.json
    python -m eval.page_dataset --out PATH --limit N
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compactor.router import classify  # noqa: E402
from harness.slots import SlotStore  # noqa: E402
from harness.tools import Toolbelt  # noqa: E402

# --- prompt-v2 boundary -------------------------------------------------------------------
PROMPT_V2_MIN_STAMP = "20260915T044158Z"
OLD_PROMPT_LITERALS = ("ticket.json", "PROGRESS: found-request-id", "for example report.json")
V2_ONLY_LITERAL = "Every reply must be a tool call"
_STAMP_RE = re.compile(r"(\d{8}T\d{6}Z)$")

OBS_TOOLS = ("read_file", "grep", "list_dir", "shell")
WRITE_TOOLS = ("write_file", "edit_file")
ROUTER_CLASSES = ("ACK", "STRUCTURED", "PROSE", "LOG", "UNKNOWN")

TASK_NAMED_BASENAMES = {"questions.md", "target.py", "prompt.md", "task.yaml"}
TASK_NAMED_STEMS = {"readme"}

FEATURES = (
    [f"rc_{c}" for c in ROUTER_CLASSES]
    + [
        "out_chars",
        "page_index",
        "pages_read_so_far",
        "distinct_paths_so_far",
        "path_read_before",
        "is_task_named",
        "steps_since_write",
        "harvest_hit",
    ]
)
K_REFS = (2, 4, 8)
SCHEMES = ("obs", "rf")
PRIMARY_LABEL = "obs_k4"


def stamp_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def norm_path(p: str) -> str:
    p = str(p or "").replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def run_stamp(name: str) -> str:
    m = _STAMP_RE.search(name)
    return m.group(1) if m else ""


def read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


# --- prompt boundary check ----------------------------------------------------------------
def dumped_system_message(run_dir: Path) -> str | None:
    """First system message from workspace/.prompts.jsonl, or None when there is no dump."""
    rows = read_jsonl(run_dir / "workspace" / ".prompts.jsonl")
    for row in rows:
        for msg in row.get("messages") or []:
            if isinstance(msg, dict) and msg.get("role") == "system":
                return str(msg.get("content") or "")
    return None


def prompt_v2_from_dump(system: str) -> bool:
    """True when the dumped system message is prompt v2 (or v2a).

    BOTH halves are required: none of the old prompt's other-task literals, AND the v2-only
    rule literal. Testing only the absence of the old literals would also pass any third
    prompt version that simply dropped them.
    """
    return (not any(lit in system for lit in OLD_PROMPT_LITERALS)) and V2_ONLY_LITERAL in system


def boundary_check_verdict(check: dict) -> dict:
    """Say plainly whether the dump comparison could have failed, and by how much it is exposed.

    The agreement count is only evidence when BOTH classes are non-empty. When no EXCLUDED run
    carries a dump the negative class is empty, agreement is forced, and the rule
    "select every codestral run" scores exactly the same - which is what
    `trivial_select_all_agree` makes explicit.
    """
    pos = int(check.get("dumps_selected_side", 0))
    neg = int(check.get("dumps_excluded_side", 0))
    discriminative = pos > 0 and neg > 0
    if neg == 0:
        status = (f"confirmatory only - {neg} excluded runs carry a dump, so the check has no "
                  "discriminative power")
    elif pos == 0:
        status = (f"confirmatory only - {pos} selected runs carry a dump, so the check has no "
                  "discriminative power")
    else:
        status = f"discriminative - {pos} selected and {neg} excluded runs carry a dump"
    trivial_all = int(check.get("trivial_select_all_agree", 0))
    trivial_none = int(check.get("trivial_select_none_agree", 0))
    best_trivial = max(trivial_all, trivial_none)
    return {
        "discriminative": discriminative,
        "status": status,
        "agreement_beats_trivial_rule": int(check.get("dumps_agree", 0)) > best_trivial,
        "trivial_rule_note": (
            f"a rule that selected EVERY codestral run would score {trivial_all}/"
            f"{int(check.get('dumps_checked', 0))} agreement here; selecting NONE would score "
            f"{trivial_none}/{int(check.get('dumps_checked', 0))}"),
        "reporting_requirement": (
            f"the boundary is confirmed only on the {pos} selected episodes that carry a prompt "
            f"dump, so any headline number fitted on this dataset must be printed beside the "
            f"same number restricted to those dump-verified episodes"),
    }


# --- arm labels ---------------------------------------------------------------------------
def arm_map() -> dict[str, str]:
    """run_dir basename -> arm name, from analysis/knob_sweep_*.json and matrix_llm_*.json."""
    out: dict[str, str] = {}
    for fp in sorted((ROOT / "analysis").glob("knob_sweep_*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        rows = data if isinstance(data, list) else data.get("rows", [])
        for r in rows if isinstance(rows, list) else []:
            rd, arm = r.get("run_dir"), r.get("arm")
            if rd and arm:
                out[os.path.basename(str(rd))] = str(arm)
    for fp in sorted((ROOT / "analysis").glob("matrix_llm_*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for r in data if isinstance(data, list) else []:
            rd, arm = r.get("run_dir"), r.get("condition")
            if rd and arm:
                out.setdefault(os.path.basename(str(rd)), str(arm))
    return out


# --- labelling ----------------------------------------------------------------------------
def noncompulsory_labels(pages: list[Any], k: int) -> tuple[list[int], int | None]:
    """LRU cache of size k over `pages`.

    Returns (labels, first_miss_index) where labels[i] == 1 iff the NEXT request of pages[i]
    after i is a non-compulsory miss, and first_miss_index is the index of the first
    non-compulsory miss (None when there is none).
    """
    n = len(pages)
    labels = [0] * n
    cache: list[Any] = []
    seen: set[Any] = set()
    last_idx: dict[Any, int] = {}
    first_miss: int | None = None
    for i, pg in enumerate(pages):
        if pg in cache:
            cache.remove(pg)
            cache.append(pg)
        else:
            if pg in seen:  # non-compulsory miss
                if first_miss is None:
                    first_miss = i
                prev = last_idx.get(pg)
                if prev is not None:
                    labels[prev] = 1
            cache.append(pg)
            if len(cache) > k:
                cache.pop(0)
        seen.add(pg)
        last_idx[pg] = i
    return labels, first_miss


# --- one episode --------------------------------------------------------------------------
def page_key(row: dict) -> tuple[str, str]:
    tool = str(row.get("tool") or "")
    args = row.get("args") if isinstance(row.get("args"), dict) else {}
    if tool == "read_file":
        path = norm_path(args.get("path") or row.get("hint") or "")
        return (f"read_file:{path}", str(int(args.get("offset") or 1)))
    ident = norm_path(args.get("path") or args.get("pattern") or args.get("cmd") or row.get("hint") or "")
    return (f"{tool}:{ident}", "")


def is_task_named(path: str) -> int:
    base = os.path.basename(norm_path(path)).lower()
    stem = base.split(".", 1)[0]
    return int(base in TASK_NAMED_BASENAMES or stem in TASK_NAMED_STEMS)


def episode_rows(run_dir: Path, result: dict, arm: str) -> list[dict]:
    """One row per observation step of one episode. Prefix-only features."""
    trace = read_jsonl(run_dir / "workspace" / ".trace.jsonl")
    if not trace:
        return []
    ws = run_dir / "workspace"
    tb = Toolbelt(ws) if ws.is_dir() else None

    written_paths: set[str] = set()
    for r in trace:
        if r.get("tool") in WRITE_TOOLS:
            a = r.get("args") if isinstance(r.get("args"), dict) else {}
            p = norm_path(a.get("path") or r.get("hint") or "")
            if p:
                written_paths.add(p)

    slots = SlotStore()
    slots.code_harvest = True
    slots.prose_harvest = True
    slots.track_visits = True

    # end-of-episode harvested values: diagnostic only, NEVER a feature
    end_facts = [str(f) for f in (result.get("slots") or {}).get("facts", []) if str(f).strip()]
    fact_values = {f.split(":", 1)[-1].strip() for f in end_facts}
    fact_values.discard("")

    n_obs = 0
    n_pages = 0
    distinct_paths: set[str] = set()
    read_paths: set[str] = set()
    last_write_step = -1
    rows: list[dict] = []

    for step, r in enumerate(trace):
        tool = str(r.get("tool") or "")
        args = r.get("args") if isinstance(r.get("args"), dict) else {}
        path = norm_path(args.get("path") or r.get("hint") or "")
        exit_code = int(r.get("exit", 0) or 0)

        output = ""
        reconstructable = False
        if tool == "read_file" and tb is not None and args.get("path"):
            try:
                output = tb.read_file(args["path"], int(args.get("offset") or 1), int(args.get("limit") or 200))
                reconstructable = True
            except Exception:  # noqa: BLE001 - file gone: content features unavailable
                output, reconstructable = "", False

        if tool in OBS_TOOLS:
            rc = classify(tool, output) if reconstructable else "UNKNOWN"
            feats = {f"rc_{c}": int(rc == c) for c in ROUTER_CLASSES}
            feats.update(
                out_chars=len(output),
                page_index=n_obs,
                pages_read_so_far=n_pages,
                distinct_paths_so_far=len(distinct_paths),
                path_read_before=int(bool(path) and path in read_paths),
                is_task_named=is_task_named(path),
                steps_since_write=step - last_write_step if last_write_step >= 0 else step,
                harvest_hit=0,  # filled below, after the slot replay of THIS step
            )
            rows.append({
                "run_dir": run_dir.name,
                "task": str(result.get("task_id") or run_dir.name.split("_", 1)[0]),
                "arm": arm,
                "condition": str(result.get("condition") or ""),
                "success": bool(result.get("success")),
                "step": step,
                "obs_index": n_obs,
                "tool": tool,
                "path": path,
                "offset": int(args.get("offset") or 1) if tool == "read_file" else None,
                "limit": int(args.get("limit") or 200) if tool == "read_file" else None,
                "exit": exit_code,
                "router_class": rc,
                "reconstructable": reconstructable,
                "path_written_in_episode": bool(path) and path in written_paths,
                "page": list(page_key(r)),
                "leaky_slots_fact_match": bool(reconstructable and any(v in output for v in fact_values)),
                "features": feats,
            })

        # prefix state update (strictly AFTER the row for this step was emitted)
        try:
            slots.update_from_tool(tool, dict(args), output, exit_code)
        except Exception:  # noqa: BLE001 - harvester must never break the replay
            slots.just_added = []
        if tool in OBS_TOOLS and rows:
            rows[-1]["features"]["harvest_hit"] = int(bool(getattr(slots, "just_added", [])))
        if tool in OBS_TOOLS:
            n_obs += 1
            if tool == "read_file":
                n_pages += 1
            if path:
                distinct_paths.add(path)
                read_paths.add(path)
        if tool in WRITE_TOOLS:
            last_write_step = step

    # labels
    obs_pages = [tuple(row["page"]) for row in rows]
    rf_idx = [i for i, row in enumerate(rows) if row["tool"] == "read_file"]
    rf_pages = [obs_pages[i] for i in rf_idx]
    for row in rows:
        row["labels"] = {}
        row["pre_loop"] = {}
    for k in K_REFS:
        lab, first = noncompulsory_labels(obs_pages, k)
        first_step = rows[first]["step"] if first is not None else None
        for i, row in enumerate(rows):
            row["labels"][f"obs_k{k}"] = lab[i]
            row["pre_loop"][f"obs_k{k}"] = first_step is None or row["step"] < first_step
        lab, first = noncompulsory_labels(rf_pages, k)
        first_step = rows[rf_idx[first]]["step"] if first is not None else None
        rf_lab = {rf_idx[i]: lab[i] for i in range(len(rf_idx))}
        for i, row in enumerate(rows):
            row["labels"][f"rf_k{k}"] = rf_lab.get(i, 0)
            row["pre_loop"][f"rf_k{k}"] = first_step is None or row["step"] < first_step
    return rows


# --- corpus -------------------------------------------------------------------------------
def select_episodes(min_stamp: str = PROMPT_V2_MIN_STAMP) -> tuple[list[dict], dict]:
    """Codestral runs at/after the boundary, plus the boundary-check report."""
    arms = arm_map()
    kept: list[dict] = []
    check = {
        "rule": f"run stamp >= {min_stamp}",
        "n_codestral": 0,
        "n_selected": 0,
        "n_excluded_before_stamp": 0,
        "n_nonn_codestral_excluded": 0,
        "dumps_checked": 0,
        "dumps_agree": 0,
        "dumps_disagree": 0,
        "disagreements": [],
        "selected_without_dump": 0,
        "excluded_with_dump": 0,
        # class sizes of the comparison; agreement means nothing unless BOTH are non-zero
        "dumps_selected_side": 0,
        "dumps_excluded_side": 0,
        # counterfactual scores of the two rules that carry no information at all
        "trivial_select_all_agree": 0,
        "trivial_select_none_agree": 0,
        # what the dumps actually contain
        "dumps_with_v2_only_literal": 0,
        "dumps_with_old_prompt_literal": 0,
        "models_excluded": {},
    }
    for res in sorted(ROOT.glob("trajectories/*/result.json")):
        try:
            result = json.loads(res.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            continue
        model = str(result.get("model") or "")
        run_dir = res.parent
        if "codestral" not in model.lower():
            check["n_nonn_codestral_excluded"] += 1
            check["models_excluded"][model] = check["models_excluded"].get(model, 0) + 1
            continue
        check["n_codestral"] += 1
        stamp = run_stamp(run_dir.name)
        selected = bool(stamp) and stamp >= min_stamp
        system = dumped_system_message(run_dir)
        if system is not None:
            check["dumps_checked"] += 1
            dump_v2 = prompt_v2_from_dump(system)
            check["dumps_selected_side" if selected else "dumps_excluded_side"] += 1
            check["trivial_select_all_agree"] += int(dump_v2 is True)
            check["trivial_select_none_agree"] += int(dump_v2 is False)
            check["dumps_with_v2_only_literal"] += int(V2_ONLY_LITERAL in system)
            check["dumps_with_old_prompt_literal"] += int(any(l in system for l in OLD_PROMPT_LITERALS))
            if dump_v2 == selected:
                check["dumps_agree"] += 1
            else:
                check["dumps_disagree"] += 1
                check["disagreements"].append({
                    "run_dir": run_dir.name, "stamp": stamp,
                    "stamp_rule_says_v2": selected, "dump_says_v2": dump_v2,
                    "v2_only_rule_present": V2_ONLY_LITERAL in system,
                })
            if not selected:
                check["excluded_with_dump"] += 1
        elif selected:
            check["selected_without_dump"] += 1
        if not selected:
            check["n_excluded_before_stamp"] += 1
            continue
        check["n_selected"] += 1
        kept.append({
            "run_dir": run_dir,
            "result": result,
            "arm": arms.get(run_dir.name, str(result.get("condition") or "?")),
            "has_dump": system is not None,
        })
    check.update(boundary_check_verdict(check))
    return kept, check


def build(min_stamp: str = PROMPT_V2_MIN_STAMP, limit: int | None = None) -> dict:
    episodes, check = select_episodes(min_stamp)
    if limit:
        episodes = episodes[:limit]
    rows: list[dict] = []
    ep_records: list[dict] = []
    for ep in episodes:
        r = episode_rows(ep["run_dir"], ep["result"], ep["arm"])
        rows.extend(r)
        ep_records.append({
            "run_dir": ep["run_dir"].name,
            "task": str(ep["result"].get("task_id") or ""),
            "arm": ep["arm"],
            "condition": str(ep["result"].get("condition") or ""),
            "success": bool(ep["result"].get("success")),
            "steps": int(ep["result"].get("steps") or 0),
            "n_rows": len(r),
            "has_prompt_dump": ep["has_dump"],
        })
    summary = summarise(rows, ep_records)
    return {
        "kind": "page_dataset",
        "stamp": stamp_now(),
        "features": list(FEATURES),
        "label_schemes": [f"{s}_k{k}" for s in SCHEMES for k in K_REFS],
        "primary_label": PRIMARY_LABEL,
        "boundary_check": check,
        "provenance": {
            "root": str(ROOT),
            "prompt_v2_min_stamp": min_stamp,
            "old_prompt_literals": list(OLD_PROMPT_LITERALS),
            "v2_only_literal": V2_ONLY_LITERAL,
            "dump_rule": "no old-prompt literal AND the v2-only literal present (both required)",
            "boundary_check_is": (
                "a comparison, not a test, unless boundary_check.discriminative is true; see "
                "boundary_check.status and boundary_check.trivial_rule_note"),
            "obs_tools": list(OBS_TOOLS),
            "task_named": sorted(TASK_NAMED_BASENAMES | {s + "*" for s in TASK_NAMED_STEMS}),
            "harvest_hit_source": "prefix replay of harness.slots.SlotStore.update_from_tool",
            "leaky_field": "leaky_slots_fact_match (result.json slots; diagnostic only)",
            "no_model_calls": True,
        },
        "episodes": ep_records,
        "summary": summary,
        "rows": rows,
    }


def summarise(rows: list[dict], eps: list[dict]) -> dict:
    def rate(sel: list[dict], key: str) -> dict:
        pos = sum(r["labels"][key] for r in sel)
        return {"n": len(sel), "pos": pos, "base_rate": (pos / len(sel)) if sel else None}

    clean = [r for r in rows if r["tool"] == "read_file" and r["reconstructable"] and not r["path_written_in_episode"]]
    out: dict[str, Any] = {
        "n_episodes": len(eps),
        "n_rows": len(rows),
        "n_rows_read_file": sum(1 for r in rows if r["tool"] == "read_file"),
        "n_rows_reconstructable": sum(1 for r in rows if r["reconstructable"]),
        "n_rows_clean": len(clean),
        "n_rows_path_written_in_episode": sum(1 for r in rows if r["path_written_in_episode"]),
        "by_tool": {},
        "by_label_scheme": {},
        "per_task": {},
        "harvest_hit_vs_leaky": {},
    }
    for t in OBS_TOOLS:
        out["by_tool"][t] = sum(1 for r in rows if r["tool"] == t)
    for key in [f"{s}_k{k}" for s in SCHEMES for k in K_REFS]:
        pre = [r for r in clean if r["pre_loop"][key]]
        out["by_label_scheme"][key] = {"all_clean": rate(clean, key), "pre_loop_clean": rate(pre, key)}
    tasks = sorted({r["task"] for r in rows})
    for t in tasks:
        sel = [r for r in clean if r["task"] == t]
        pre = [r for r in sel if r["pre_loop"][PRIMARY_LABEL]]
        out["per_task"][t] = {
            "episodes": sum(1 for e in eps if e["task"] == t),
            "all_clean": rate(sel, PRIMARY_LABEL),
            "pre_loop_clean": rate(pre, PRIMARY_LABEL),
        }
    agree = sum(1 for r in clean if bool(r["features"]["harvest_hit"]) == bool(r["leaky_slots_fact_match"]))
    out["harvest_hit_vs_leaky"] = {
        "n": len(clean),
        "agree": agree,
        "harvest_hit_pos": sum(1 for r in clean if r["features"]["harvest_hit"]),
        "leaky_pos": sum(1 for r in clean if r["leaky_slots_fact_match"]),
    }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the offline page-hazard dataset ($0).")
    ap.add_argument("--out", default=None, help="output path (default analysis/page_dataset_<stamp>.json)")
    ap.add_argument("--min-stamp", default=PROMPT_V2_MIN_STAMP)
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args(argv)

    data = build(args.min_stamp, args.limit)
    out = Path(args.out) if args.out else ROOT / "analysis" / f"page_dataset_{data['stamp']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    out.write_text(json.dumps(data, indent=1), encoding="utf-8")

    s = data["summary"]
    c = data["boundary_check"]
    print(f"episodes {s['n_episodes']}  rows {s['n_rows']}  read_file {s['n_rows_read_file']}  clean {s['n_rows_clean']}")
    print(f"boundary: {c['rule']}  selected {c['n_selected']}/{c['n_codestral']} codestral runs; "
          f"dumps checked {c['dumps_checked']} agree {c['dumps_agree']} disagree {c['dumps_disagree']}; "
          f"selected without dump {c['selected_without_dump']}")
    print(f"boundary check: {c['status']} "
          f"(selected-side {c['dumps_selected_side']}, excluded-side {c['dumps_excluded_side']}; "
          f"{c['trivial_rule_note']})")
    print(f"  {c['reporting_requirement']}")
    for key, v in s["by_label_scheme"].items():
        a, p = v["all_clean"], v["pre_loop_clean"]
        print(f"  {key:8s} all n={a['n']:5d} pos={a['pos']:4d} base={a['base_rate']:.4f}   "
              f"pre-loop n={p['n']:5d} pos={p['pos']:4d} base={(p['base_rate'] if p['base_rate'] is not None else float('nan')):.4f}")
    print("per task (primary %s):" % PRIMARY_LABEL)
    for t, v in s["per_task"].items():
        a, p = v["all_clean"], v["pre_loop_clean"]
        print(f"  {t:8s} eps={v['episodes']:3d} all n={a['n']:5d} pos={a['pos']:4d} "
              f"base={(a['base_rate'] if a['base_rate'] is not None else float('nan')):.4f}  "
              f"pre n={p['n']:5d} pos={p['pos']:4d}")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
