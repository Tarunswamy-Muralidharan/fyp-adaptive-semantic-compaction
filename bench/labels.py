"""Deterministic failure labels for recorded runs (Track D' CompactAudit, Week 2, $0).

One label per run from result.json plus workspace/.trace.jsonl. No model call, no live API.
Nothing in this module is imported by the harness; it only reads artifacts.

Labels and their signatures
---------------------------
PASS         result.success is true (any reason, including *+late_verify_pass).
TRANSPORT    result.reason contains one of APIConnection / RateLimit / 429 / llm_error.
LOOP         over the read_file request sequence (path, offset) rebuilt from the trace
             (args.path/args.offset, or the hint with offset 1 on old traces; result.tool_trace
             is the fallback when no trace exists): >= 30% of read_file calls are re-reads of an
             already-read (path, offset) with at least LOOP_MIN_READS reads, or any path is
             read >= 4 times.
PARROT       >= 3 consecutive text-only turns (trace rows / tool_trace entries named 'nudge'),
             or assistant text carrying a default-prompt example literal ('found-request-id',
             'ticket.json') on a task that has no such file, or a trace row whose tool name is
             not a real tool (the shim parsed model-written fake tool output as a tool name).
STOP_EARLY   reason starts with verify_failed (the agent reached a terminal artifact) AND the
             distinct required hop pages read < required AND no loop signature. Only for tasks
             with a hop manifest (HOP_RULES) and only when the reads are recoverable.
CHANNEL      reason starts with verify_failed AND the slots hold every required fact:
             T22 the 8 authoritative const facts const:rNN.py:RATE_RNN:...; T30*/T31* the 8
             answer facts Q1:..Q8:; T20 the 12 seal facts pNN.md:SEAL (extension, same shape).
INFORMATION  reason starts with verify_failed AND at least one required fact is missing from
             the slots (tasks with a FACT_RULES entry only).
RESOURCE     reason is watchdog_tokens / watchdog_time / cap_exceeded / max_steps and none of
             the signatures above fired (the loop signature in particular).
GRADED       reason starts with verify_failed on a task whose verify.py returns a SCORE rather
             than a verdict (GRADED_TASKS: ACONNQ, NQSHAPE), and no real-failure signature
             fired. Partial credit on open-domain QA is not a failure mode; these runs are
             scored by EM/F1 elsewhere (bench/metrics/acon_grounding.py) and are excluded from
             pass-rate denominators here.
OTHER        nothing matched: a verify_failed run on a pass/fail task with no fact rule
             (T21, T01, T07, T02) and no loop / parrot / stop-early signature. Reported so
             that no run is silently forced into a label.

Precedence (first match wins):
    PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE > GRADED > OTHER
Rationale: a pass is a pass whatever the trace looks like; a transport error explains any
truncated trace; a loop explains a hit cap or a missing hop; parroting explains a wrong
artifact; stopping early explains missing facts; facts present but unverified is a channel
problem; facts absent is an information problem; a cap with none of those is a resource
problem. Facts are counted by presence, not correctness (verify.py is the only judge of
correctness; on code-answer tasks presence ~ correctness, on prose tasks it is not).

Usage:
    python -m bench.labels [--root trajectories] [--out analysis] [--stamp YYYYmmddTHHMMSSZ]
        -> analysis/failure_labels_<stamp>.json and analysis/FAILURE_LABELS.md (both new files)
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

LABELS = ["PASS", "TRANSPORT", "LOOP", "PARROT", "STOP_EARLY", "CHANNEL", "INFORMATION", "RESOURCE",
          "GRADED", "OTHER"]
PRECEDENCE = LABELS  # first match wins, OTHER is the residual

# Tasks whose verify.py returns a GRADED score, not a pass/fail verdict: `verify_failed` on one of
# these only means the score was below 1.0 (an ACON item answering 1 of 8 sub-questions is partial
# credit on open-domain QA). They are labelled GRADED so they cannot be read as failures, and they
# are excluded from every pass-rate denominator in the taxonomy table. The transport, loop, parrot
# and resource signatures still win over GRADED, because those are real failures on any task.
GRADED_TASKS = ("ACONNQ", "NQSHAPE")

TRANSPORT_MARKERS = ("APIConnection", "RateLimit", "429", "llm_error")
RESOURCE_REASONS = ("watchdog_tokens", "watchdog_time", "cap_exceeded", "max_steps")
KNOWN_TOOLS = {"read_file", "write_file", "edit_file", "list_dir", "grep", "shell", "finish", "nudge"}

LOOP_REREAD_FRAC = 0.30
LOOP_MIN_READS = 4
LOOP_PATH_REPEATS = 4
PARROT_NUDGE_RUN = 3

# default-prompt example literals -> tasks on which the literal is legitimate
PARROT_LITERALS = {
    "found-request-id": {"T02"},
    "ticket.json": {"T20"},
}

# task_id prefix -> (required page list, required count). Presence of a read is counted; the
# EOF rule is bench/metrics/hop_coverage's job, not this module's.
HOP_RULES = {
    "T30": ([f"corpus/q{i:02d}.md" for i in range(1, 9)], 8),
    "T31": ([f"evidence/e{i:02d}.md" for i in range(1, 9)], 8),
    "T20": ([f"packets/p{i:02d}.md" for i in range(1, 13)], 12),
    "T22": ([f"refs/r{i:02d}.py" for i in range(1, 9)], 8),
    # 2026-09-20: the two tasks built this week (bench/hops/T32C.json, bench/hops/T23.json).
    "T32C": ([f"evidence/e{i:02d}.md" for i in range(1, 13)], 12),
    "T23": ([f"refs/r{i:02d}.py" for i in range(1, 17)], 16),
}

# task_id prefix -> (regex with one capture group naming the fact slot, required distinct count)
FACT_RULES = {
    "T22": (re.compile(r"^const:r(\d\d)\.py:RATE_R\1:"), 8),
    "T30": (re.compile(r"^Q([1-8]):"), 8),
    "T31": (re.compile(r"^Q([1-8]):"), 8),
    "T20": (re.compile(r"^p(\d\d)\.md:[A-Z0-9]{4}$"), 12),
    # 2026-09-20: same shapes at the new sizes (T32C answers Q1..Q12; T23 constants r01..r16).
    "T32C": (re.compile(r"^Q(1[0-2]|[1-9]):"), 12),
    "T23": (re.compile(r"^const:r(\d\d)\.py:RATE_R\1:"), 16),
}


def _rule(table: dict, task_id: str):
    """Longest task-id prefix match (T31C -> T31, T30B -> T30, T22 -> T22)."""
    best = None
    for prefix, rule in table.items():
        if str(task_id).startswith(prefix) and (best is None or len(prefix) > len(best[0])):
            best = (prefix, rule)
    return best[1] if best else None


def _norm(path) -> str:
    p = str(path or "").replace("\\", "/").strip()
    while p.startswith("./"):
        p = p[2:]
    return p


# ---------------------------------------------------------------- artifact loading

def load_trace(run_dir: Path) -> list[dict] | None:
    tp = Path(run_dir) / "workspace" / ".trace.jsonl"
    if not tp.is_file():
        return None
    rows: list[dict] = []
    with tp.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def _reads_from_trace(rows: list[dict]) -> list[tuple[str, int]]:
    reads = []
    for r in rows:
        if r.get("tool") != "read_file":
            continue
        args = r.get("args")
        if isinstance(args, dict) and args.get("path"):
            try:
                off = int(args.get("offset") or 1)
            except (TypeError, ValueError):
                off = 1
            reads.append((_norm(args["path"]), off))
        elif r.get("hint"):
            reads.append((_norm(r["hint"]), 1))
    return reads


def _reads_from_tool_trace(tool_trace: list) -> list[tuple[str, int]]:
    reads = []
    for e in tool_trace or []:
        s = str(e)
        if s.startswith("read_file "):
            reads.append((_norm(s[len("read_file "):].split()[0] if s[len("read_file "):].split() else ""), 1))
    return reads


def _nudge_seq(rows: list[dict] | None, tool_trace: list) -> list[bool]:
    if rows is not None:
        return [r.get("tool") == "nudge" for r in rows]
    return [str(e) == "nudge" for e in (tool_trace or [])]


def _max_run(flags: list[bool]) -> int:
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def _facts(result: dict) -> list[str]:
    slots = result.get("slots")
    facts = []
    if isinstance(slots, dict) and isinstance(slots.get("facts"), list):
        facts = [str(f) for f in slots["facts"]]
    elif isinstance(result.get("slots_facts"), list):  # older artifacts (NQSHAPE, horizon)
        facts = [str(f) for f in result["slots_facts"]]
    return facts


# ---------------------------------------------------------------- signals

def signals(result: dict, rows: list[dict] | None) -> dict:
    """Every measurable signature, independent of precedence. Pure function of the artifacts."""
    task_id = str(result.get("task_id") or "")
    reason = str(result.get("reason") or "")
    tool_trace = result.get("tool_trace") or []

    # -- reads / loop
    if rows is not None:
        reads = _reads_from_trace(rows)
        reads_source = "trace"
    elif tool_trace:
        reads = _reads_from_tool_trace(tool_trace)
        reads_source = "tool_trace"
    else:
        reads, reads_source = [], "none"
    seen: set = set()
    rereads = 0
    for key in reads:
        if key in seen:
            rereads += 1
        seen.add(key)
    path_counts = collections.Counter(p for p, _ in reads)
    max_path_reads = max(path_counts.values()) if path_counts else 0
    reread_frac = (rereads / len(reads)) if reads else 0.0
    loop = (len(reads) >= LOOP_MIN_READS and reread_frac >= LOOP_REREAD_FRAC) or max_path_reads >= LOOP_PATH_REPEATS

    # -- parrot
    nudge_run = _max_run(_nudge_seq(rows, tool_trace))
    literals_hit: list[str] = []
    fabricated_rows = 0
    if rows is not None:
        for r in rows:
            tool = str(r.get("tool") or "")
            if tool and tool not in KNOWN_TOOLS:
                fabricated_rows += 1
            text = str(r.get("assistant") or "")
            for lit, ok_tasks in PARROT_LITERALS.items():
                if lit in text and not any(task_id.startswith(t) for t in ok_tasks) and lit not in literals_hit:
                    literals_hit.append(lit)
    parrot = nudge_run >= PARROT_NUDGE_RUN or bool(literals_hit) or fabricated_rows > 0

    # -- hops
    hop_rule = _rule(HOP_RULES, task_id)
    if hop_rule and reads_source != "none":
        pages, hops_required = hop_rule
        read_paths = {p for p, _ in reads}
        hops_read = sum(1 for pg in pages if pg in read_paths)
    else:
        hops_required = hop_rule[1] if hop_rule else None
        hops_read = None

    # -- facts
    fact_rule = _rule(FACT_RULES, task_id)
    facts = _facts(result)
    if fact_rule:
        rx, facts_required = fact_rule
        keys = {m.group(1) for f in facts for m in [rx.match(f)] if m}
        facts_present = len(keys)
    else:
        facts_required, facts_present = None, None

    return {
        "reason": reason,
        "success": bool(result.get("success")),
        "verify_failed": reason.startswith("verify_failed"),
        "transport": any(m in reason for m in TRANSPORT_MARKERS),
        "resource": any(reason.startswith(m) for m in RESOURCE_REASONS),
        "reads_source": reads_source,
        "n_reads": len(reads),
        "n_rereads": rereads,
        "reread_frac": round(reread_frac, 4),
        "max_path_reads": max_path_reads,
        "loop": bool(loop),
        "nudge_run": nudge_run,
        "literals": literals_hit,
        "fabricated_rows": fabricated_rows,
        "parrot": bool(parrot),
        "hops_read": hops_read,
        "hops_required": hops_required,
        "graded_task": str(task_id).startswith(GRADED_TASKS),
        "facts_present": facts_present,
        "facts_required": facts_required,
        "n_facts": len(facts),
    }


def label_from_signals(s: dict) -> str:
    """Apply the fixed precedence PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE."""
    if s["success"]:
        return "PASS"
    if s["transport"]:
        return "TRANSPORT"
    if s["loop"]:
        return "LOOP"
    if s["parrot"]:
        return "PARROT"
    vf = s["verify_failed"]
    hops_known = s["hops_read"] is not None and s["hops_required"] is not None
    if vf and hops_known and s["hops_read"] < s["hops_required"]:
        return "STOP_EARLY"
    facts_known = s["facts_present"] is not None and s["facts_required"] is not None
    if vf and facts_known and s["facts_present"] >= s["facts_required"]:
        return "CHANNEL"
    if vf and facts_known and s["facts_present"] < s["facts_required"]:
        return "INFORMATION"
    if s["resource"]:
        return "RESOURCE"
    if vf and s.get("graded_task"):
        return "GRADED"
    return "OTHER"


def label_result(result: dict, rows: list[dict] | None) -> dict:
    s = signals(result, rows)
    return {"label": label_from_signals(s), "signals": s}


def label_run(run_dir: str | Path) -> dict | None:
    run_dir = Path(run_dir)
    rp = run_dir / "result.json"
    if not rp.is_file():
        return None
    try:
        result = json.loads(rp.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(result, dict):
        return None
    out = label_result(result, load_trace(run_dir))
    out.update({
        "run": run_dir.name,
        "task": result.get("task_id"),
        "condition": result.get("condition"),
        "model": result.get("model"),
        "backend": result.get("backend"),
        "seed": result.get("seed"),
        "steps": result.get("steps"),
        "peak_tokens": result.get("peak_tokens"),
        "total_tokens": result.get("total_tokens"),
        "has_trace": (run_dir / "workspace" / ".trace.jsonl").is_file(),
    })
    return out


# ---------------------------------------------------------------- arm names from sweep artifacts

def arm_map(analysis_dir: Path) -> dict[str, str]:
    """run_dir basename -> arm name from analysis/knob_sweep_*.json (condition is the fallback)."""
    out: dict[str, str] = {}
    for f in sorted(glob.glob(str(analysis_dir / "knob_sweep_*.json"))):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        rows = d if isinstance(d, list) else d.get("rows", [])
        if not isinstance(rows, list):
            continue
        for r in rows:
            if isinstance(r, dict) and r.get("run_dir") and r.get("arm"):
                out[os.path.basename(str(r["run_dir"]).rstrip("/\\"))] = str(r["arm"])
    return out


# ---------------------------------------------------------------- batch + report

def label_all(root: Path, arms: dict[str, str] | None = None) -> list[dict]:
    arms = arms or {}
    rows = []
    for d in sorted(Path(root).iterdir()):
        if not d.is_dir():
            continue
        r = label_run(d)
        if r is None:
            continue
        r["arm"] = arms.get(d.name) or r.get("condition") or "?"
        rows.append(r)
    return rows


def _table(rows: list[dict]) -> tuple[list[tuple], dict]:
    cells: dict = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        cells[(str(r.get("task")), str(r.get("arm")), str(r.get("backend") or "?"))][r["label"]] += 1
    keys = sorted(cells)
    return keys, cells


def render_md(rows: list[dict], stamp: str, json_name: str) -> str:
    keys, cells = _table(rows)
    totals = collections.Counter(r["label"] for r in rows)
    lines = [
        f"# Failure labels ({stamp})",
        "",
        f"Source: every `trajectories/*` with a `result.json` ({len(rows)} runs; "
        f"{sum(1 for r in rows if r['has_trace'])} with a `.trace.jsonl`). Artifact: `analysis/{json_name}`. "
        "Generated by `python -m bench.labels`; deterministic, no model call.",
        "",
        "## Rule (fixed precedence, first match wins)",
        "",
        "`PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE` (`OTHER` = no rule matched).",
        "",
        "- PASS: `success` true.",
        "- TRANSPORT: `reason` contains APIConnection / RateLimit / 429 / llm_error.",
        f"- LOOP: >= {int(LOOP_REREAD_FRAC * 100)}% of read_file calls re-read an already-read (path, offset) "
        f"(min {LOOP_MIN_READS} reads), or any path read >= {LOOP_PATH_REPEATS} times. Reads come from the trace "
        "(`args`, or `hint` at offset 1 on old traces), else from `result.tool_trace`.",
        f"- PARROT: >= {PARROT_NUDGE_RUN} consecutive text-only turns (nudges), or assistant text containing "
        "`found-request-id` / `ticket.json` on a task without such a file, or a trace row whose tool name is model-written fake tool output.",
        "- STOP_EARLY: `reason` starts with verify_failed AND distinct required hop pages read < required AND no loop. "
        "Hop manifests: T30* corpus/q01-q08, T31* evidence/e01-e08, T20 packets/p01-p12, T22 refs/r01-r08 (presence only; the EOF rule is hop_coverage's).",
        "- CHANNEL: verify_failed AND slots hold every required fact (T22: 8 `const:rNN.py:RATE_RNN`; T30*/T31*: 8 `Qn:`; T20: 12 `pNN.md:SEAL`). Presence, not correctness.",
        "- INFORMATION: verify_failed AND a required fact is missing (tasks with a fact rule only).",
        "- RESOURCE: watchdog_tokens / watchdog_time / cap_exceeded / max_steps with no loop signature.",
        "- OTHER: verify_failed on a task without a fact rule (T21, T01, T07, T02, ACONNQ, NQSHAPE) and no other signature.",
        "",
        "Caveats: oracle runs and old traces carry no assistant text, so PARROT can only fire on runs that have it; "
        "runs without a trace and with an empty `tool_trace` have unknown hop coverage (STOP_EARLY cannot fire). "
        "Arm names come from `analysis/knob_sweep_*.json` when the run appears there, else `result.condition`.",
        "",
        "## Totals",
        "",
        "| label | runs |",
        "| --- | ---: |",
    ]
    for lab in LABELS:
        lines.append(f"| {lab} | {totals.get(lab, 0)} |")
    lines += ["", "## By task x arm x label", "", "| task | arm | backend | n | " + " | ".join(LABELS) + " |",
              "| --- | --- | --- | ---: | " + " | ".join("---:" for _ in LABELS) + " |"]
    for k in keys:
        c = cells[k]
        n = sum(c.values())
        lines.append(f"| {k[0]} | {k[1]} | {k[2]} | {n} | " + " | ".join(str(c.get(lab, 0)) for lab in LABELS) + " |")
    lines += ["", "## By task x model x label (llm backend only)", "", "| task | model | n | " + " | ".join(LABELS) + " |",
              "| --- | --- | ---: | " + " | ".join("---:" for _ in LABELS) + " |"]
    bym: dict = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        if r.get("backend") == "llm":
            bym[(str(r.get("task")), str(r.get("model")))][r["label"]] += 1
    for k in sorted(bym):
        c = bym[k]
        lines.append(f"| {k[0]} | {k[1]} | {sum(c.values())} | " + " | ".join(str(c.get(lab, 0)) for lab in LABELS) + " |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT / "trajectories"))
    ap.add_argument("--out", default=str(ROOT / "analysis"))
    ap.add_argument("--stamp", default=None)
    args = ap.parse_args(argv)
    stamp = args.stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = label_all(Path(args.root), arm_map(out_dir))
    json_name = f"failure_labels_{stamp}.json"
    payload = {
        "stamp": stamp,
        "root": str(args.root),
        "precedence": PRECEDENCE,
        "params": {
            "loop_reread_frac": LOOP_REREAD_FRAC, "loop_min_reads": LOOP_MIN_READS, "loop_path_repeats": LOOP_PATH_REPEATS,
            "parrot_nudge_run": PARROT_NUDGE_RUN, "parrot_literals": {k: sorted(v) for k, v in PARROT_LITERALS.items()},
            "transport_markers": list(TRANSPORT_MARKERS), "resource_reasons": list(RESOURCE_REASONS),
            "hop_rules": {k: v[0] for k, v in HOP_RULES.items()},
            "fact_rules": {k: {"regex": v[0].pattern, "required": v[1]} for k, v in FACT_RULES.items()},
        },
        "n_runs": len(rows),
        "totals": dict(collections.Counter(r["label"] for r in rows)),
        "rows": rows,
    }
    (out_dir / json_name).write_text(json.dumps(payload, indent=1), encoding="utf-8")
    md_path = out_dir / "FAILURE_LABELS.md"
    if md_path.exists():  # never overwrite an earlier report: fall back to a stamped name
        md_path = out_dir / f"FAILURE_LABELS_{stamp}.md"
    md_path.write_text(render_md(rows, stamp, json_name), encoding="utf-8")
    print(f"{len(rows)} runs -> {out_dir / json_name}")
    print(f"table -> {md_path}")
    for lab in LABELS:
        print(f"  {lab:12s} {payload['totals'].get(lab, 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
