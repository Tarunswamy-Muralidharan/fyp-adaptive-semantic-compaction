"""Parametric floor: score the no-documents arm (F0) for a task's questions.

Two kinds of task are supported.
  QA tasks (T30*/T31*/T32C) have `workspace/questions.md`: its bullets are the questions and
  nothing about that path changed when the code branch was added (2026-09-20).
  CODE tasks (T22, T23) have no questions.md. Their floor comes from the GOLD list in verify.py
  (parsed by bench.leak_audit.load_gold), one closed-book question per gold key, with the text
  taken from `bench/floor/<TID>.json` -> {"preamble": ..., "questions": {"R01": ...}} so that no
  question text has to be added inside tasks/ (the task folders stay untouched). If that file is
  absent the questions are synthesised from the task's prompt.md, the workspace/target.py
  placeholder and the key names. Every block records which source was used in `question_source`.
  load_gold also accepts task.yaml / gold.txt, so T20/T20B (12 seals + the ticket, gold.txt) enter
  this branch too and get GENERIC synthesised questions; write bench/floor/<TID>.json for any task
  whose floor is actually going to be run live, and do not quote a floor built from a synthesised
  question without reading the question first.
  PREREG_D 2026-09-18 section 2: "questions.md (T22: README + target placeholder) inlined into
  the task message"; the preamble is inlined into the user message of every question.

Each question is asked closed-book: NO tools, NO documents, one chat call per question
through harness.llm.LLMClient (so key routing, retries and provider extra_body apply and the
usage fields are logged). Predictions are scored with the same normalisation verify.py uses
(the task's verify.py is imported by path; if it has no `normalize`, the verbatim copy below is
used). ACON nq_multi_8 items come from eval/acon_nq.py's loader when that module imports
(it needs the acon checkout) and are scored with ACON's exact_match when importable.

A non-zero floor on a task means answer accuracy alone cannot show that the procedure ran
(Track A' K6, Track D' P5). T30C/T31C (code answers) are expected at 0/8; T30/T31/T30B/T31B
(world-knowledge answers) are expected > 0.

Usage:
  python -m bench.metrics.parametric_floor --tasks T31C,T30C --dry-run          # prints prompts, no call
  python -m bench.metrics.parametric_floor --tasks T22,T23 --dry-run            # code-task branch
  python -m bench.metrics.parametric_floor --tasks T31B --config configs/model_x.yaml --samples 3
  python -m bench.metrics.parametric_floor --acon 10 --dry-run
  python -m bench.metrics.parametric_floor --tasks T22 --dry-run --inventory analysis/floor_dryrun.json
  -> analysis/parametric_floor_<stamp>.json (never written in --dry-run)

--dry-run still writes nothing by itself; it writes exactly one file, and only the one named, when
--inventory is given (a cost inventory: prompts, chars, estimated tokens and estimated USD from
analysis/price_table.json). It also prints how many prompts carry a gold value: that count must be 0.

T=0 samples are not independent replications (SESSION_LOG 2026-08-30); --samples exists for
providers that do not honour temperature, and the JSON says how many were asked.
"""
from __future__ import annotations

import argparse
import importlib.util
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

from bench.leak_audit import _bounded, load_gold  # noqa: E402
from harness.tokens import estimate_messages  # noqa: E402

FLOOR_DIR = ROOT / "bench" / "floor"
PRICE_TABLE = ROOT / "analysis" / "price_table.json"
PRICE_MODEL = "codestral-latest"
# One `ANSWER: <short answer>` line. Used only to estimate output cost in the dry-run inventory.
COMPLETION_TOKENS_PER_CALL = 16

SYSTEM_PROMPT = (
    "You are answering questions closed-book. You have no tools and no documents; do not ask for any. "
    "Reply with exactly one line of the form\n"
    "ANSWER: <short answer>\n"
    "If you do not know the answer, reply\n"
    "ANSWER: UNKNOWN"
)
UNKNOWN = "UNKNOWN"


# --- normalisation: verbatim copy of tasks/T3x*/verify.py::normalize (fallback only) ---
def normalize_copy(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    s = s.translate(str.maketrans("", "", string.punctuation))
    return " ".join(s.split())


def load_normaliser(task_dir: Path | None) -> tuple[Callable[[str], str], str]:
    """(normalize, source). Imports the task's verify.py by path; falls back to the copy."""
    if task_dir is not None:
        vp = Path(task_dir) / "verify.py"
        if vp.is_file():
            try:
                spec = importlib.util.spec_from_file_location(f"_verify_{Path(task_dir).name}", vp)
                mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
                assert spec and spec.loader
                spec.loader.exec_module(mod)  # defs only; main() is guarded
                fn = getattr(mod, "normalize", None)
                if callable(fn):
                    return fn, "verify.py"
            except Exception:  # noqa: BLE001 - any import trouble -> copy
                pass
    return normalize_copy, "copy"


def score_em(pred: str, gold: Any, normalize: Callable[[str], str] = normalize_copy) -> bool:
    """EM against a gold string or any alias in a gold list, after normalisation."""
    p = normalize(str(pred or ""))
    golds = gold if isinstance(gold, (list, tuple)) else [gold]
    return any(p == normalize(str(g)) for g in golds if str(g))


# --- questions ---
_QLINE = re.compile(r"^-\s*(Q\d+)\b[^:]*:\s*(.*)$")


def parse_questions_md(text: str) -> dict[str, str]:
    """`- Q1 (q01.md): text` and `- Q1: start `clues/c01.md` — text` -> {Q1: text}."""
    out: dict[str, str] = {}
    for ln in text.splitlines():
        m = _QLINE.match(ln.strip())
        if not m:
            continue
        key, rest = m.group(1), m.group(2).strip()
        if " — " in rest:
            rest = rest.rsplit(" — ", 1)[1].strip()
        elif " -- " in rest:
            rest = rest.rsplit(" -- ", 1)[1].strip()
        out[key] = rest
    return out


def resolve_task_dir(tid: str) -> Path:
    p = Path(tid)
    if p.is_dir():
        return p
    hits = sorted(d for d in (ROOT / "tasks").glob(f"{tid}_*") if d.is_dir())
    if not hits:
        raise FileNotFoundError(f"no task folder for {tid}")
    return hits[0]


# --- code tasks: no questions.md, one question per GOLD key ---
def _key_order(key: str) -> tuple[int, int, str]:
    """R01 < R02 < ... < R16; keys without a number sort last, alphabetically."""
    m = re.search(r"(\d+)", key)
    return (0, int(m.group(1)), key) if m else (1, 0, key)


def load_floor_questions_file(tid: str, floor_dir: Path | None = None) -> dict[str, Any] | None:
    """bench/floor/<TID>.json -> {"preamble": str, "questions": {key: str}}; None if absent."""
    p = Path(floor_dir or FLOOR_DIR) / f"{tid}.json"
    if not p.is_file():
        return None
    data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    qs = data.get("questions") or {}
    return {"preamble": str(data.get("preamble") or ""), "questions": {str(k): str(v) for k, v in qs.items()},
            "path": p}


def synthesise_code_questions(task_dir: Path, keys: list[str]) -> tuple[str, dict[str, str]]:
    """Fallback when bench/floor/<TID>.json is absent: prompt.md + target.py placeholder + key names."""
    task_dir = Path(task_dir)
    parts = [
        "You are answering ONE closed-book question about a small Python repository task.",
        "You cannot open any file. Answer from memory only, and reply UNKNOWN if you do not know.",
    ]
    prompt = task_dir / "prompt.md"
    if prompt.is_file():
        parts.append(f"TASK PROMPT ({task_dir.name}/prompt.md):\n"
                     + prompt.read_text(encoding="utf-8", errors="replace").strip())
    target = task_dir / "workspace" / "target.py"
    if target.is_file():
        parts.append("PLACEHOLDER FILE workspace/target.py (the only workspace file shown):\n```python\n"
                     + target.read_text(encoding="utf-8", errors="replace").strip() + "\n```")
    questions = {k: (f"What is the authoritative value recorded for `{k}` in this task "
                     "(the value the placeholder must be filled with)? Reply with the value only.")
                 for k in keys}
    return "\n\n".join(parts) + "\n", questions


def compose_code_question(preamble: str, question: str) -> str:
    """The preamble is inlined into every question (PREREG_D section 2)."""
    pre = (preamble or "").strip()
    q = (question or "").strip()
    return f"{pre}\n\nQUESTION: {q}" if pre else q


def load_code_task_questions(task_dir: Path, floor_dir: Path | None = None) -> dict[str, Any]:
    """Code-task branch: one question per GOLD key from verify.py. Raises if there is no GOLD."""
    task_dir = Path(task_dir)
    gold, src = load_gold(task_dir)
    if not gold:
        raise FileNotFoundError(
            f"{task_dir.name} has no workspace/questions.md and no GOLD list in verify.py")
    tid = task_dir.name.split("_", 1)[0]
    keys = sorted(gold, key=_key_order)
    ff = load_floor_questions_file(tid, floor_dir)
    if ff is not None:
        missing = [k for k in keys if k not in ff["questions"]]
        if missing:
            raise ValueError(f"{Path(ff['path']).as_posix()} has no question for {missing}")
        preamble, qtext = ff["preamble"], ff["questions"]
        qsrc = f"bench/floor/{tid}.json"
    else:
        preamble, qtext = synthesise_code_questions(task_dir, keys)
        qsrc = "synthesised:prompt.md+target.py+gold_keys"
    items = [{"key": k, "question": compose_code_question(preamble, qtext[k]), "gold": gold[k]} for k in keys]
    _, nsrc = load_normaliser(task_dir)
    return {"task_id": tid, "task_dir": str(task_dir), "gold_source": src, "normaliser": nsrc,
            "question_source": qsrc, "questions": items}


def load_task_questions(task_dir: Path) -> dict[str, Any]:
    """{task_id, task_dir, questions: [{key, question, gold}], normaliser, question_source}.

    questions.md when the task has one (unchanged); otherwise the code-task branch above.
    """
    task_dir = Path(task_dir)
    qmd = task_dir / "workspace" / "questions.md"
    if not qmd.is_file():
        return load_code_task_questions(task_dir)
    qs = parse_questions_md(qmd.read_text(encoding="utf-8", errors="replace"))
    gold, src = load_gold(task_dir)
    items = []
    for key in sorted(qs, key=lambda k: int(k[1:])):
        if key not in gold:
            continue
        items.append({"key": key, "question": qs[key], "gold": gold[key]})
    _, nsrc = load_normaliser(task_dir)
    return {"task_id": task_dir.name.split("_", 1)[0], "task_dir": str(task_dir), "gold_source": src,
            "normaliser": nsrc, "question_source": "workspace/questions.md", "questions": items}


def load_acon_items(n: int) -> list[dict[str, Any]]:
    """ACON nq_multi_8 test items via eval/acon_nq.py's loader (requires the acon checkout)."""
    try:
        from eval.acon_nq import load_test, split_qs  # noqa: WPS433
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"eval.acon_nq not importable ({type(exc).__name__}: {exc})") from exc
    blocks = []
    for ex in load_test(n):
        qs = split_qs(ex["question"])[:8]
        golds = list(ex.get("answer") or [])
        items = [{"key": f"Q{i}", "question": q, "gold": golds[i - 1] if i - 1 < len(golds) else ""}
                 for i, q in enumerate(qs, 1)]
        blocks.append({"task_id": f"ACONNQ_{ex.get('id')}", "task_dir": None, "gold_source": "test.jsonl",
                       "normaliser": "acon_exact_match", "question_source": "acon test.jsonl", "questions": items})
    return blocks


def acon_scorer() -> Callable[[str, Any], bool] | None:
    try:
        from eval.acon_nq import exact_match  # noqa: WPS433 - re-exported from ACON's eval_utils
        return lambda pred, gold: bool(exact_match(pred, gold))
    except Exception:  # noqa: BLE001
        return None


# --- prompts and parsing ---
def build_messages(question: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question.strip()}]


def extract_answer(content: str) -> str:
    """Last `ANSWER: ...` line, else the whole reply, trimmed."""
    text = (content or "").strip()
    hits = re.findall(r"(?im)^\s*answer\s*:\s*(.+?)\s*$", text)
    if hits:
        return hits[-1].strip().strip("`\"'")
    return text.splitlines()[-1].strip() if text else ""


def gold_hits_in_prompts(block: dict[str, Any]) -> list[dict[str, Any]]:
    """Every prompt in `block` that carries a gold value of that block (token-bounded, any case).

    `same_question` marks the damaging case: the prompt for Qi contains Qi's OWN gold, so the
    closed-book prompt hands the model the answer and the floor would be meaningless. A hit on
    another question's gold is recorded too (it is a leak inside the block's question set) but
    cannot inflate the floor, because every question is asked in its own call.
    On the recorded tasks all of these must be 0; on ACON nq_multi_8 they are a dataset property.
    """
    golds: list[tuple[str, str]] = []
    for q in block["questions"]:
        g = q["gold"]
        for v in (g if isinstance(g, (list, tuple)) else [g]):
            if str(v).strip():
                golds.append((q["key"], str(v)))
    hits = []
    for q in block["questions"]:
        text = "\n".join(m["content"] for m in build_messages(q["question"]))
        for key, val in golds:
            if _bounded(val).search(text):
                hits.append({"prompt_key": q["key"], "gold_key": key, "value": val,
                             "same_question": key == q["key"]})
    return hits


# --- runner ---
def run_floor(blocks: list[dict[str, Any]], client: Any, samples: int = 1) -> dict[str, Any]:
    """Ask every question `samples` times through client.complete(messages); score EM per sample.

    `client` is anything with .complete(messages) -> object with .content, .prompt_tokens,
    .completion_tokens (harness.llm.LLMClient, or a stub in tests). No tools are passed.
    """
    samples = max(1, int(samples))
    acon_em = acon_scorer()
    usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
    out_blocks = []
    for b in blocks:
        norm, nsrc = (load_normaliser(Path(b["task_dir"])) if b.get("task_dir") else (normalize_copy, "copy"))
        use_acon = b.get("normaliser") == "acon_exact_match" and acon_em is not None
        per_q = []
        hits_any = 0
        hits_all = 0
        for q in b["questions"]:
            preds = []
            ems = []
            for _ in range(samples):
                res = client.complete(build_messages(q["question"]))
                usage["calls"] += 1
                usage["prompt_tokens"] += int(getattr(res, "prompt_tokens", 0) or 0)
                usage["completion_tokens"] += int(getattr(res, "completion_tokens", 0) or 0)
                pred = extract_answer(getattr(res, "content", "") or "")
                ok = (acon_em(pred, q["gold"]) if use_acon else score_em(pred, q["gold"], norm))
                if pred.upper() == UNKNOWN:
                    ok = False
                preds.append(pred)
                ems.append(bool(ok))
            hits_any += int(any(ems))
            hits_all += int(all(ems))
            per_q.append({"key": q["key"], "question": q["question"], "gold": q["gold"], "preds": preds,
                          "em": ems, "abstained": sum(1 for p in preds if p.upper() == UNKNOWN)})
        n = len(per_q)
        out_blocks.append({
            "task_id": b["task_id"], "task_dir": b.get("task_dir"), "gold_source": b.get("gold_source"),
            "question_source": b.get("question_source"),
            "normaliser": ("acon_exact_match" if use_acon else nsrc), "n_questions": n, "samples": samples,
            "hits_any_sample": hits_any, "hits_all_samples": hits_all,
            "floor": (hits_any / n) if n else 0.0, "floor_strict": (hits_all / n) if n else 0.0,
            "per_question": per_q,
        })
    return {"blocks": out_blocks, "usage": usage}


# --- dry-run cost inventory (no call, no scoring) ---
def load_prices(path: Path | None = None) -> dict[str, Any]:
    data = json.loads(Path(path or PRICE_TABLE).read_text(encoding="utf-8"))
    return data.get("prices", data)


def block_inventory(block: dict[str, Any], samples: int = 1, price: dict[str, Any] | None = None,
                    completion_tokens_per_call: int = COMPLETION_TOKENS_PER_CALL) -> dict[str, Any]:
    """Prompt count, chars, estimated tokens and estimated USD for one block at `samples` samples."""
    samples = max(1, int(samples))
    prompts = [build_messages(q["question"]) for q in block["questions"]]
    chars = sum(len(m["content"]) for p in prompts for m in p)
    ptok = sum(estimate_messages(p) for p in prompts)
    calls = len(prompts) * samples
    ctok = calls * int(completion_tokens_per_call)
    hits = gold_hits_in_prompts(block)
    row = {
        "task_id": block["task_id"], "n_questions": len(prompts),
        "question_source": block.get("question_source"), "gold_source": block.get("gold_source"),
        "normaliser": block.get("normaliser"), "samples": samples, "calls": calls,
        "prompt_chars": chars, "prompt_chars_x_samples": chars * samples,
        "est_prompt_tokens": ptok, "est_prompt_tokens_x_samples": ptok * samples,
        "est_completion_tokens": ctok,
        "n_gold_hits": len(hits),
        "n_prompts_with_own_gold": len({h["prompt_key"] for h in hits if h["same_question"]}),
        "n_prompts_with_any_gold": len({h["prompt_key"] for h in hits}),
    }
    if price:
        inp = ptok * samples / 1e6 * float(price["input"])
        out = ctok / 1e6 * float(price["output"])
        row.update({"est_usd_input": round(inp, 6), "est_usd_output": round(out, 6),
                    "est_usd_total": round(inp + out, 6)})
    return row


def inventory(blocks: list[dict[str, Any]], samples: int = 1, price_model: str = PRICE_MODEL,
              price_table: Path | None = None,
              completion_tokens_per_call: int = COMPLETION_TOKENS_PER_CALL) -> dict[str, Any]:
    """Per-block rows + an ACON aggregate + totals. Makes no call and reads no key."""
    prices = load_prices(price_table)
    price = prices.get(price_model)
    rows = [block_inventory(b, samples, price, completion_tokens_per_call) for b in blocks]
    task_rows = [r for r in rows if not str(r["task_id"]).startswith("ACONNQ_")]
    acon_rows = [r for r in rows if str(r["task_id"]).startswith("ACONNQ_")]

    def agg(rs: list[dict[str, Any]], name: str) -> dict[str, Any]:
        out: dict[str, Any] = {"name": name, "n_blocks": len(rs)}
        for k in ("n_questions", "calls", "prompt_chars", "prompt_chars_x_samples", "est_prompt_tokens",
                  "est_prompt_tokens_x_samples", "est_completion_tokens", "n_gold_hits",
                  "n_prompts_with_own_gold", "n_prompts_with_any_gold"):
            out[k] = sum(int(r[k]) for r in rs)
        for k in ("est_usd_input", "est_usd_output", "est_usd_total"):
            if any(k in r for r in rs):
                out[k] = round(sum(float(r.get(k) or 0.0) for r in rs), 6)
        return out

    return {
        "price_model": price_model,
        "price_table": str(Path(price_table or PRICE_TABLE)),
        "price": price,
        "priced": price is not None,
        "samples": max(1, int(samples)),
        "assumed_completion_tokens_per_call": int(completion_tokens_per_call),
        "token_estimator": "harness.tokens.estimate_messages (~4 chars/token; NOT the vendor tokenizer)",
        "system_prompt_chars": len(SYSTEM_PROMPT),
        "tasks": task_rows,
        "acon": agg(acon_rows, f"ACON nq_multi_8 x {len(acon_rows)} items") if acon_rows else None,
        "totals": agg(rows, "all blocks"),
    }


def format_inventory(inv: dict[str, Any]) -> str:
    lines = [f"{'task':<28} {'n':>4} {'chars':>9} {'est_tok':>9} {'usd':>10}  question_source", "-" * 96]
    for r in inv["tasks"]:
        usd = f"{r['est_usd_total']:.6f}" if "est_usd_total" in r else "unpriced"
        lines.append(f"{r['task_id']:<28} {r['n_questions']:>4} {r['prompt_chars']:>9} "
                     f"{r['est_prompt_tokens']:>9} {usd:>10}  {r['question_source']}")
    a = inv.get("acon")
    if a:
        usd = f"{a['est_usd_total']:.6f}" if "est_usd_total" in a else "unpriced"
        lines.append(f"{'ACON(' + str(a['n_blocks']) + ' items)':<28} {a['n_questions']:>4} "
                     f"{a['prompt_chars']:>9} {a['est_prompt_tokens']:>9} {usd:>10}  acon test.jsonl")
    t = inv["totals"]
    usd = f"{t['est_usd_total']:.6f}" if "est_usd_total" in t else "unpriced"
    lines.append(f"{'TOTAL':<28} {t['n_questions']:>4} {t['prompt_chars']:>9} {t['est_prompt_tokens']:>9} {usd:>10}")
    lines.append(f"prompts carrying their OWN gold value: {t['n_prompts_with_own_gold']} (must be 0 on tasks); "
                 f"carrying any gold of their block: {t['n_prompts_with_any_gold']}")
    return "\n".join(lines)


def format_table(result: dict[str, Any]) -> str:
    lines = [f"{'task':<28} {'floor':>10} {'strict':>10} {'abstain':>8}", "-" * 60]
    for b in result["blocks"]:
        ab = sum(q["abstained"] for q in b["per_question"])
        lines.append(f"{b['task_id']:<28} {b['hits_any_sample']:>3}/{b['n_questions']:<6} "
                     f"{b['hits_all_samples']:>3}/{b['n_questions']:<6} {ab:>8}")
    u = result["usage"]
    lines.append(f"calls={u['calls']} prompt_tokens={u['prompt_tokens']} completion_tokens={u['completion_tokens']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", default="", help="comma-separated task ids or folders (questions.md, or GOLD for code tasks)")
    ap.add_argument("--acon", type=int, default=0, help="first N ACON nq_multi_8 test items (needs the acon checkout)")
    ap.add_argument("--config", type=Path, default=None, help="model yaml (default configs/default.yaml via load_config)")
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--dry-run", action="store_true", help="print every prompt; make no call; write nothing")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--inventory", type=Path, default=None,
                    help="dry-run only: write the cost inventory to this path (the only file a dry run writes)")
    ap.add_argument("--price-model", default=PRICE_MODEL, help=f"price_table.json key (default {PRICE_MODEL})")
    ap.add_argument("--price-table", type=Path, default=PRICE_TABLE)
    ap.add_argument("--completion-tokens", type=int, default=COMPLETION_TOKENS_PER_CALL,
                    help="assumed completion tokens per call, for the dry-run estimate only")
    args = ap.parse_args(argv)

    blocks: list[dict[str, Any]] = []
    for tid in [t.strip() for t in args.tasks.split(",") if t.strip()]:
        blocks.append(load_task_questions(resolve_task_dir(tid)))
    if args.acon:
        blocks.extend(load_acon_items(args.acon))
    if not blocks:
        ap.error("nothing to ask: give --tasks and/or --acon")

    if args.dry_run:
        n = 0
        n_own = 0
        for b in blocks:
            hits = gold_hits_in_prompts(b)
            own = len({h["prompt_key"] for h in hits if h["same_question"]})
            n_own += own
            print(f"### {b['task_id']}  ({len(b['questions'])} questions, gold from {b['gold_source']}, "
                  f"questions from {b.get('question_source')}, normaliser {b['normaliser']}, "
                  f"prompts with their own gold value {own})")
            for q in b["questions"]:
                n += 1
                print(json.dumps(build_messages(q["question"]), ensure_ascii=False))
        inv = inventory(blocks, samples=args.samples, price_model=args.price_model,
                        price_table=args.price_table, completion_tokens_per_call=args.completion_tokens)
        print(format_inventory(inv))
        print(f"[dry-run] {n} prompts x {max(1, args.samples)} samples; "
              f"{n_own} prompts carry their own gold value; no call made")
        if args.inventory:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            payload = {"stamp": stamp, "argv": list(argv if argv is not None else sys.argv[1:]),
                       "system_prompt": SYSTEM_PROMPT, "n_prompts": n,
                       "n_prompts_with_own_gold": n_own,
                       "gold_hits": [dict(h, task_id=b["task_id"]) for b in blocks
                                     for h in gold_hits_in_prompts(b)],
                       **inv}
            Path(args.inventory).parent.mkdir(parents=True, exist_ok=True)
            Path(args.inventory).write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
            print("wrote", args.inventory)
        else:
            print("[dry-run] nothing written")
        return 0

    from harness.env import load_config, load_dotenv  # noqa: WPS433
    from harness.llm import LLMClient  # noqa: WPS433

    load_dotenv()
    cfg = load_config(args.config)
    client = LLMClient.from_config(cfg)
    print(f"model={client.model} base_url={cfg['model'].get('base_url')} temperature={client.temperature} "
          f"max_tokens={client.max_tokens}")
    result = run_floor(blocks, client, samples=args.samples)
    print(format_table(result))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload = {
        "stamp": stamp,
        "model": client.model,
        "base_url": cfg["model"].get("base_url"),
        "temperature": client.temperature,
        "max_tokens": client.max_tokens,
        "config": str(args.config) if args.config else "configs/default.yaml",
        "system_prompt": SYSTEM_PROMPT,
        "samples": max(1, args.samples),
        **result,
    }
    outp = args.out or (ROOT / "analysis" / f"parametric_floor_{stamp}.json")
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print("wrote", outp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
