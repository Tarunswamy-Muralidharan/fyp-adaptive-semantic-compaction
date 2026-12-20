"""Measure citation-complete compound lookups against the previous single-lookup route."""

from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from demo.codebase import CodebaseChats
from demo.codebase_jev import JEV_MODEL, try_jev_lookup
from eval.jev_quality import cited, live, normalize
from harness.env import ROOT, load_dotenv


@dataclass(frozen=True)
class Query:
    name: str
    project: str
    question: str
    expected: tuple[str, ...] = ()


QUERIES = (
    Query("cafe-rules", "campus-cafe",
          "What is the member discount percentage, and what is the free delivery threshold?",
          ("MEMBER_DISCOUNT_PERCENT", "FREE_DELIVERY_AT")),
    Query("cafe-costs", "campus-cafe",
          "What is the delivery fee set to? What is the free delivery threshold?",
          ("DELIVERY_FEE", "FREE_DELIVERY_AT")),
    Query("library-caps", "library-loans",
          "What is the maximum number of open loans, and what is the maximum late fee?",
          ("MAX_OPEN_LOANS", "MAX_LATE_FEE")),
    Query("shuttle-charges", "campus-shuttle",
          "What is the long trip surcharge? What is the weekend surcharge?",
          ("LONG_TRIP_SURCHARGE", "WEEKEND_SURCHARGE")),
    Query("shuttle-three", "campus-shuttle",
          "How many kilometers is the long trip threshold? What is the student discount percentage? What is the weekend surcharge?",
          ("LONG_TRIP_KM", "STUDENT_DISCOUNT_PERCENT", "WEEKEND_SURCHARGE")),
    Query("evaluation-settings", "acon-source",
          "Which model is declared as the default in eval_main.py? What is the DEFAULT_TAG in eval_main.py? What is the cache schema version in analysis_utils.py?",
          ("DEFAULT_MODEL", "DEFAULT_TAG", "CACHE_SCHEMA_VERSION")),
    Query("executor-settings", "acon-source",
          "What is the maximum number of while iterations? What is the value of TIMEOUT_DURATION in env.py?",
          ("MAX_WHILE_ITERATIONS", "TIMEOUT_DURATION")),
    Query("executor-limits", "acon-source",
          "What is MAX_OPERATIONS in local_python_executor.py? What is DEFAULT_MAX_LEN_OUTPUT in local_python_executor.py?",
          ("MAX_OPERATIONS", "DEFAULT_MAX_LEN_OUTPUT")),
    Query("discount-math", "campus-cafe",
          "What is the member discount percentage, and what is the delivery fee for a member order of 645?"),
    Query("missing-value", "campus-cafe",
          "What is DELIVERY_FEE, and what is PICKUP_FEE?"),
    Query("unit-conversion", "campus-shuttle",
          "What is the long trip threshold in miles? What is the weekend surcharge?"),
    Query("fee-assessment", "library-loans",
          "What is the maximum late fee, and what is the late fee for equipment after six days?"),
    Query("runtime-override", "acon-source",
          "What is the cache schema version? Which model runs if the default model is overridden on the command line?"),
    Query("repeated-obligation", "campus-cafe",
          "What is DELIVERY_FEE? What value is DELIVERY_FEE assigned?"),
    Query("comparison", "campus-shuttle",
          "What is the weekend surcharge, and which is larger, the long trip surcharge or weekend surcharge?"),
    Query("four-parts", "campus-shuttle",
          "What is LONG_TRIP_KM? What is LONG_TRIP_SURCHARGE? What is STUDENT_DISCOUNT_PERCENT? What is WEEKEND_SURCHARGE?"),
)

# Expected declarations and independently checked source line numbers.
GOLD = {
    "MEMBER_DISCOUNT_PERCENT": ("rules.py", 1, "10"),
    "FREE_DELIVERY_AT": ("rules.py", 2, "600"),
    "DELIVERY_FEE": ("rules.py", 3, "45"),
    "MAX_OPEN_LOANS": ("rules.mjs", 1, "3"),
    "MAX_LATE_FEE": ("rules.mjs", 2, "100"),
    "LONG_TRIP_KM": ("fares.py", 1, "10"),
    "LONG_TRIP_SURCHARGE": ("fares.py", 2, "15"),
    "STUDENT_DISCOUNT_PERCENT": ("fares.py", 3, "25"),
    "WEEKEND_SURCHARGE": ("fares.py", 4, "10"),
    "DEFAULT_MODEL": ("eval_main.py", 19, "'gpt-4o-2024-05-13'"),
    "DEFAULT_TAG": ("eval_main.py", 20, "'test'"),
    "CACHE_SCHEMA_VERSION": ("analysis_utils.py", 44, "'v2.2'"),
    "MAX_WHILE_ITERATIONS": ("local_python_executor.py", 77, "1000000"),
    "TIMEOUT_DURATION": ("env.py", 22, "30"),
    "MAX_OPERATIONS": ("local_python_executor.py", 76, "10000000"),
    "DEFAULT_MAX_LEN_OUTPUT": ("local_python_executor.py", 75, "50000"),
}


def workspace(project: str) -> Path:
    if project == "acon-source":
        return ROOT / "tasks/T24_realcode/workspace/src"
    return ROOT / "examples/projects" / project


def route_result(query: Query, key: str, *, batch: bool) -> dict:
    started = perf_counter()
    result = try_jev_lookup(key, workspace(query.project), query.question, [], allow_batch=batch)
    correct = False
    if result["answer"] and len(result["sources"]) == len(query.expected):
        correct = all(
            source["path"].rsplit("/", 1)[-1] == GOLD[name][0] and source["start"] == GOLD[name][1]
            and f"defines {name} as {GOLD[name][2]} in" in result["answer"]
            for name, source in zip(query.expected, result["sources"])
        )
    return {
        "case": query.name, "project": query.project, "question": query.question, "expected": query.expected,
        "route": "batch" if batch else "single", "elapsed_s": round(perf_counter() - started, 3),
        "outcome": "correct" if correct else "overrouted" if result["answer"] else "deferred",
        **result,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--live-baseline", action="store_true", help="Run the previous full workflow on supported cases.")
    args = parser.parse_args()
    load_dotenv(repo_only=True)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY to run live decisions.")
    rows = []
    baseline = []
    improved = []
    with args.output.open("x", encoding="utf-8") as output:
        for query in QUERIES:
            for batch in (False, True):
                row = route_result(query, key, batch=batch)
                rows.append(row)
                print(query.name, row["route"], row["outcome"], row["total_tokens"], row["jev_score"], flush=True)
        if args.live_baseline:
            def single(key, root, question, previous):
                return try_jev_lookup(key, root, question, previous, allow_batch=False)
            chats = CodebaseChats()
            for query in QUERIES:
                if query.expected:
                    with patch("demo.codebase.try_jev_lookup", single):
                        row = live(chats, query, "C4+Jev")
                    baseline.append({"graded": live_correct(query, row), **row})
                    print(query.name, "previous live", row["status"], row.get("total_tokens", 0), flush=True)
                    row = live(chats, query, "C4+Jev")
                    improved.append({"graded": live_correct(query, row), **row})
                    print(query.name, "batch live", row["status"], row.get("total_tokens", 0), flush=True)
        json.dump({"model": JEV_MODEL, "routing": rows, "previous_live": baseline, "batch_live": improved},
                  output, ensure_ascii=False, indent=2)
        output.write("\n")


def live_correct(query: Query, row: dict) -> bool:
    answer = normalize(row.get("answer") or "")
    return all(
        re.search(r"(?<![\w.])" + re.escape(value.strip("'")) + r"(?![\w.])", answer)
        and cited(answer, filename, line, 16)
        and any(item["path"].rsplit("/", 1)[-1] == filename and item["start"] <= line <= item["end"]
                for item in row.get("sources", []))
        for filename, line, value in (GOLD[name] for name in query.expected)
    )


if __name__ == "__main__":
    main()
