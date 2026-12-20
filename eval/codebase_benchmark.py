"""Matched Codebase Chat experiment with fixed questions and source-level scoring."""

from __future__ import annotations

import argparse
import json
import os
import re
from collections import defaultdict
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

from demo import codebase
from demo.codebase_arithmetic import arithmetic_error
from demo.codebase_jev import JEV_MODEL, try_jev_lookup
from eval.jev_head_to_head import BenchmarkClient
from eval.jev_quality import Case, NON_RUPEE_AMOUNT, grade, load_upload

ARMS = ("C0", "C1", "C4", "C8", "Jev")
LIVE_ARMS = ("C0", "C1", "C4", "C8", "Website", "Website+Jev")
PAGES = ("local_python_executor.py", "env.py", "eval_main.py", "analysis_utils.py")
READ_PAGES = f"Read lines 1 to 120 of each of {', '.join(PAGES)}. "


def value(label: str, number: int) -> tuple[str, str]:
    alternatives = label.replace(" ", r"[ _-]")
    number_pattern = r"(?:0|zero)" if number == 0 else str(number)
    return (f"{label} {number}",
            rf"\b(?:{alternatives})\b[\s:|=–—-]*(?:(?:is|was|of)\s+)?[₹]?\s*(?:rs\.?\s*)?{number_pattern}\b")


CASES = (
    Case("delivery-charge", "single", "campus-cafe",
         "What is the cafe's standard delivery fee as declared in rules.py?",
         (("delivery fee 45", r"\b45\b"),), (("rules.py", 3),), (NON_RUPEE_AMOUNT,)),
    Case("evaluation-output", "single", "acon-source",
         "What literal is assigned to DEFAULT_OUTPUT_SUBDIR in eval_main.py?",
         (("literal outputs", r"\boutputs\b"),), (("eval_main.py", 22),)),
    Case("loan-limits", "compound", "library-loans",
         "What upper bound is declared for open loans in rules.mjs? What late-fee cap is declared in rules.mjs?",
         (("open-loan limit", r"\b3\b"), ("late-fee cap", r"\b100\b")), (("rules.mjs", 1), ("rules.mjs", 2))),
    Case("executor-and-eval", "compound", "acon-source",
         "What is the declared value of TIMEOUT_DURATION in env.py? What is the declared DEFAULT_TAG in eval_main.py?",
         (("timeout 30", r"\b30\b"), ("tag test", r"\btest\b")), (("env.py", 22), ("eval_main.py", 20))),
    Case("cafe-threshold-equality", "reasoning", "campus-cafe",
         "A guest orders two lattes and one sandwich for delivery. Give the subtotal, delivery fee, "
         "and total. Explain which side of the free-delivery boundary this order is on. Cite the relevant code.",
         (value("subtotal", 600), value("delivery fee", 0), value("total", 600)),
         (("menu.json", 2), ("menu.json", 4), ("pricing.py", 26), ("rules.py", 2)),
         (NON_RUPEE_AMOUNT,)),
    Case("shuttle-waitlist", "reasoning", "campus-shuttle",
         "Four people request the PURPLE shuttle when four seats are already taken. What booking "
         "status is returned and by how many seats is the request short? Cite the route data and the check.",
         (("waitlist status", r"\bwaitlist(?:ed)?\b"),
          ("short by two", r"\b(?:short(?:_by| by)|missing|need(?:s|ed)?)\W*(?:2|two)\b|"
           r"\b(?:2|two)\s+(?:(?:more|additional|extra)\s+seats|seats\s+short)\b")),
         (("routes.csv", 6), ("booking.py", 16))),
    Case("checkout-at-cap", "reasoning", "library-loans",
         "A borrower with exactly three active loans tries to check out the USB microphone. "
         "What are the approved and reason fields returned by checkout? Cite the comparison and its configured limit.",
         (("approved false", r"\bapproved\b\W*false\b"), ("reason active_loan_limit", r"\bactive_loan_limit\b")),
         (("loans.mjs", 31), ("rules.mjs", 1))),
    Case("long-read-settings", "long", "acon-source", READ_PAGES +
         "Report the exact declarations DEFAULT_MAX_LEN_OUTPUT, ACTION_EXEC, DEFAULT_TAG, and CACHE_SCHEMA_VERSION. "
         "Cite the line for each value.",
         (("max output 50000", r"\b50000\b"), ("action", r"\baction_is_effective\b"),
          ("tag test", r"\btest\b"), ("schema v2.2", r"\bv2\.2\b")),
         (("local_python_executor.py", 75), ("env.py", 23), ("eval_main.py", 20), ("analysis_utils.py", 44)),
         max_citation_span=8),
    Case("long-read-limits", "long", "acon-source", READ_PAGES +
         "Report the exact declarations MAX_WHILE_ITERATIONS, TIMEOUT_DURATION, DEFAULT_RESULT_DIR, and "
         "CACHE_SCHEMA_VERSION. Cite the line for each value.",
         (("while limit 1000000", r"\b1000000\b"), ("timeout 30", r"\b30\b"),
          ("relative directory", r"\./results\b"), ("schema v2.2", r"\bv2\.2\b")),
         (("local_python_executor.py", 77), ("env.py", 22), ("eval_main.py", 21), ("analysis_utils.py", 44)),
         max_citation_span=8),
)


def canonical_citations(answer: str) -> str:
    """Expand line-only labels when the answer identifies exactly one source file."""
    files = set(re.findall(r"\b[\w.-]+\.(?:py|mjs|js|ts|json|csv)\b", answer))
    if len(files) != 1:
        return answer
    (filename,) = files
    return re.sub(
        r"\blines?\s+(\d+(?:[ \t]*[-–—‐‑][ \t]*\d+)?)\b",
        lambda match: f"{filename}:{match[1]}",
        answer,
        flags=re.I,
    )


def score(case: Case, result: dict) -> list[str]:
    if not result.get("answer"):
        return []
    rubric = replace(case, kind="lookup") if case.kind in {"single", "compound"} else case
    text = canonical_citations(result["answer"])
    # A labelled, fully numeric calculation also states its result. The separate
    # arithmetic check below still evaluates the original, unmodified string.
    text = re.sub(r"(?i)(\b[\w -]{1,32}\s*[:=]\s*)[\x60*]*\d+(?:[ \t]*[+\-−×*/][ \t]*\d+)+[ \t]*=[ \t]*(\d+)\b",
                  r"\1\2", text)
    issues = grade(rubric, dict(result, answer=text))
    if arithmetic_error(result["answer"]):
        issues.append("incorrect or contradictory arithmetic")
    for name, line in case.refs:
        if not name.endswith(".csv") or sum(p == name for p, _ in case.refs) != 1:
            continue
        rows = re.findall(re.escape(name) + r":(\d+)(?![\d–-])", result["answer"])
        if any(int(n) not in (1, line) for n in rows):
            issues.append(f"extra conflicting row for {name}")
    if case.kind == "long":
        for filename in PAGES:
            if len(set(result["read_lines"].get(filename, ())) & set(range(1, 121))) != 120:
                issues.append(f"unread requested page in {filename}")
    return issues


def rescore(row: dict) -> dict:
    """Apply the current citation parser uniformly to the preserved raw output."""
    if not row["answer"]:
        return row
    case = next(case for case in CASES if case.name == row["case"])
    issues = score(case, row)
    return dict(row, issues=issues, outcome="incorrect" if issues else "pass")


def workspace(case: Case, root: Path) -> str:
    kind, upload = load_upload(case)
    codebase.import_files(root, codebase.upload_parts(kind, upload))
    return sha256(upload).hexdigest()


class MeasuredClient(BenchmarkClient):
    def __init__(self, client):
        super().__init__(client)
        self.peak = 0

    def complete(self, messages, tools=None, *, attempts=1):
        response = super().complete(messages, tools, attempts=attempts)
        self.peak = max(self.peak, response.prompt_tokens)
        return response


def run_case(case: Case, arm: str, root: Path, client, cfg: dict, key: str) -> dict:
    started = monotonic()
    before = client.usage_ledger.copy()
    measured = MeasuredClient(client)
    read_lines: dict[str, set[int]] = defaultdict(set)
    lookup, result, progress = {}, {}, {}
    failure = None
    read_file = codebase.CodeTools.read_file
    snapshot = codebase.answer_from_snapshot

    def traced_read(tools, path, offset=1, limit=120):
        text = read_file(tools, path, offset, limit)
        read_lines[Path(path).name].update(int(n) for n in re.findall(r"^(\d+)\|", text, re.M))
        return text

    def traced_snapshot(client, key, question, observed, report, **kwargs):
        for path, lines in observed.items():
            read_lines[Path(path).name].update(lines)
        return snapshot(client, key, question, observed, report, **kwargs)

    use_jev = arm in {"Jev", "Website+Jev"}
    live = arm in {"Website", "Website+Jev"}
    try:
        if use_jev:
            lookup = try_jev_lookup(key, root, case.question, [])
        if lookup.get("answer"):
            result = lookup
        else:
            with patch.object(codebase.CodeTools, "read_file", traced_read), \
                 patch.object(codebase, "answer_from_snapshot", traced_snapshot):
                result = codebase.answer_question(
                    measured, cfg, root, case.question, [], lambda *args: None,
                    policy_name="C4" if live or use_jev else arm, review_key=key if use_jev else "",
                    file_chat=live,
                    review_update=progress.update,
                )
    except codebase.ChatError as exc:
        failure = {"type": type(exc).__name__, "http_status": None}
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        if status is None and type(exc).__name__ not in {"APITimeoutError", "APIConnectionError"}:
            raise
        failure = {"type": type(exc).__name__, "http_status": status}
    result = result or progress
    usage = {k: client.usage_ledger[k] - before[k] for k in ("calls", "prompt_tokens", "completion_tokens")}
    review_tokens = result.get("jev_tokens", 0) if result is not lookup else 0
    review_calls = result.get("jev_calls", 0) if result is not lookup else 0
    decision_tokens = lookup.get("jev_tokens", 0) + review_tokens
    row = {
        "case": case.name, "category": case.kind, "project": case.project, "arm": arm,
        "elapsed_s": round(monotonic() - started, 3), "base_model_calls": usage["calls"],
        "jev_calls": lookup.get("jev_calls", 0) + review_calls, "jev_tokens": decision_tokens,
        "peak_agent_prompt": result.get("peak_tokens", 0),
        "peak_base_prompt": measured.peak, "compactions": result.get("compactions", 0),
        "base_model_tokens": usage["prompt_tokens"] + usage["completion_tokens"],
        "total_tokens": usage["prompt_tokens"] + usage["completion_tokens"] + decision_tokens,
        "lookup_status": lookup.get("lookup_status"), "review_status": result.get("review_status"),
        "review_reason": result.get("review_reason"), "repair_calls": result.get("repair_calls", 0),
        "review_scope": result.get("review_scope"), "review_score": result.get("review_score"),
        "source_mode": result.get("source_mode"), "failure": failure, "answer": result.get("answer"),
        "sources": result.get("sources", []),
        "read_lines": {name: sorted(numbers) for name, numbers in read_lines.items()},
    }
    row["issues"] = score(case, row)
    row["outcome"] = ("incorrect" if row["issues"] else "pass") if row["answer"] else (
        "provider_error" if failure and failure["type"] != "ChatError" else "withheld")
    return row


def run(output: Path, arms: tuple[str, ...], cases: tuple[Case, ...], *, live: bool = False):
    client, cfg = codebase.create_client(live=live)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    try:
        if any(arm.endswith("Jev") for arm in arms) and not key:
            raise SystemExit("Set OPENROUTER_API_KEY to run the Jev arm.")
        with output.open("x", encoding="utf-8") as handle:
            sources = [Path(__file__), *sorted(Path(codebase.__file__).parent.glob("codebase*.py"))]
            handle.write(json.dumps({"type": "protocol", "arms": arms, "cases": [asdict(c) for c in cases],
                                     "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
                                     "base_model": client.model, "jev_model": JEV_MODEL,
                                     "temperature": client.temperature, "max_output_tokens": client.max_tokens,
                                     "max_agent_turns": codebase.MAX_TURNS}) + "\n")
            handle.flush()
            for index, case in enumerate(cases):
                with TemporaryDirectory(prefix="ascc-matched-") as tmp:
                    root = Path(tmp)
                    upload_hash = workspace(case, root)
                    pivot = index % len(arms)
                    for arm in arms[pivot:] + arms[:pivot]:
                        row = run_case(case, arm, root, client, cfg, key)
                        row["upload_sha256"] = upload_hash
                        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                        handle.flush()
                        print(case.name, arm, row["outcome"], row["total_tokens"], row["elapsed_s"],
                              row["compactions"], row["issues"], flush=True)
    finally:
        client.client.close()


def summary(rows):
    out = {}
    for arm in dict.fromkeys(ARMS + LIVE_ARMS):
        group = [row for row in rows if row["arm"] == arm]
        if group:
            out[arm] = {
                "cases": len(group),
                **{label: sum(row["outcome"] == label for row in group)
                   for label in ("pass", "incorrect", "withheld", "provider_error")},
                "tokens": sum(row["total_tokens"] for row in group),
                "base_calls": sum(row["base_model_calls"] for row in group),
                "jev_calls": sum(row["jev_calls"] for row in group),
                "median_seconds": median(row["elapsed_s"] for row in group),
                "max_prompt": max(row["peak_base_prompt"] for row in group),
                "compactions": sum(row["compactions"] for row in group),
            }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--summarize", type=Path)
    parser.add_argument("--arm", action="append", choices=ARMS)
    parser.add_argument("--live-comparison", action="store_true",
                        help="Use the live website model for four tool baselines and both website routes.")
    parser.add_argument("--website-only", action="store_true",
                        help="Repeat both website routes with the current website model.")
    parser.add_argument("--case", action="append", choices=[case.name for case in CASES])
    options = parser.parse_args()
    if options.summarize:
        rows = [json.loads(line) for line in options.summarize.read_text(encoding="utf-8").splitlines()]
        print(json.dumps(summary([rescore(row) for row in rows if "arm" in row]), indent=2))
    else:
        if sum(map(bool, (options.arm, options.live_comparison, options.website_only))) > 1:
            parser.error("Choose only one of --arm, --live-comparison or --website-only.")
        arms = LIVE_ARMS if options.live_comparison else LIVE_ARMS[-2:] if options.website_only else tuple(options.arm or ARMS)
        run(options.output, arms, tuple(c for c in CASES if not options.case or c.name in options.case),
            live=options.live_comparison or options.website_only)


if __name__ == "__main__":
    main()
