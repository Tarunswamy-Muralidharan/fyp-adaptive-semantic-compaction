"""Run five policies from the original routing-only Codebase Chat comparison.

Use eval.jev_quality to benchmark the current demo with answer verification.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from demo.codebase import ChatError, create_client, import_files, answer_question
from demo.codebase_jev import JEV_MODEL, try_jev_lookup
from harness.env import ROOT

ARMS = ("C0", "C1", "C4", "C8", "C4+Jev")
CASES = (
    ("library-limit", "lookup", "library-loans",
     "What is the maximum number of open loans specified in the rules module?",
     "3, with the declaration at rules.mjs:1."),
    ("cafe-discount", "lookup", "campus-cafe",
     "What percentage discount is defined for cafe members?",
     "10%, with the declaration at rules.py:1."),
    ("shuttle-weekend", "lookup", "campus-shuttle",
     "What value does the fare source set for its weekend surcharge?",
     "10, with the declaration at fares.py:4."),
    ("cafe-delivery", "reasoning", "campus-cafe",
     "What's the total for a member ordering 645 worth of items for delivery?",
     "626. Discount 64, subtotal after discount 581, delivery 45. Cite pricing.py and rules.py."),
    ("shuttle-booking", "reasoning", "campus-shuttle",
     "Two students want the GREEN shuttle at the weekend. One seat is already taken. Can they book, "
     "what do they pay, and how many seats remain? Trace it across the route data, fares, and booking code.",
     "Yes, 82 each, 164 total, one seat remains. Cite the route data, fares.py and booking.py."),
    ("library-fee", "reasoning", "library-loans",
     "If I return the USB microphone six days late, what fee do I owe and which rule determines the final amount?",
     "100. Equipment at 25 per day gives 150, then the 100 cap applies. Cite at least rules.mjs and loans.mjs."),
    ("acon-inventory", "longer source reads", "acon-source",
     "Read lines 1 to 120 of each of local_python_executor.py, env.py, eval_main.py and analysis_utils.py. "
     "Report the executor's operation and while-iteration limits, the environment timeout, "
     "the evaluation default model, and the cache schema version. Cite each declaration.",
     "10,000,000 and 1,000,000 in the executor, 30 in env.py, gpt-4o-2024-05-13 in eval_main.py, "
     "and v2.2 in analysis_utils.py. Inspect the requested pages."),
)


class BenchmarkClient:
    """Give all policies the same bounded retry budget for provider rate limits."""

    def __init__(self, client):
        self.client = client

    @property
    def temperature(self):
        return self.client.temperature

    @temperature.setter
    def temperature(self, value):
        self.client.temperature = value

    def complete(self, messages, tools=None, *, attempts=1):
        return self.client.complete(messages, tools, attempts=3)


def run_arm(client, cfg, root, question, arm, key):
    started = monotonic()
    before = dict(client.usage_ledger)
    lookup = {}
    result = {}
    error = None
    try:
        if arm == "C4+Jev":
            lookup = try_jev_lookup(key, root, question, [])
        if lookup.get("answer"):
            result = lookup
        else:
            result = answer_question(BenchmarkClient(client), cfg, root, question, [],
                                     lambda *args: None, policy_name="C4" if arm == "C4+Jev" else arm)
    except Exception as exc:
        error = {
            "type": type(exc).__name__,
            "http_status": getattr(exc, "status_code", None),
        }
        if isinstance(exc, ChatError):
            error["message"] = str(exc)
    elapsed = round(monotonic() - started, 3)
    usage = {field: client.usage_ledger[field] - before[field]
             for field in ("calls", "prompt_tokens", "completion_tokens")}
    return {
        "arm": arm, "elapsed_s": elapsed, "error": error,
        "answer": result.get("answer"), "sources": result.get("sources", []),
        "events": result.get("events", []), "compactions": result.get("compactions"),
        "peak_agent_prompt": result.get("peak_tokens"),
        "agent_model_calls": result.get("model_calls"),
        "base_model_calls": usage["calls"],
        "base_model_tokens": usage["prompt_tokens"] + usage["completion_tokens"],
        "jev_calls": lookup.get("jev_calls", 0), "jev_tokens": lookup.get("jev_tokens", 0),
        "jev_cost_usd": lookup.get("jev_cost"), "jev_status": lookup.get("lookup_status"),
        "total_tokens": usage["prompt_tokens"] + usage["completion_tokens"] + lookup.get("jev_tokens", 0),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New JSONL file for run results.")
    parser.add_argument("--retry-provider-errors", action="store_true",
                        help="Append one repeat per failed or unfinished cell after a provider interruption.")
    args = parser.parse_args()
    client, cfg = create_client()
    try:
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise SystemExit("Set OPENROUTER_API_KEY for the Jev arm.")
        previous = {}
        if args.retry_provider_errors:
            for line in args.output.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["base_model"] != client.model or row["jev_model"] != JEV_MODEL:
                    raise SystemExit("Retry with the same base model and Jev model as the original run.")
                previous[row["case"], row["arm"]] = row
        with args.output.open("a" if args.retry_provider_errors else "x", encoding="utf-8") as output:
            for index, (case, category, project, question, expected) in enumerate(CASES):
                if project == "acon-source":
                    source = ROOT / "tasks/T24_realcode/workspace/src"
                    files = sorted(source.glob("*.py"))
                else:
                    files = [ROOT / "examples" / "uploads" / f"{project}.zip"]
                with TemporaryDirectory(prefix="ascc-head-to-head-") as tmp:
                    workspace = Path(tmp)
                    import_files(workspace, [(file.name, file.read_bytes()) for file in files])
                    # Rotate order so each policy runs in different time slots.
                    for arm in ARMS[index % len(ARMS):] + ARMS[:index % len(ARMS)]:
                        earlier = previous.get((case, arm))
                        attempt = earlier.get("attempt", 1) + 1 if earlier else 1
                        if earlier:
                            error = earlier["error"] or {}
                            transient = error.get("http_status") in {429, 500, 502, 503, 504} or error.get("type") in {
                                "APIConnectionError", "APITimeoutError",
                            }
                            if attempt > 2 or not transient:
                                continue
                        result = run_arm(client, cfg, workspace, question, arm, key)
                        result.update(case=case, category=category, project=project, question=question, attempt=attempt,
                                      expected=expected, base_model=client.model, jev_model=JEV_MODEL,
                                      recorded_at=datetime.now(timezone.utc).isoformat())
                        output.write(json.dumps(result, ensure_ascii=False) + "\n")
                        output.flush()
                        print(case, arm, result["error"] or result["jev_status"] or "answered",
                              result["total_tokens"], f'{result["elapsed_s"]:.2f}s', flush=True)
    finally:
        client.client.close()


if __name__ == "__main__":
    main()
