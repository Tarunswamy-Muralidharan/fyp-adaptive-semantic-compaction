"""State-indexed replay hazard probe (Track C', PREREG_C sections 2-3).

Generalises eval/divergence_probe.py (untouched) from one decision state to every
recorded model call of a run. For a state j (an index into workspace/.prompts.jsonl)
and a window k, the history is rebuilt from the run's own read order up to j with k
observation pages raw -- recency = the last k reads, earliest = the first k, random =
k reads drawn with seed = state index -- exactly as divergence_probe.rebuild does:
[system, task, slots] copied from the recorded prompt j, the selected pages re-read
from the run's workspace through harness.tools.Toolbelt, every other page absent.
k=all keeps every page. Non-read tool steps that trail the last read (the write_file
of a post-write state) are copied verbatim from the recorded prompt by default
(--keep-actions trailing); --keep-actions none is the literal divergence_probe
rebuild (reads only).

Each sample is labelled 5-way against the read order up to j:
  ACT                   write_file / edit_file / finish
  READ-UNREAD           read_file of a path never read before j
  REREAD-IN-WINDOW      read_file of a path currently raw
  REREAD-OUT-OF-WINDOW  read_file of a path read before j but not raw (loop entry)
  TEXT                  no tool call
  OTHER                 any other tool (list_dir, grep, shell)
h_j(k) = REREAD-OUT-OF-WINDOW rate at state j under window k.

Usage:
  python -m eval.hazard_probe <run_dir> --dry-run --states 4,7,10 --k 1,2,4,all --n 10
  python -m eval.hazard_probe <run_dir> --list-states
  python -m eval.hazard_probe <run_dir> --states 4,7 --k 2,4 --n 10 --temperature 0.7 \
      --mode recency --max-usd 1.00 --price-table analysis/price_table.json --out analysis/hazard_probe_<stamp>.jsonl

State index j means trace rows [0, j) are the history, so the run must have made exactly
one tool call per model call; check_alignment() verifies that prompt j's last tool result
is the result of trace row j-1 and the CLI refuses a batched run without --allow-misaligned.

--dry-run prints, per (state, k), the rebuilt prompt size (chars and chars/4) and the
total estimated USD for n samples, writes analysis/hazard_probe_dryrun_<stamp>.json
and makes no call (the model client is never constructed and .env is never read).
Live mode writes one JSON line per sample as it goes (resumable: existing rows in
--out are skipped) and a summary JSON next to it. It stops cleanly before usd_cum
would exceed --max-usd and on any transport error (recorded as a transport row,
never as a label).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.tokens import estimate_messages  # noqa: E402
from harness.tools import TOOL_SCHEMAS, Toolbelt  # noqa: E402

_HDR = re.compile(r"^(\S+) lines (\d+)-(\d+) of (\d+)")

LABELS = ("ACT", "READ-UNREAD", "REREAD-IN-WINDOW", "REREAD-OUT-OF-WINDOW", "TEXT", "OTHER")
LOOP_LABEL = "REREAD-OUT-OF-WINDOW"
ACT_TOOLS = {"write_file", "edit_file", "finish"}
MODES = ("recency", "earliest", "random")
KEEP_ACTIONS = ("trailing", "none", "all")
DEFAULT_PRICE_ROW = "codestral-latest"
DEFAULT_COMPLETION_EST = 64  # tokens per sampled call when the run has no completion ledger


# ----------------------------------------------------------------------------- helpers


def norm_path(p: Any) -> str:
    s = str(p or "").replace("\\", "/").strip()
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/")


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def parse_ks(raw: str) -> list[int | str]:
    out: list[int | str] = []
    for tok in str(raw).split(","):
        tok = tok.strip().lower()
        if not tok:
            continue
        if tok == "all":
            out.append("all")
        else:
            v = int(tok)
            if v < 1:
                raise ValueError(f"k must be >= 1 or 'all', got {tok}")
            out.append(v)
    if not out:
        raise ValueError("empty --k")
    return out


def k_label(k: int | str) -> str:
    return "all" if k == "all" else str(int(k))


def parse_states(raw: str | None, prompts: list[dict]) -> list[int]:
    if raw is None or not str(raw).strip():
        return default_states(prompts)
    out = []
    for tok in str(raw).split(","):
        tok = tok.strip()
        if tok:
            j = int(tok)
            if j < 0 or j >= len(prompts):
                raise ValueError(f"state {j} out of range (0..{len(prompts) - 1})")
            out.append(j)
    return out


# ----------------------------------------------------------------------------- run loading


def load_run(run_dir: Path) -> tuple[list[dict], list[dict]]:
    ws = run_dir / "workspace"
    prompts = [json.loads(l) for l in (ws / ".prompts.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    trace = [json.loads(l) for l in (ws / ".trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return prompts, trace


def default_states(prompts: list[dict]) -> list[int]:
    """Every prompt whose last message is a tool result."""
    out = []
    for j, p in enumerate(prompts):
        ms = p.get("messages") or []
        if ms and ms[-1].get("role") == "tool":
            out.append(j)
    return out


def read_order(trace: list[dict], j: int) -> list[tuple[str, int, int]]:
    """Successful read_file rows among trace rows [0, j) as (path, offset, limit).

    Prompt j's last message is the result of trace row j-1, so rows [0, j) are the
    actions already taken when the model saw prompt j.
    """
    seq = []
    for r in trace[:j]:
        if r.get("tool") == "read_file" and isinstance(r.get("args"), dict) and int(r.get("exit") or 0) == 0:
            a = r["args"]
            seq.append((norm_path(a.get("path")), int(a.get("offset") or 1), int(a.get("limit") or 200)))
    return seq


def recorded_raw_pages(prompt: dict) -> list[str]:
    out = []
    for m in prompt.get("messages") or []:
        if m.get("role") == "tool":
            mm = _HDR.match(str(m.get("content", "")))
            if mm:
                out.append(norm_path(mm.group(1)))
    return out


def state_tag(prompts: list[dict], trace: list[dict], j: int) -> dict[str, Any]:
    p = prompts[j]
    ms = p.get("messages") or []
    last = ms[-1] if ms else {}
    row = trace[j - 1] if 0 < j <= len(trace) else {}
    head = str(last.get("content", ""))[:60].replace("\n", " ")
    return {
        "state": j,
        "step": p.get("step"),
        "n_messages": len(ms),
        "last_role": last.get("role"),
        "last_tool": row.get("tool"),
        "last_hint": row.get("hint"),
        "last_result_head": head,
        "pages_read": len(read_order(trace, j)),
        "raw_recorded": recorded_raw_pages(p),
        "pt_recorded": row.get("pt") if j < len(trace) else None,
    }


def check_alignment(prompts: list[dict], trace: list[dict]) -> dict[str, Any]:
    """Does prompt j's last tool result come from trace row j-1?

    Every state index in this probe means 'the model call that saw prompt j', and the
    history before it is taken to be trace rows [0, j). That holds only when the run
    made exactly one tool call per model call. A run that batches parallel tool calls
    (T30C/T31 C7 runs read all eight clue pages in one turn) has more trace rows than
    prompts and the mapping is wrong by the batch size, so the rebuilt window would be
    drawn from the wrong pages. Reported in the meta and enforced by the CLI.
    """
    mismatches: list[dict[str, Any]] = []
    checked = 0
    for j, p in enumerate(prompts):
        ms = p.get("messages") or []
        if not ms or ms[-1].get("role") != "tool":
            continue
        if not 0 < j <= len(trace):
            mismatches.append({"state": j, "reason": "no trace row j-1"})
            continue
        checked += 1
        row = trace[j - 1]
        tool = str(row.get("tool") or "")
        args = row.get("args") if isinstance(row.get("args"), dict) else {}
        content = str(ms[-1].get("content", ""))
        if tool == "read_file":
            mm = _HDR.match(content)
            ok = bool(mm) and norm_path(mm.group(1)) == norm_path(args.get("path"))
        elif tool == "write_file":
            ok = content.startswith("wrote ") and norm_path(args.get("path")) in norm_path(content)
        else:
            ok = True  # list_dir / grep / shell results carry no path header to check
        if not ok:
            mismatches.append({"state": j, "trace_row": j - 1, "trace_tool": tool, "trace_path": norm_path(args.get("path")), "prompt_result_head": content[:60].replace("\n", " ")})
    return {
        "n_prompts": len(prompts),
        "n_trace_rows": len(trace),
        "checked": checked,
        # more trace rows than prompts means at least one model call produced several
        # tool rows (a batched turn), even when no checked state happens to mismatch
        "aligned": len(mismatches) == 0 and len(trace) <= len(prompts),
        "one_row_per_prompt": len(prompts) == len(trace),
        "mismatches": mismatches,
    }


# ----------------------------------------------------------------------------- window and rebuild


def window_indices(n_pages: int, k: int | str, mode: str, seed: int) -> list[int]:
    """Indices (into the read order) of the pages kept raw, in read order."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if k == "all" or int(k) >= n_pages:
        return list(range(n_pages))
    k = int(k)
    if mode == "recency":
        return list(range(n_pages - k, n_pages))
    if mode == "earliest":
        return list(range(k))
    return sorted(random.Random(seed).sample(range(n_pages), k))


def _tool_pairs(messages: list[dict]) -> list[tuple[dict, dict]]:
    """(assistant tool-call message, tool result message) pairs of a recorded prompt."""
    pairs = []
    for i in range(len(messages) - 1):
        a, t = messages[i], messages[i + 1]
        if a.get("role") == "assistant" and a.get("tool_calls") and t.get("role") == "tool":
            pairs.append((a, t))
    return pairs


def _pair_call(pair: tuple[dict, dict]) -> tuple[str, dict]:
    fn = (pair[0].get("tool_calls") or [{}])[0].get("function") or {}
    try:
        args = json.loads(fn.get("arguments") or "{}")
    except Exception:  # noqa: BLE001
        args = {}
    return str(fn.get("name") or ""), args if isinstance(args, dict) else {}


def action_messages(prompt: dict, trace: list[dict], j: int, keep: str) -> tuple[list[tuple[int, dict, dict]], list[str]]:
    """Non-read tool steps of rows [0, j) to keep, as (row index, assistant, tool) triples.

    trailing: only the steps after the last read_file row (the write_file of a post-write
    state), taken verbatim from the tail of the recorded prompt j.
    all: every non-read step, matched to the recorded prompt by (tool, args); a write_file
    whose result was evicted is synthesised as the harness renders it; others are skipped.
    none: nothing (reads only, the literal divergence_probe rebuild).
    Returns the triples and a list of notes about anything that could not be matched.
    """
    notes: list[str] = []
    if keep == "none":
        return [], notes
    rows = trace[:j]
    last_read = max((i for i, r in enumerate(rows) if r.get("tool") == "read_file"), default=-1)
    wanted = [i for i, r in enumerate(rows) if r.get("tool") != "read_file" and (keep == "all" or i > last_read)]
    if not wanted:
        return [], notes
    pairs = _tool_pairs(prompt.get("messages") or [])
    used: set[int] = set()
    out: list[tuple[int, dict, dict]] = []
    if keep == "trailing":
        m = len(wanted)
        tail = pairs[-m:] if m <= len(pairs) else []
        ok = len(tail) == m and all(_pair_call(pr)[0] == rows[i].get("tool") for pr, i in zip(tail, wanted))
        if ok:
            for pr, i in zip(tail, wanted):
                out.append((i, copy.deepcopy(pr[0]), copy.deepcopy(pr[1])))
        else:
            notes.append(f"state {j}: trailing actions {[rows[i].get('tool') for i in wanted]} not found at the tail of the recorded prompt; dropped")
        return out, notes
    for i in wanted:
        r = rows[i]
        want_name = str(r.get("tool") or "")
        want_args = r.get("args") if isinstance(r.get("args"), dict) else {}
        hit = None
        for pi, pr in enumerate(pairs):
            if pi in used:
                continue
            name, args = _pair_call(pr)
            if name == want_name and args == want_args:
                hit = pi
                break
        if hit is not None:
            used.add(hit)
            out.append((i, copy.deepcopy(pairs[hit][0]), copy.deepcopy(pairs[hit][1])))
        elif want_name == "write_file":
            cid = f"probeact{i:02d}"
            content = str(want_args.get("content") or "")
            out.append(
                (
                    i,
                    {"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": "write_file", "arguments": json.dumps(want_args)}}]},
                    {"role": "tool", "tool_call_id": cid, "content": f"wrote {want_args.get('path')} ({len(content)} chars)"},
                )
            )
        else:
            notes.append(f"state {j}: {want_name} row {i} has no recorded result in prompt {j}; skipped")
    return out, notes


def strip_diary(slots_text: str) -> str:
    """Cut the policy's RUNNING_SUMMARY / MASK_DIARY tail off a recorded slots block."""
    cut = len(slots_text)
    for marker in ("\nRUNNING_SUMMARY:", "\nMASK_DIARY"):
        i = slots_text.find(marker)
        if i >= 0:
            cut = min(cut, i)
    return slots_text[:cut].rstrip() + "\n"


def rebuild(
    base: list[dict],
    seq: list[tuple[str, int, int]],
    idx: list[int],
    tb: Toolbelt,
    actions: list[tuple[int, dict, dict]] | None = None,
    read_rows: list[int] | None = None,
    diary: str = "recorded",
) -> list[dict]:
    """system, task, slots (as recorded) + the selected pages raw (re-read from the
    workspace) + the kept non-read steps, all in trace order; every other page absent."""
    head = copy.deepcopy(base[:3])
    if diary == "strip" and len(head) >= 3 and isinstance(head[2].get("content"), str):
        head[2]["content"] = strip_diary(head[2]["content"])
    keep = set(idx)
    items: list[tuple[int, list[dict]]] = []
    for i, (path, off, lim) in enumerate(seq):
        if i not in keep:
            continue
        cid = f"probe{i:02d}xx"
        pair = [
            {"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": path, "offset": off, "limit": lim})}}]},
            {"role": "tool", "tool_call_id": cid, "content": tb.read_file(path, off, lim)},
        ]
        row_i = read_rows[i] if read_rows is not None and i < len(read_rows) else i
        items.append((row_i, pair))
    for row_i, a, t in actions or []:
        items.append((row_i, [a, t]))
    items.sort(key=lambda it: it[0])
    msgs = list(head)
    for _, pair in items:
        msgs.extend(pair)
    return msgs


def read_rows_of(trace: list[dict], j: int) -> list[int]:
    return [i for i, r in enumerate(trace[:j]) if r.get("tool") == "read_file" and isinstance(r.get("args"), dict) and int(r.get("exit") or 0) == 0]


def prompt_chars(messages: list[dict]) -> int:
    total = 0
    for m in messages:
        c = m.get("content") or ""
        if isinstance(c, list):
            c = "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in c)
        total += len(str(c))
        for tc in m.get("tool_calls") or []:
            fn = tc.get("function") if isinstance(tc, dict) else None
            if isinstance(fn, dict):
                total += len(fn.get("arguments") or "") + len(fn.get("name") or "")
    return total


# ----------------------------------------------------------------------------- labelling


def label5(name: str, path: str, read_before: set[str], raw: set[str]) -> str:
    """5-way label of a single tool call against the read order up to the state."""
    if not name:
        return "TEXT"
    if name in ACT_TOOLS:
        return "ACT"
    if name == "read_file":
        p = norm_path(path)
        if p not in read_before:
            return "READ-UNREAD"
        return "REREAD-IN-WINDOW" if p in raw else LOOP_LABEL
    return "OTHER"


def _sanitize(name: str) -> str:
    try:
        from harness.agent import _sanitize_tool_name

        return _sanitize_tool_name(name)
    except Exception:  # noqa: BLE001
        return name


def extract_call(res: Any, shim: bool) -> tuple[str, dict, bool]:
    """(tool name, args, shim_parsed) of a model result; ('' , {}, False) for plain text."""
    calls = getattr(res, "tool_calls", None) or []
    if calls:
        fn = (calls[0].get("function") if isinstance(calls[0], dict) else None) or {}
        name = _sanitize(str(fn.get("name") or ""))
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except Exception:  # noqa: BLE001
            args = {}
        return name, (args if isinstance(args, dict) else {}), False
    content = getattr(res, "content", "") or ""
    if content:
        try:
            from harness.agent import _parse_text_tool, _parse_xml_tool
        except Exception:  # noqa: BLE001
            return "", {}, False
        parsed = _parse_xml_tool(content)
        if parsed is None and shim:
            parsed = _parse_text_tool(content)
        if parsed:
            return parsed[0], dict(parsed[1]), True
    return "", {}, False


def classify(res: Any, read_before: set[str], raw: set[str], shim: bool) -> dict[str, Any]:
    name, args, shim_parsed = extract_call(res, shim)
    path = norm_path(args.get("path")) if isinstance(args, dict) else ""
    return {"label": label5(name, path, read_before, raw), "tool": name, "path": path, "shim_parsed": shim_parsed}


# ----------------------------------------------------------------------------- price


def load_price(price_table: Path | None, row: str) -> dict[str, Any]:
    if price_table is None:
        return {"row": row, "input": 0.0, "output": 0.0, "source": "none"}
    data = json.loads(Path(price_table).read_text(encoding="utf-8"))
    prices = data.get("prices") or {}
    if row not in prices:
        raise SystemExit(f"price row {row!r} not in {price_table} (have {sorted(prices)})")
    p = prices[row]
    return {
        "row": row,
        "input": float(p.get("input") or 0.0),
        "output": float(p.get("output") or 0.0),
        "unit": data.get("unit", "usd_per_1M_tokens"),
        "placeholder": bool(p.get("placeholder", False)),
        "verified_on": p.get("verified_on"),
        "source": str(price_table),
    }


def usd_for(pt: int, ct: int, price: dict[str, Any]) -> float:
    return (pt * price["input"] + ct * price["output"]) / 1e6


def completion_estimate(run_dir: Path) -> tuple[int, str]:
    rj = run_dir / "result.json"
    try:
        d = json.loads(rj.read_text(encoding="utf-8"))
        ct = int(d.get("agent_completion_tokens") or 0)
        steps = int(d.get("steps") or 0)
        if ct > 0 and steps > 0:
            return max(1, round(ct / steps)), f"result.json agent_completion_tokens/steps = {ct}/{steps}"
    except Exception:  # noqa: BLE001
        pass
    return DEFAULT_COMPLETION_EST, "default"


# ----------------------------------------------------------------------------- cells


def build_cell(prompts: list[dict], trace: list[dict], j: int, k: int | str, mode: str, tb: Toolbelt, keep: str, diary: str) -> dict[str, Any]:
    seq = read_order(trace, j)
    rows = read_rows_of(trace, j)
    idx = window_indices(len(seq), k, mode, seed=j)
    actions, notes = action_messages(prompts[j], trace, j, keep)
    msgs = rebuild(prompts[j]["messages"], seq, idx, tb, actions=actions, read_rows=rows, diary=diary)
    raw = [seq[i][0] for i in idx]
    return {
        "state": j,
        "k": k_label(k),
        "k_effective": len(idx),
        "mode": mode,
        "messages": msgs,
        "read_before": [s[0] for s in seq],
        "raw_pages": raw,
        "kept_actions": [trace[i].get("tool") for i, _, _ in actions],
        "notes": notes,
        "chars": prompt_chars(msgs),
        "est_tokens": estimate_messages(msgs),
    }


def calibration_ratio(prompts: list[dict], trace: list[dict], j: int) -> float | None:
    """chars per API token of the recorded prompt j (trace row j carries its prompt_tokens)."""
    if j >= len(trace):
        return None
    pt = int(trace[j].get("pt") or 0)
    if pt <= 0:
        return None
    return prompt_chars(prompts[j]["messages"]) / pt


# ----------------------------------------------------------------------------- driver


def load_done(out_path: Path) -> tuple[set[tuple[int, str, str, int]], float, dict[str, int]]:
    done: set[tuple[int, str, str, int]] = set()
    usd = 0.0
    ledger = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    if not out_path.exists():
        return done, usd, ledger
    for line in out_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if "label" in r:
            done.add((int(r["state"]), str(r["k"]), str(r["mode"]), int(r["sample"])))
            ledger["calls"] += 1
            ledger["prompt_tokens"] += int(r.get("prompt_tokens") or 0)
            ledger["completion_tokens"] += int(r.get("completion_tokens") or 0)
        if r.get("usd_cum") is not None:
            usd = max(usd, float(r["usd_cum"]))
    return done, usd, ledger


def summarise(rows: list[dict], cells: list[dict], meta: dict[str, Any]) -> dict[str, Any]:
    cell_out = []
    pooled: dict[str, dict[str, int]] = {}
    for c in cells:
        key = (c["state"], c["k"], c["mode"])
        mine = [r for r in rows if "label" in r and (int(r["state"]), str(r["k"]), str(r["mode"])) == key]
        counts = {lab: sum(1 for r in mine if r["label"] == lab) for lab in LABELS}
        n = len(mine)
        pts = [int(r.get("prompt_tokens") or 0) for r in mine]
        cell_out.append(
            {
                "state": c["state"],
                "k": c["k"],
                "k_effective": c["k_effective"],
                "mode": c["mode"],
                "n": n,
                "counts": counts,
                "h": (counts[LOOP_LABEL] / n) if n else None,
                "read_before": c["read_before"],
                "raw_pages": c["raw_pages"],
                "kept_actions": c["kept_actions"],
                "notes": c["notes"],
                "chars": c["chars"],
                "est_tokens": c["est_tokens"],
                "prompt_tokens_max": max(pts) if pts else 0,
                "prompt_tokens_sum": sum(pts),
                "paths": sorted({r.get("path") for r in mine if r.get("path")}),
            }
        )
        p = pooled.setdefault(c["k"], {"loop": 0, "n": 0})
        p["loop"] += counts[LOOP_LABEL]
        p["n"] += n
    pooled_out = {k: {"loop": v["loop"], "n": v["n"], "h": (v["loop"] / v["n"]) if v["n"] else None} for k, v in pooled.items()}
    labelled = [r for r in rows if "label" in r]
    transport = [r for r in rows if "transport" in r]
    ledger = {
        "calls": len(labelled),
        "prompt_tokens": sum(int(r.get("prompt_tokens") or 0) for r in labelled),
        "completion_tokens": sum(int(r.get("completion_tokens") or 0) for r in labelled),
        "usd": max((float(r["usd_cum"]) for r in rows if r.get("usd_cum") is not None), default=0.0),
    }
    out = dict(meta)
    out.update({"cells": cell_out, "pooled": pooled_out, "ledger": ledger, "transport_rows": transport, "labels": list(LABELS), "loop_label": LOOP_LABEL})
    return out


def run_probe(
    run_dir: Path,
    states: list[int],
    ks: list[int | str],
    n: int,
    mode: str = "recency",
    temperature: float = 0.7,
    max_usd: float = 1.0,
    price: dict[str, Any] | None = None,
    out_path: Path | None = None,
    client: Any = None,
    dry_run: bool = False,
    keep_actions: str = "trailing",
    diary: str = "recorded",
    shim: bool = True,
    completion_est: int | None = None,
    log=print,
) -> dict[str, Any]:
    """Build every (state, k) cell; in live mode sample n times each through `client`.

    `client` must expose .complete(messages, tools) -> object with .tool_calls, .content,
    .prompt_tokens, .completion_tokens, and .temperature / .model attributes. In dry-run
    mode it is never touched.
    """
    run_dir = Path(run_dir)
    price = price or {"row": "none", "input": 0.0, "output": 0.0}
    prompts, trace = load_run(run_dir)
    tb = Toolbelt(run_dir / "workspace")
    if completion_est is None:
        completion_est, comp_src = completion_estimate(run_dir)
    else:
        comp_src = "argument"
    cells: list[dict[str, Any]] = []
    for j in states:
        for k in ks:
            cells.append(build_cell(prompts, trace, j, k, mode, tb, keep_actions, diary))
    tags = {str(j): state_tag(prompts, trace, j) for j in states}
    meta: dict[str, Any] = {
        "run_dir": run_dir.name,
        "states": states,
        "ks": [k_label(k) for k in ks],
        "n": n,
        "mode": mode,
        "temperature": temperature,
        "keep_actions": keep_actions,
        "diary": diary,
        "shim": shim,
        "price": price,
        "completion_est": completion_est,
        "completion_est_source": comp_src,
        "max_usd": max_usd,
        "state_tags": tags,
        "n_prompts": len(prompts),
        "n_trace_rows": len(trace),
        "alignment": check_alignment(prompts, trace),
    }
    # ---- dry run: sizes and estimated cost only
    est_cells = []
    total_usd = 0.0
    for c in cells:
        ratio = calibration_ratio(prompts, trace, c["state"])
        usd_cell = n * usd_for(c["est_tokens"], completion_est, price)
        total_usd += usd_cell
        est_cells.append(
            {
                "state": c["state"],
                "k": c["k"],
                "k_effective": c["k_effective"],
                "mode": c["mode"],
                "n_messages": len(c["messages"]),
                "chars": c["chars"],
                "est_tokens": c["est_tokens"],
                "calibrated_tokens": (round(c["chars"] / ratio) if ratio else None),
                "chars_per_token_recorded": (round(ratio, 3) if ratio else None),
                "raw_pages": c["raw_pages"],
                "kept_actions": c["kept_actions"],
                "usd_est_n": usd_cell,
                "notes": c["notes"],
            }
        )
    meta["dry_run_cells"] = est_cells
    meta["dry_run_usd_total"] = total_usd
    meta["dry_run_calls_total"] = n * len(cells)
    if dry_run:
        log(f"dry-run {run_dir.name}: {len(states)} states x {len(ks)} k x n={n} = {n * len(cells)} calls; price row {price.get('row')} in={price['input']} out={price['output']} per 1M; completion est {completion_est} ({comp_src})")
        log("state  k    keff  msgs   chars  chars/4  calib  raw_pages")
        for e in est_cells:
            log(f"{e['state']:5d}  {e['k']:>4s} {e['k_effective']:4d} {e['n_messages']:5d} {e['chars']:8d} {e['est_tokens']:8d} {str(e['calibrated_tokens'] or '-'):>6s}  {','.join(e['raw_pages'])}")
        per_k: dict[str, dict[str, float]] = {}
        for e in est_cells:
            d = per_k.setdefault(e["k"], {"chars": 0, "est": 0, "usd": 0.0, "cells": 0})
            d["chars"] += e["chars"]
            d["est"] += e["est_tokens"]
            d["usd"] += e["usd_est_n"]
            d["cells"] += 1
        for k, d in per_k.items():
            log(f"k={k:>4s}: mean chars {d['chars'] / d['cells']:.0f}, mean chars/4 {d['est'] / d['cells']:.0f}, est usd for n={n}: {d['usd']:.4f}")
        meta["dry_run_per_k"] = {k: {"mean_chars": d["chars"] / d["cells"], "mean_est_tokens": d["est"] / d["cells"], "usd": d["usd"], "cells": d["cells"]} for k, d in per_k.items()}
        log(f"TOTAL estimated USD for {n * len(cells)} calls: {total_usd:.4f} (max-usd {max_usd}); no call made")
        meta["dry_run"] = True
        return meta
    # ---- live
    if client is None:
        raise ValueError("live mode needs a client")
    if out_path is None:
        raise ValueError("live mode needs --out")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done, usd_cum, _ = load_done(out_path)
    try:
        client.temperature = temperature
    except Exception:  # noqa: BLE001
        pass
    meta["model"] = str(getattr(client, "model", "") or "")
    meta["resumed_rows"] = len(done)
    stopped = {"reason": "complete", "detail": ""}
    rows: list[dict] = []
    if out_path.exists():
        rows = [json.loads(l) for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    log(f"model {meta['model']} T={temperature} | {run_dir.name} | {len(cells)} cells x n={n} | resumed {len(done)} rows, usd_cum {usd_cum:.4f} | max-usd {max_usd}")
    halt = False
    with out_path.open("a", encoding="utf-8") as fh:
        for c in cells:
            if halt:
                break
            read_before = set(c["read_before"])
            raw = set(c["raw_pages"])
            for s in range(n):
                key = (c["state"], c["k"], c["mode"], s)
                if key in done:
                    continue
                est_next = usd_for(c["est_tokens"], completion_est, price)
                if usd_cum + est_next > max_usd:
                    stopped = {"reason": "max_usd", "detail": f"usd_cum {usd_cum:.4f} + est {est_next:.4f} > {max_usd} before state {c['state']} k={c['k']} sample {s}"}
                    halt = True
                    break
                t0 = time.time()
                try:
                    res = client.complete(c["messages"], tools=TOOL_SCHEMAS)
                except Exception as exc:  # noqa: BLE001 — transport, never a label
                    row = {"transport": f"{type(exc).__name__}: {str(exc)[:300]}", "state": c["state"], "k": c["k"], "mode": c["mode"], "sample": s, "usd_cum": usd_cum, "ts": utc_stamp()}
                    fh.write(json.dumps(row) + "\n")
                    fh.flush()
                    rows.append(row)
                    stopped = {"reason": "transport", "detail": row["transport"]}
                    halt = True
                    break
                pt = int(getattr(res, "prompt_tokens", 0) or 0)
                ct = int(getattr(res, "completion_tokens", 0) or 0)
                cost = usd_for(pt, ct, price)
                usd_cum += cost
                lab = classify(res, read_before, raw, shim)
                row = {
                    "state": c["state"],
                    "k": c["k"],
                    "mode": c["mode"],
                    "sample": s,
                    "label": lab["label"],
                    "tool": lab["tool"],
                    "path": lab["path"],
                    "shim_parsed": lab["shim_parsed"],
                    "prompt_tokens": pt,
                    "completion_tokens": ct,
                    "usd_call": cost,
                    "usd_cum": usd_cum,
                    "wall_s": round(time.time() - t0, 2),
                    "ts": utc_stamp(),
                }
                if lab["label"] == "TEXT":
                    row["content_head"] = str(getattr(res, "content", "") or "")[:160]
                fh.write(json.dumps(row) + "\n")
                fh.flush()
                rows.append(row)
                done.add(key)
                log(f"  state {c['state']:2d} k={c['k']:>3s} s{s:02d}: {lab['label']:22s} {lab['path']:24s} pt={pt} ct={ct} usd_cum={usd_cum:.4f}")
                if usd_cum > max_usd:
                    stopped = {"reason": "max_usd", "detail": f"usd_cum {usd_cum:.4f} > {max_usd} after state {c['state']} k={c['k']} sample {s}"}
                    halt = True
                    break
    meta["stopped"] = stopped
    meta["out_jsonl"] = str(out_path)
    summary = summarise(rows, cells, meta)
    summary_path = out_path.with_suffix(".json")
    summary_path.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    summary["summary_path"] = str(summary_path)
    log(f"stopped: {stopped['reason']} {stopped['detail']}")
    for k, v in summary["pooled"].items():
        log(f"pooled h({k}) = {v['loop']}/{v['n']}" + (f" = {v['h']:.3f}" if v["h"] is not None else ""))
    log(f"ledger: {summary['ledger']}")
    log(f"wrote {summary_path}")
    return summary


# ----------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir")
    ap.add_argument("--states", default=None, help="comma list of prompt indices; default = every prompt whose last message is a tool result")
    ap.add_argument("--k", default="1,2,4,all", help="comma list of window sizes in pages, 'all' keeps every page")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--mode", choices=MODES, default="recency")
    ap.add_argument("--max-usd", type=float, default=1.00)
    ap.add_argument("--price-table", default=str(ROOT / "analysis" / "price_table.json"))
    ap.add_argument("--price-row", default=DEFAULT_PRICE_ROW)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list-states", action="store_true", help="print the state table (index, step, last tool, pages read, raw pages) and exit")
    ap.add_argument("--out", default=None, help="jsonl path; default analysis/hazard_probe_<stamp>.jsonl; existing rows are skipped (resumable)")
    ap.add_argument("--keep-actions", choices=KEEP_ACTIONS, default="trailing")
    ap.add_argument("--diary", choices=("recorded", "strip"), default="recorded", help="recorded = copy the slots block verbatim (as divergence_probe); strip = cut its RUNNING_SUMMARY/MASK_DIARY tail")
    ap.add_argument("--no-shim", action="store_true", help="do not parse text tool calls (Codestral needs the shim)")
    ap.add_argument("--completion-est", type=int, default=None, help="completion tokens per call for the estimate; default from result.json")
    ap.add_argument("--allow-misaligned", action="store_true", help="proceed although prompt j's last tool result does not come from trace row j-1 (batched tool calls); the windows are then drawn from the wrong pages")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    run_dir = Path(args.run_dir)
    if not run_dir.is_absolute() and not run_dir.exists():
        run_dir = ROOT / run_dir
    prompts, trace = load_run(run_dir)
    align = check_alignment(prompts, trace)
    if args.list_states:
        print(f"{run_dir.name}: {len(prompts)} prompts, {len(trace)} trace rows | aligned {align['aligned']} ({len(align['mismatches'])} mismatches of {align['checked']} checked)")
        print("state step nmsg last_tool   last_hint             pages_read raw_recorded")
        for j in range(len(prompts)):
            t = state_tag(prompts, trace, j)
            print(f"{j:5d} {str(t['step']):>4s} {t['n_messages']:4d} {str(t['last_tool']):<11s} {str(t['last_hint']):<21s} {t['pages_read']:10d} {','.join(t['raw_recorded'])}")
        return 0
    if not align["aligned"] and not args.allow_misaligned:
        print(f"MISALIGNED: {run_dir.name} has {align['n_prompts']} prompts and {align['n_trace_rows']} trace rows; {len(align['mismatches'])} of {align['checked']} checked states do not match trace row j-1.")
        for m in align["mismatches"][:5]:
            print(f"  state {m.get('state')}: trace row {m.get('trace_row')} is {m.get('trace_tool')} {m.get('trace_path')} but the prompt's last result is {m.get('prompt_result_head')!r}")
        print("This run batches tool calls, so read_order(trace, j) is not the history of prompt j. Pass --allow-misaligned to override.")
        return 2
    states = parse_states(args.states, prompts)
    ks = parse_ks(args.k)
    price = load_price(Path(args.price_table) if args.price_table else None, args.price_row)
    stamp = utc_stamp()
    if args.dry_run:
        meta = run_probe(run_dir, states, ks, args.n, mode=args.mode, temperature=args.temperature, max_usd=args.max_usd, price=price, dry_run=True, keep_actions=args.keep_actions, diary=args.diary, shim=not args.no_shim, completion_est=args.completion_est)
        out = ROOT / "analysis" / f"hazard_probe_dryrun_{stamp}.json"
        out.write_text(json.dumps(meta, indent=1), encoding="utf-8")
        print("wrote", out)
        return 0
    from harness.env import load_config, load_dotenv  # noqa: E402  (live only: keys are read here, never printed)
    from harness.llm import LLMClient  # noqa: E402

    load_dotenv()
    client = LLMClient.from_config(load_config())
    out_path = Path(args.out) if args.out else ROOT / "analysis" / f"hazard_probe_{stamp}.jsonl"
    run_probe(run_dir, states, ks, args.n, mode=args.mode, temperature=args.temperature, max_usd=args.max_usd, price=price, out_path=out_path, client=client, keep_actions=args.keep_actions, diary=args.diary, shim=not args.no_shim, completion_est=args.completion_est)
    return 0


if __name__ == "__main__":
    sys.exit(main())
