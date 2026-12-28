"""ACON nq_multi_8 grounding audit over recorded ACONNQ runs ($0, offline, deterministic).

PREREG_B section 3.5 asks every per-item record to carry `gold_in_obs[8]`, `gold_in_corpus[8]`,
`grounded_correct[8]`, `reads_per_q`, `rereads`, `evidence_reads`; PREREG_D P8 asks how many
compacted item passes had fewer than 8 evidence reads. This module computes those fields for every
run directory `trajectories/ACONNQ_<acon_id>_<cond>_<backend>_<stamp>/` from what the run left on
disk, without any model call:

  correct[q]         ACON's `exact_match` (eval_utils) on the run's final answers.json, exactly as
                     eval/acon_nq.py::score_answers reads it (pred = answers["Qn"] or answers["qn"] or "").
  gold_in_corpus[q]  some gold alias, ACON-normalised, occurs as a whole-word run in the ACON-normalised
                     text of workspace/corpus/qNN.md (the extractive ceiling for that question).
                     `gold_in_corpus_loose` is the same test as a bare substring.
  gold_in_obs[q]     the same alias test on the text the agent actually observed: every successful
                     read_file / grep call in workspace/.trace.jsonl is re-executed with its recorded
                     offset/limit (or the default page 1/200 for pre-2026-09 rows that carry only `hint`)
                     against the preserved workspace via harness.tools.Toolbelt, the way
                     bench/metrics/hop_coverage.py re-executes reads. Only item files count as
                     observations (questions.md, corpus/*.md): reads of the agent's own notes/answers
                     and of gold.json are not evidence (gold.json reads are flagged: `gold_file_read`).
  grounded_correct[q] = correct AND gold_in_obs;  ungrounded_correct[q] = correct AND NOT gold_in_obs.
  reads[q] / rereads[q]   successful read_file calls on corpus/qNN.md, and repeats of the same
                     (path, offset) beyond the first.
  Per run: evidence_reads (sum of reads[q]), reads_per_q (= evidence_reads / 8), rereads (repeats of any
  (path, offset)), n_reads (all successful read_file), peak_tokens / total_tokens from result.json.

Runs are grouped by (model, condition), model from result.json (falling back to the analysis/acon_nq_*.json
row that names the run). Runs without a trace or without a result.json are listed with a status and are
NOT in the aggregates. Nothing under trajectories/ or tasks/ is modified; the workspace is only read.

Usage:
  python -m bench.metrics.acon_grounding                      # every trajectories/ACONNQ_* run
  python -m bench.metrics.acon_grounding "trajectories/ACONNQ_*_C7_*" --out x.json --md x.md
  -> analysis/acon_grounding_<stamp>.json and analysis/ACON_GROUNDING_<stamp>.md
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import re
import string
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.metrics.hop_coverage import norm_path, read_trace  # noqa: E402

# Same locations as eval/acon_nq.py (the acon checkout is read, never modified).
ACON_TEST = Path(r"C:\Users\tmswa\Projects\acon\experiments\smolagents\data\nq_multi_8\test.jsonl")
try:
    ACON_EVAL = ACON_TEST.parents[2]
except IndexError:  # Windows path is not parseable as a multi-part path on Linux
    ACON_EVAL = Path(__file__).resolve().parent
N_Q = 8
RUN_RE = re.compile(r"^ACONNQ_(?P<acon_id>nq_multi8_test_\d+)_(?P<cond>[A-Za-z0-9]+)_(?P<backend>[a-z]+)_(?P<stamp>\d{8}T\d{6}Z)$")
_HDR = re.compile(r"lines (\d+)-(\d+) of (\d+)")


# ------------------------------------------------------------------ ACON scorer (import, else verbatim copy)
def _normalize_answer_copy(s: str) -> str:
    """Verbatim copy of acon/experiments/smolagents/eval_utils.py::_normalize_answer (fallback only)."""

    def lower(text: str) -> str:
        return text.lower()

    def remove_punc(text: str) -> str:
        return text.translate(str.maketrans("", "", string.punctuation))

    def remove_articles(text: str) -> str:
        return re.sub(r"\b(a|an|the)\b", " ", text)

    def white_space_fix(text: str) -> str:
        return " ".join(text.split())

    return white_space_fix(remove_articles(remove_punc(lower(s))))


def _exact_match_copy(pred: Any, gold: Any) -> bool:
    def norm_one(x: Any) -> str:
        if isinstance(x, (list, tuple)):
            x = x[0] if x else ""
        return _normalize_answer_copy(str(x))

    p = norm_one(pred)
    if isinstance(gold, (list, tuple)):
        return max(p == norm_one(g) for g in gold) if gold else False
    return p == norm_one(gold)


def _f1_score_copy(prediction: str, ground_truth: str) -> float:
    pred_tokens = _normalize_answer_copy(prediction).split()
    gold_tokens = _normalize_answer_copy(ground_truth).split()
    if len(pred_tokens) == 0 and len(gold_tokens) == 0:
        return 1.0
    if len(pred_tokens) == 0 or len(gold_tokens) == 0:
        return 0.0
    common: dict[str, int] = {}
    for t in pred_tokens:
        common[t] = common.get(t, 0) + 1
    overlap = 0
    for t in gold_tokens:
        if common.get(t, 0) > 0:
            overlap += 1
            common[t] -= 1
    if overlap == 0:
        return 0.0
    precision = overlap / len(pred_tokens)
    recall = overlap / len(gold_tokens)
    return 2 * precision * recall / (precision + recall)


def _f1_max_copy(pred: Any, gold: Any) -> float:
    p = str(pred) if pred is not None else ""
    if isinstance(gold, (list, tuple)):
        return max((_f1_score_copy(p, str(g)) for g in gold), default=0.0)
    return _f1_score_copy(p, str(gold))


def load_scorer() -> tuple[Callable[[Any, Any], bool], Callable[[Any, Any], float], Callable[[str], str], str]:
    """(exact_match, f1_max, normalize, source). ACON's eval_utils when the checkout is present, else the copies."""
    if ACON_EVAL.is_dir():
        if str(ACON_EVAL) not in sys.path:
            sys.path.insert(0, str(ACON_EVAL))
        try:
            from eval_utils import _normalize_answer, exact_match, f1_max  # type: ignore  # noqa: WPS433

            return exact_match, f1_max, _normalize_answer, "acon_eval_utils"
        except Exception:  # noqa: BLE001 - fall through to the verbatim copies
            pass
    return _exact_match_copy, _f1_max_copy, _normalize_answer_copy, "copy"


EXACT_MATCH, F1_MAX, NORMALIZE, SCORER_SOURCE = load_scorer()


def normalize(s: str) -> str:
    return NORMALIZE(s or "")


# ------------------------------------------------------------------ items and golds
def split_qs(q: str) -> list[str]:
    """Same split as eval/acon_nq.py::split_qs."""
    return [p.strip() for p in (q or "").split(";") if p.strip()]


def load_items(path: Path = ACON_TEST) -> dict[str, dict[str, Any]]:
    """{acon_id: {"questions": [...8], "golds": [[aliases], ...8]}} from ACON's test.jsonl; {} if absent."""
    if not Path(path).is_file():
        return {}
    out: dict[str, dict[str, Any]] = {}
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            ex = json.loads(line)
            out[str(ex["id"])] = {"questions": split_qs(ex.get("question", ""))[:N_Q],
                                  "golds": list(ex.get("answer") or [])[:N_Q]}
    return out


def _aliases(gold: Any) -> list[str]:
    if isinstance(gold, (list, tuple)):
        return [str(g) for g in gold if str(g).strip()]
    return [str(gold)] if str(gold).strip() else []


def contains_gold(text_norm: str, gold: Any, loose: bool = False) -> bool:
    """Some alias (ACON-normalised) occurs in the ACON-normalised text; whole-word run unless `loose`."""
    if not text_norm:
        return False
    padded = f" {text_norm} "
    for alias in _aliases(gold):
        a = normalize(alias)
        if not a:
            continue
        if (a in text_norm) if loose else (f" {a} " in padded):
            return True
    return False


# ------------------------------------------------------------------ trace -> tool calls
def is_item_file(path: str) -> bool:
    p = norm_path(path)
    return p == "questions.md" or (p.startswith("corpus/") and p.endswith(".md"))


def qfile(i: int) -> str:
    return f"corpus/q{i:02d}.md"


def tool_calls(rows: list[dict]) -> list[dict[str, Any]]:
    """Normalised view of every trace row that is a tool call: read_file / grep / shell / list_dir / other.

    Pre-2026-09 rows carry only {tool, hint, exit}; `hint` is the read_file path (default page assumed,
    args_known False) or the grep path (pattern unknown, so the grep cannot be re-executed).
    """
    out: list[dict[str, Any]] = []
    for i, r in enumerate(rows):
        tool = r.get("tool")
        if tool not in {"read_file", "grep", "shell", "list_dir", "write_file", "edit_file", "finish"}:
            continue
        args = r.get("args") if isinstance(r.get("args"), dict) else None
        call: dict[str, Any] = {"step": i, "tool": tool, "exit": int(r.get("exit", 0) or 0),
                                "args_known": args is not None, "hint": str(r.get("hint") or "")}
        if tool == "read_file":
            path = (args or {}).get("path") or r.get("hint") or ""
            call["path"] = norm_path(path)
            call["offset"] = max(1, int((args or {}).get("offset") or 1))
            call["limit"] = int((args or {}).get("limit") or 200)
        elif tool == "grep":
            call["path"] = norm_path((args or {}).get("path") or r.get("hint") or ".")
            call["pattern"] = (args or {}).get("pattern")
            call["max_matches"] = int((args or {}).get("max_matches") or 80)
        elif tool in {"shell",}:
            call["command"] = (args or {}).get("command") or r.get("hint") or ""
        else:
            call["path"] = norm_path((args or {}).get("path") or r.get("hint") or "")
        out.append(call)
    return out


def _strip_read_output(txt: str) -> str:
    """Drop the `path lines a-b of N` header and the `i|` line-number prefixes of a read_file output."""
    head, _, body = txt.partition("\n")
    if not _HDR.search(head):
        body = txt
    body = body.split("\n...[truncated", 1)[0]
    return "\n".join(re.sub(r"^\d+\|", "", ln) for ln in body.splitlines())


def _grep_item_lines(txt: str) -> str:
    """Keep only grep hits on item files and drop their `rel:i:` prefix."""
    keep = []
    for ln in txt.splitlines():
        m = re.match(r"^([^:\n]+):(\d+):(.*)$", ln)
        if m and is_item_file(m.group(1)):
            keep.append(m.group(3))
    return "\n".join(keep)


def replay_observations(workspace: Path, calls: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Re-execute successful read_file / grep calls on item files; return [{step, tool, path, text}] and counters."""
    counters = {"replayed_reads": 0, "replayed_greps": 0, "unreplayed_greps": 0, "replay_errors": 0,
                "nonitem_reads": 0, "gold_file_reads": 0}
    obs: list[dict[str, Any]] = []
    if not workspace.is_dir():
        return obs, counters
    from harness.tools import Toolbelt  # noqa: WPS433 - re-execution only, sandboxed to the workspace

    tb = Toolbelt(workspace)
    for c in calls:
        if c["exit"] != 0:
            continue
        if c["tool"] == "read_file":
            if not c.get("path"):
                continue
            if not is_item_file(c["path"]):
                counters["nonitem_reads"] += 1
                if Path(c["path"]).name == "gold.json":
                    counters["gold_file_reads"] += 1
                continue
            try:
                txt = tb.read_file(c["path"], c["offset"], c["limit"])
            except Exception:  # noqa: BLE001 - file missing from the preserved workspace
                counters["replay_errors"] += 1
                continue
            counters["replayed_reads"] += 1
            obs.append({"step": c["step"], "tool": "read_file", "path": c["path"], "text": _strip_read_output(txt)})
        elif c["tool"] == "grep":
            if not c.get("pattern"):
                counters["unreplayed_greps"] += 1
                continue
            try:
                txt = tb.grep(c["pattern"], c.get("path") or ".", c.get("max_matches") or 80)
            except Exception:  # noqa: BLE001
                counters["replay_errors"] += 1
                continue
            counters["replayed_greps"] += 1
            obs.append({"step": c["step"], "tool": "grep", "path": c.get("path") or ".", "text": _grep_item_lines(txt)})
    return obs, counters


# ------------------------------------------------------------------ per-run audit
def parse_run_name(name: str) -> dict[str, str] | None:
    m = RUN_RE.match(name)
    return m.groupdict() if m else None


def load_answers(workspace: Path) -> tuple[dict[str, Any], str]:
    """answers.json as score_answers reads it: missing/invalid -> {} (every question scores 0)."""
    fp = workspace / "answers.json"
    if not fp.is_file():
        return {}, "missing"
    try:
        pred = json.loads(fp.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}, "invalid_json"
    if not isinstance(pred, dict):
        return {}, "not_object"
    return pred, "ok"


def _load_json(fp: Path) -> Any:
    try:
        return json.loads(fp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _questions_from_md(workspace: Path) -> list[str]:
    fp = workspace / "questions.md"
    if not fp.is_file():
        return []
    qs: dict[int, str] = {}
    for ln in fp.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^- Q(\d+): (.*)$", ln.strip())
        if m:
            qs[int(m.group(1))] = m.group(2).strip()
    return [qs.get(i, "") for i in range(1, N_Q + 1)]


def audit_run(run_dir: Path, items: dict[str, dict[str, Any]] | None = None,
              source_map: dict[str, list[dict[str, Any]]] | None = None) -> dict[str, Any]:
    run_dir = Path(run_dir)
    ws = run_dir / "workspace"
    meta = parse_run_name(run_dir.name) or {}
    result = _load_json(run_dir / "result.json") if (run_dir / "result.json").is_file() else None
    result = result if isinstance(result, dict) else None
    rows = read_trace(run_dir)
    calls = tool_calls(rows)
    acon_id = str((result or {}).get("acon_id") or meta.get("acon_id") or "")
    cond = str((result or {}).get("condition") or meta.get("cond") or "?")
    src_rows = (source_map or {}).get(run_dir.name, [])
    model = (result or {}).get("model") or next((r.get("model") for r in src_rows if r.get("model")), None) or "unknown"

    # golds: ACON test.jsonl first, then the run's own gold.json copies
    item = (items or {}).get(acon_id)
    golds: list[Any] = list(item["golds"]) if item else []
    gold_source = "test.jsonl" if item else "none"
    own_gold = None
    for gp in (run_dir / "gold.json", ws / "gold.json"):
        if gp.is_file():
            own_gold = _load_json(gp)
            break
    if not golds and isinstance(own_gold, list):
        golds, gold_source = list(own_gold)[:N_Q], "run_gold.json"
    gold_mismatch = bool(item and isinstance(own_gold, list) and list(own_gold)[:N_Q] != golds)
    questions = list(item["questions"]) if item else _questions_from_md(ws)

    has_corpus = ws.is_dir() and any((ws / qfile(i)).is_file() for i in range(1, N_Q + 1))
    if not has_corpus and not rows and result is None:
        status = "empty"
    elif result is None:
        status = "no_result"
    elif not rows:
        status = "no_trace"
    elif not golds:
        status = "no_gold"
    else:
        status = "ok"

    preds, answers_status = load_answers(ws) if ws.is_dir() else ({}, "missing")
    obs, counters = replay_observations(ws, calls)
    obs_all_norm = normalize("\n".join(o["text"] for o in obs))
    obs_by_path: dict[str, list[str]] = collections.defaultdict(list)
    for o in obs:
        if o["tool"] == "read_file":
            obs_by_path[o["path"]].append(o["text"])

    reads_ok = [c for c in calls if c["tool"] == "read_file" and c["exit"] == 0 and c.get("path")]
    pair_counts = collections.Counter((c["path"], c["offset"]) for c in reads_ok)

    per_q: list[dict[str, Any]] = []
    for i in range(1, N_Q + 1):
        gold = golds[i - 1] if i - 1 < len(golds) else []
        p = str(preds.get(f"Q{i}") or preds.get(f"q{i}") or "")
        correct = bool(EXACT_MATCH(p, gold)) if _aliases(gold) else False
        f1 = float(F1_MAX(p, gold)) if _aliases(gold) else 0.0
        qf = qfile(i)
        corpus_txt = (ws / qf).read_text(encoding="utf-8", errors="replace") if (ws / qf).is_file() else ""
        corpus_norm = normalize(corpus_txt)
        gic = contains_gold(corpus_norm, gold)
        gic_loose = contains_gold(corpus_norm, gold, loose=True)
        own_norm = normalize("\n".join(obs_by_path.get(qf, [])))
        gio_own = contains_gold(own_norm, gold)
        gio = gio_own or contains_gold(obs_all_norm, gold)
        gio_loose = gio or contains_gold(own_norm, gold, loose=True) or contains_gold(obs_all_norm, gold, loose=True)
        q_reads = [c for c in reads_ok if c["path"] == qf]
        q_pairs = collections.Counter((c["path"], c["offset"]) for c in q_reads)
        per_q.append({
            "q": f"Q{i}", "question": questions[i - 1] if i - 1 < len(questions) else "",
            "gold": gold, "pred": p, "correct": correct, "f1": round(f1, 4),
            "gold_in_corpus": gic, "gold_in_corpus_loose": gic_loose,
            "gold_in_obs": gio, "gold_in_obs_loose": gio_loose, "gold_in_own_page_obs": gio_own,
            "grounded_correct": correct and gio, "ungrounded_correct": correct and not gio,
            "grounded_correct_loose": correct and gio_loose, "ungrounded_correct_loose": correct and not gio_loose,
            "reads": len(q_reads), "rereads": sum(max(0, n - 1) for n in q_pairs.values()),
            "corpus_lines": len(corpus_txt.splitlines()) if corpus_txt else None,
        })

    n_correct = sum(1 for q in per_q if q["correct"])
    evidence_reads = sum(q["reads"] for q in per_q)
    grep_calls = [c for c in calls if c["tool"] == "grep" and c["exit"] == 0]
    shell_calls = [c for c in calls if c["tool"] == "shell"]
    row: dict[str, Any] = {
        "run_dir": run_dir.name, "acon_id": acon_id, "condition": cond, "model": model,
        "backend": (result or {}).get("backend") or meta.get("backend"), "stamp": meta.get("stamp"),
        "status": status, "answers_status": answers_status, "gold_source": gold_source, "gold_mismatch": gold_mismatch,
        "source_json": sorted({r["_file"] for r in src_rows}),
        "source_em": next((r.get("em") for r in src_rows if "em" in r), None),
        "success": (result or {}).get("success"), "reason": (result or {}).get("reason"),
        "steps": (result or {}).get("steps"), "peak_tokens": (result or {}).get("peak_tokens"),
        "total_tokens": (result or {}).get("total_tokens"),
        "result_em": (result or {}).get("em"), "result_hits": (result or {}).get("hits"),
        "hits": n_correct, "item_em": n_correct / N_Q, "item_f1": sum(q["f1"] for q in per_q) / N_Q,
        "em_matches_result": ((result or {}).get("hits") == n_correct) if result and "hits" in result else None,
        "n_gold_in_corpus": sum(1 for q in per_q if q["gold_in_corpus"]),
        "n_gold_in_obs": sum(1 for q in per_q if q["gold_in_obs"]),
        "n_gold_in_obs_loose": sum(1 for q in per_q if q["gold_in_obs_loose"]),
        "n_grounded_correct": sum(1 for q in per_q if q["grounded_correct"]),
        "n_ungrounded_correct": sum(1 for q in per_q if q["ungrounded_correct"]),
        "n_ungrounded_correct_loose": sum(1 for q in per_q if q["ungrounded_correct_loose"]),
        "n_reads": len(reads_ok), "n_reads_without_args": sum(1 for c in reads_ok if not c["args_known"]),
        "n_distinct_pages": len({(c["path"], c["offset"]) for c in reads_ok}),
        "rereads": sum(max(0, n - 1) for n in pair_counts.values()),
        "evidence_reads": evidence_reads, "reads_per_q": evidence_reads / N_Q,
        "questions_read": sum(1 for q in per_q if q["reads"] > 0),
        "n_grep": len(grep_calls), "n_shell": len(shell_calls), "shell_commands": [c["command"][:80] for c in shell_calls],
        "n_list_dir": sum(1 for c in calls if c["tool"] == "list_dir"),
        "n_nonitem_reads": counters["nonitem_reads"], "gold_file_read": counters["gold_file_reads"] > 0,
        "replay": counters, "n_trace_rows": len(rows), "has_corpus": has_corpus,
        "per_q": per_q,
    }
    return row


# ------------------------------------------------------------------ aggregation
def _mean(xs: list[float]) -> float | None:
    xs = [float(x) for x in xs if x is not None]
    return (sum(xs) / len(xs)) if xs else None


def aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per (model, condition) over rows with status == "ok"."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        if r.get("status") == "ok":
            groups[(str(r["model"]), str(r["condition"]))].append(r)
    out = []
    for (model, cond), rs in sorted(groups.items()):
        qs = [q for r in rs for q in r["per_q"]]
        n_correct = sum(1 for q in qs if q["correct"])
        n_ug = sum(1 for q in qs if q["ungrounded_correct"])
        passes = [r for r in rs if r["hits"] == N_Q]
        out.append({
            "model": model, "condition": cond, "n_runs": len(rs), "n_items": len({r["acon_id"] for r in rs}),
            "n_questions": len(qs), "items": sorted({r["acon_id"] for r in rs}),
            "mean_item_em": _mean([r["item_em"] for r in rs]), "mean_item_f1": _mean([r["item_f1"] for r in rs]),
            "mean_result_em": _mean([r["result_em"] for r in rs if r.get("result_em") is not None]),
            "extractive_ceiling": _mean([q["gold_in_corpus"] for q in qs]),
            "extractive_ceiling_loose": _mean([q["gold_in_corpus_loose"] for q in qs]),
            "mean_gold_in_obs": _mean([q["gold_in_obs"] for q in qs]),
            "mean_gold_in_obs_loose": _mean([q["gold_in_obs_loose"] for q in qs]),
            "grounded_correct_rate": _mean([q["grounded_correct"] for q in qs]),
            "grounded_correct_rate_loose": _mean([q["grounded_correct_loose"] for q in qs]),
            "n_correct": n_correct, "n_ungrounded_correct": n_ug,
            "n_ungrounded_correct_loose": sum(1 for q in qs if q["ungrounded_correct_loose"]),
            "ungrounded_share_of_correct": (n_ug / n_correct) if n_correct else None,
            "mean_reads": _mean([r["n_reads"] for r in rs]), "mean_evidence_reads": _mean([r["evidence_reads"] for r in rs]),
            "mean_reads_per_q": _mean([r["reads_per_q"] for r in rs]), "mean_rereads": _mean([r["rereads"] for r in rs]),
            "mean_questions_read": _mean([r["questions_read"] for r in rs]),
            "mean_peak_tokens": _mean([r["peak_tokens"] for r in rs]), "mean_total_tokens": _mean([r["total_tokens"] for r in rs]),
            "n_item_passes": len(passes), "n_item_passes_lt8_evidence_reads": sum(1 for r in passes if r["evidence_reads"] < N_Q),
            "n_runs_no_answers": sum(1 for r in rs if r["answers_status"] != "ok"),
            "n_runs_gold_file_read": sum(1 for r in rs if r["gold_file_read"]),
            "n_runs_em_mismatch": sum(1 for r in rs if r["em_matches_result"] is False),
            "n_runs_reads_without_args": sum(1 for r in rs if r["n_reads_without_args"]),
        })
    return out


def load_source_map(analysis_dir: Path = ROOT / "analysis") -> dict[str, list[dict[str, Any]]]:
    """run_dir basename -> rows of analysis/acon_nq_*.json that name it (each row tagged with `_file`)."""
    out: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for fp in sorted(Path(analysis_dir).glob("acon_nq_*.json")):
        data = _load_json(fp)
        for r in (data or {}).get("rows", []) if isinstance(data, dict) else []:
            rd = r.get("run_dir")
            if rd:
                rr = dict(r)
                rr["_file"] = fp.name
                out[Path(str(rd).replace("\\", "/")).name].append(rr)
    return out


# ------------------------------------------------------------------ report
def _f(x: Any, nd: int = 3) -> str:
    if x is None:
        return "-"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def format_aggregate_table(agg: list[dict[str, Any]]) -> str:
    hdr = ("| model | cond | n runs | items | item-EM | result-EM | ceiling | gold_in_obs | grounded-correct | "
           "correct | ungrounded-correct | ungrounded (loose) | mean reads | evid. reads | rereads | peak | total |")
    sep = "|" + "---|" * 17
    lines = [hdr, sep]
    for a in agg:
        lines.append(
            f"| {a['model']} | {a['condition']} | {a['n_runs']} | {a['n_items']} | {_f(a['mean_item_em'])} | "
            f"{_f(a['mean_result_em'])} | {_f(a['extractive_ceiling'])} | {_f(a['mean_gold_in_obs'])} | "
            f"{_f(a['grounded_correct_rate'])} | {a['n_correct']}/{a['n_questions']} | {a['n_ungrounded_correct']} | "
            f"{a['n_ungrounded_correct_loose']} | "
            f"{_f(a['mean_reads'], 1)} | {_f(a['mean_evidence_reads'], 1)} | {_f(a['mean_rereads'], 1)} | "
            f"{_f(a['mean_peak_tokens'], 0)} | {_f(a['mean_total_tokens'], 0)} |")
    return "\n".join(lines)


def format_console(agg: list[dict[str, Any]]) -> str:
    hdr = (f"{'model':<34} {'cond':<5} {'n':>3} {'EM':>6} {'ceil':>6} {'inobs':>6} {'grnd':>6} {'corr':>6} "
           f"{'ungr':>5} {'reads':>6} {'evid':>6} {'rere':>6} {'peak':>7} {'total':>8}")
    lines = [hdr, "-" * len(hdr)]
    for a in agg:
        lines.append(
            f"{a['model'][:34]:<34} {a['condition'][:5]:<5} {a['n_runs']:>3} {_f(a['mean_item_em']):>6} "
            f"{_f(a['extractive_ceiling']):>6} {_f(a['mean_gold_in_obs']):>6} {_f(a['grounded_correct_rate']):>6} "
            f"{str(a['n_correct']) + '/' + str(a['n_questions']):>6} {a['n_ungrounded_correct']:>5} "
            f"{_f(a['mean_reads'], 1):>6} {_f(a['mean_evidence_reads'], 1):>6} {_f(a['mean_rereads'], 1):>6} "
            f"{_f(a['mean_peak_tokens'], 0):>7} {_f(a['mean_total_tokens'], 0):>8}")
    return "\n".join(lines)


def build_markdown(payload: dict[str, Any]) -> str:
    rows = payload["rows"]
    agg = payload["aggregate"]
    stamp = payload["stamp"]
    ok = [r for r in rows if r["status"] == "ok"]
    excluded = [r for r in rows if r["status"] != "ok"]
    md: list[str] = []
    md.append(f"# ACON nq_multi_8 grounding audit ({stamp})")
    md.append("")
    md.append("$0 offline audit of every recorded `trajectories/ACONNQ_*` run (PREREG_B 3.5 fields "
              "`gold_in_obs`, `gold_in_corpus`, `grounded_correct`, `reads_per_q`, `rereads`, `evidence_reads`; "
              "PREREG_D P8 evidence-read check). No model call was made; workspaces were only read.")
    md.append("")
    md.append("## Method")
    md.append("")
    md.append(f"- `correct`: ACON `exact_match` (scorer source: `{payload['scorer_source']}`) on the run's final "
              "`answers.json`, read exactly as `eval/acon_nq.py::score_answers` does; a missing or invalid file scores 0/8.")
    md.append("- `gold_in_corpus` (extractive ceiling): some gold alias, ACON-normalised, occurs as a whole-word run in the "
              "ACON-normalised text of `corpus/qNN.md`; the loose (bare substring) variant is also stored.")
    md.append("- `gold_in_obs`: same test on the text the agent observed, obtained by re-executing every successful "
              "`read_file`/`grep` of the trace with its recorded offset/limit against the preserved workspace via "
              f"`harness.tools.Toolbelt` (MAX_READ_CHARS={payload['max_read_chars']}); pre-2026-09 trace rows carry only "
              "`hint`, so those reads use the default page (1/200; corpus files are 12-17 lines, so the page is the whole file) "
              "and greps without a recorded pattern are not replayed (counted as `unreplayed_greps`). Only item files "
              "(`questions.md`, `corpus/*.md`) count as observations; reads of the agent's own notes/answers and of "
              "`gold.json` do not (runs that read `gold.json` are flagged).")
    md.append("- `grounded_correct` = correct AND gold_in_obs; `ungrounded_correct` = correct AND NOT gold_in_obs.")
    md.append("- `reads[q]` = successful `read_file` calls on `corpus/qNN.md`; `evidence_reads` = their sum; "
              "`reads_per_q` = evidence_reads / 8; `rereads` = repeats of the same (path, offset) beyond the first.")
    md.append("- Aggregates are per (model, condition) over runs with status `ok` (trace + result.json + gold); "
              "item-EM = mean over runs of hits/8. `result-EM` is the mean of `em` as stored in each run's result.json "
              "(consistency check against the re-score).")
    md.append("")
    md.append(f"Runs found: {len(rows)}; audited (status ok): {len(ok)}; excluded: {len(excluded)} "
              f"(empty: {sum(1 for r in excluded if r['status'] == 'empty')}, no_result: "
              f"{sum(1 for r in excluded if r['status'] == 'no_result')}, no_trace: "
              f"{sum(1 for r in excluded if r['status'] == 'no_trace')}, no_gold: "
              f"{sum(1 for r in excluded if r['status'] == 'no_gold')}).")
    mism = [r for r in ok if r["em_matches_result"] is False]
    md.append(f"Re-score vs result.json hits: {len(ok) - len(mism)}/{len(ok)} runs agree"
              + (f"; disagreements: {', '.join(r['run_dir'] for r in mism)}" if mism else "") + ".")
    gm = [r for r in ok if r["gold_mismatch"]]
    if gm:
        md.append(f"Gold in the run folder differs from test.jsonl for: {', '.join(r['run_dir'] for r in gm)}.")
    md.append("")
    md.append("## Aggregate per (model, condition)")
    md.append("")
    md.append(format_aggregate_table(agg))
    md.append("")
    md.append("ceiling = mean gold_in_corpus; gold_in_obs = mean over questions; grounded-correct = mean(correct AND gold_in_obs); "
              "correct = questions correct / questions; ungrounded-correct = correct answers whose gold never appeared in an "
              "observed page (whole-word containment); ungrounded (loose) = the same under bare-substring containment "
              "(a lower bound: any punctuation-glued or possessive form of the gold counts as observed); "
              "reads = successful read_file calls per run; evid. reads = reads of corpus/q*.md per run; "
              "peak/total = mean tokens from result.json.")
    n_ug_s = sum(1 for r in ok for q in r["per_q"] if q["ungrounded_correct"])
    n_ug_l = sum(1 for r in ok for q in r["per_q"] if q["ungrounded_correct_loose"])
    n_dis = sum(1 for r in ok for q in r["per_q"] if q["gold_in_obs"] != q["gold_in_obs_loose"])
    md.append("")
    md.append(f"Strict vs loose containment over all audited questions: {n_dis} question(s) change gold_in_obs; "
              f"ungrounded-correct answers: {n_ug_s} strict, {n_ug_l} loose.")
    md.append("")
    md.append("### PREREG_D P8 check field (item passes with < 8 evidence reads)")
    md.append("")
    md.append("| model | cond | item passes (8/8) | passes with < 8 evidence reads | runs w/o answers.json | runs that read gold.json | runs with hint-only trace rows |")
    md.append("|---|---|---|---|---|---|---|")
    for a in agg:
        md.append(f"| {a['model']} | {a['condition']} | {a['n_item_passes']} | {a['n_item_passes_lt8_evidence_reads']} | "
                  f"{a['n_runs_no_answers']} | {a['n_runs_gold_file_read']} | {a['n_runs_reads_without_args']} |")
    md.append("")
    # Codestral section
    cod = [r for r in ok if str(r["model"]).startswith("codestral")]
    if cod:
        ids = sorted({r["acon_id"] for r in cod})
        srcs = sorted({s for r in cod for s in r["source_json"]})
        md.append("## Codestral (codestral-latest)")
        md.append("")
        md.append(f"All Codestral runs are on {len(ids)} specific ACON item ids: {', '.join(ids)}. "
                  f"C0/C4/C7 on Codestral came from {', '.join(srcs) if srcs else 'analysis/acon_nq_20260915T064003Z.json'} "
                  "(one run per item and condition, seed 0).")
        md.append("")
        n_c = sum(1 for r in cod for q in r["per_q"] if q["correct"])
        n_u = sum(1 for r in cod for q in r["per_q"] if q["ungrounded_correct"])
        n_ul = sum(1 for r in cod for q in r["per_q"] if q["ungrounded_correct_loose"])
        md.append(f"Codestral, all conditions: {n_c} correct answers over {8 * len(cod)} questions, of which "
                  f"{n_u} were ungrounded (gold never in an observed page; {n_ul} under loose containment).")
        md.append("")
        md.append("| item | cond | hits | grounded-correct | ungrounded-correct | gold_in_corpus | gold_in_obs | evidence reads | rereads | peak | total |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in sorted(cod, key=lambda r: (r["acon_id"], r["condition"])):
            md.append(f"| {r['acon_id']} | {r['condition']} | {r['hits']}/8 | {r['n_grounded_correct']} | "
                      f"{r['n_ungrounded_correct']} | {r['n_gold_in_corpus']}/8 | {r['n_gold_in_obs']}/8 | "
                      f"{r['evidence_reads']} | {r['rereads']} | {r['peak_tokens']} | {r['total_tokens']} |")
        md.append("")
        ug = [(r, q) for r in cod for q in r["per_q"] if q["ungrounded_correct"]]
        if ug:
            md.append("Ungrounded-correct answers on Codestral (correct by ACON EM, gold absent from every observed page):")
            md.append("")
            md.append("| item | cond | q | pred | gold | gold_in_corpus | gold_in_obs (loose) | reads of own page |")
            md.append("|---|---|---|---|---|---|---|---|")
            for r, q in ug:
                md.append(f"| {r['acon_id']} | {r['condition']} | {q['q']} | {q['pred']} | {json.dumps(q['gold'], ensure_ascii=False)} | "
                          f"{_f(q['gold_in_corpus'])} | {_f(q['gold_in_obs_loose'])} | {q['reads']} |")
            md.append("")
    # other models: ungrounded-correct listing
    other_ug = [(r, q) for r in ok if not str(r["model"]).startswith("codestral") for q in r["per_q"] if q["ungrounded_correct"]]
    if other_ug:
        md.append("## Ungrounded-correct answers on the other models")
        md.append("")
        md.append("| run | model | q | pred | gold | gold_in_corpus | gold_in_obs (loose) | reads of own page | run read gold.json |")
        md.append("|---|---|---|---|---|---|---|---|---|")
        for r, q in other_ug:
            md.append(f"| {r['run_dir']} | {r['model']} | {q['q']} | {q['pred']} | {json.dumps(q['gold'], ensure_ascii=False)} | "
                      f"{_f(q['gold_in_corpus'])} | {_f(q['gold_in_obs_loose'])} | {q['reads']} | {_f(r['gold_file_read'])} |")
        md.append("")
    gf = [r for r in ok if r["gold_file_read"]]
    if gf:
        md.append("## Runs that read gold.json (answer-key leak; not evidence)")
        md.append("")
        for r in gf:
            md.append(f"- {r['run_dir']} ({r['model']}, {r['condition']}): hits {r['hits']}/8, ungrounded-correct {r['n_ungrounded_correct']}")
        md.append("")
    if excluded:
        md.append("## Excluded runs")
        md.append("")
        md.append("| run | status | model | reason |")
        md.append("|---|---|---|---|")
        for r in excluded:
            md.append(f"| {r['run_dir']} | {r['status']} | {r['model']} | {str(r.get('reason') or '')[:70]} |")
        md.append("")
    md.append("## Per-run table (status ok)")
    md.append("")
    md.append("| run | model | cond | hits | grounded | ungrounded | in_corpus | in_obs | reads | evid | rereads | greps | peak | total |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(ok, key=lambda r: (str(r["model"]), r["condition"], r["acon_id"], r["stamp"] or "")):
        md.append(f"| {r['run_dir']} | {r['model']} | {r['condition']} | {r['hits']} | {r['n_grounded_correct']} | "
                  f"{r['n_ungrounded_correct']} | {r['n_gold_in_corpus']} | {r['n_gold_in_obs']} | {r['n_reads']} | "
                  f"{r['evidence_reads']} | {r['rereads']} | {r['n_grep']} | {r['peak_tokens']} | {r['total_tokens']} |")
    md.append("")
    md.append(f"Source JSON: `analysis/{payload['json_name']}`.")
    return "\n".join(md) + "\n"


# ------------------------------------------------------------------ CLI
def expand(patterns: list[str]) -> list[Path]:
    out: list[Path] = []
    for pat in patterns:
        p = Path(pat)
        if p.is_dir() and not any(ch in pat for ch in "*?["):
            out.append(p)
            continue
        for g in sorted(glob.glob(pat)):
            if Path(g).is_dir():
                out.append(Path(g))
    seen: set[str] = set()
    uniq: list[Path] = []
    for p in out:
        k = str(p.resolve())
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="*", default=[str(ROOT / "trajectories" / "ACONNQ_*")],
                    help="run_dir paths or globs (default: trajectories/ACONNQ_*)")
    ap.add_argument("--acon-test", type=Path, default=ACON_TEST, help="ACON nq_multi_8 test.jsonl (golds)")
    ap.add_argument("--analysis-dir", type=Path, default=ROOT / "analysis", help="where acon_nq_*.json live (model fallback)")
    ap.add_argument("--out", type=Path, default=None, help="output JSON (default analysis/acon_grounding_<stamp>.json)")
    ap.add_argument("--md", type=Path, default=None, help="output Markdown (default analysis/ACON_GROUNDING_<stamp>.md)")
    ap.add_argument("--no-md", action="store_true")
    args = ap.parse_args(argv)

    from harness import tools as _tools  # noqa: WPS433

    items = load_items(args.acon_test)
    source_map = load_source_map(args.analysis_dir)
    dirs = expand(args.runs)
    rows = [audit_run(d, items, source_map) for d in dirs]
    agg = aggregate(rows)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outp = args.out or (ROOT / "analysis" / f"acon_grounding_{stamp}.json")
    mdp = args.md or (ROOT / "analysis" / f"ACON_GROUNDING_{stamp}.md")
    payload = {
        "stamp": stamp, "scorer_source": SCORER_SOURCE, "acon_test": str(args.acon_test),
        "acon_items_loaded": len(items), "max_read_chars": _tools.MAX_READ_CHARS,
        "n_runs": len(rows), "n_ok": sum(1 for r in rows if r["status"] == "ok"),
        "json_name": outp.name, "md_name": None if args.no_md else mdp.name,
        "aggregate": agg, "rows": rows,
    }
    print(format_console(agg))
    ok = [r for r in rows if r["status"] == "ok"]
    print(f"\n{len(rows)} runs, {len(ok)} audited; scorer={SCORER_SOURCE}; "
          f"excluded={collections.Counter(r['status'] for r in rows if r['status'] != 'ok')}")
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    print("wrote", outp)
    if not args.no_md:
        mdp.write_text(build_markdown(payload), encoding="utf-8")
        print("wrote", mdp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
