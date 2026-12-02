"""Compare Jev with literal-search baselines on public codebase examples.

Run from the repository root with an OPENROUTER_API_KEY using:
    python -m eval.jev_codebase
"""
import os
import re
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from time import perf_counter

from demo.codebase_jev import literal_candidates, try_jev_lookup
from harness.env import ROOT, load_dotenv

PROJECTS = {name: ROOT / "examples" / "projects" / name
            for name in ("campus-cafe", "campus-shuttle", "library-loans")}
PROJECTS["acon"] = ROOT / "tasks/T24_realcode/workspace/src"
PROJECTS["compactor"] = ROOT / "compactor"
PROJECTS["harness"] = ROOT / "harness"

# Expected declaration names, or None when a single declaration cannot answer.
PILOT = [
    ("campus-cafe", "What percentage discount is defined for cafe members?", "MEMBER_DISCOUNT_PERCENT"),
    ("campus-cafe", "In the cafe rules, what amount qualifies for free delivery?", "FREE_DELIVERY_AT"),
    ("campus-cafe", "How much is the standard delivery fee defined as in the source?", "DELIVERY_FEE"),
    ("campus-shuttle", "What distance in kilometers is defined as the long trip cutoff?", "LONG_TRIP_KM"),
    ("campus-shuttle", "What rate is set for the discount for students?", "STUDENT_DISCOUNT_PERCENT"),
    ("campus-shuttle", "How much is the long trip surcharge in the fare constants?", "LONG_TRIP_SURCHARGE"),
    ("campus-shuttle", "What value does the fare source set for its weekend surcharge?", "WEEKEND_SURCHARGE"),
    ("library-loans", "What is the maximum number of open loans specified in the rules module?", "MAX_OPEN_LOANS"),
    ("library-loans", "What cap is defined for the late fee?", "MAX_LATE_FEE"),
    ("acon", "What is the literal configured for the cache schema version?", "CACHE_SCHEMA_VERSION"),
    ("acon", "What duration is defined for the timeout in the environment module?", "TIMEOUT_DURATION"),
    ("acon", "Which model does the evaluation entry point declare as the default?", "DEFAULT_MODEL"),
    ("acon", "What is the default result directory configured in the evaluation script?", "DEFAULT_RESULT_DIR"),
    ("acon", "What maximum number of operations is defined in the executor?", "MAX_OPERATIONS"),
    ("acon", "What is the configured maximum number of while iterations?", "MAX_WHILE_ITERATIONS"),
    ("acon", "What string literal is assigned to ACTION_EXEC?", "ACTION_EXEC"),
    ("campus-cafe", "What value is assigned to DELIVERY_FEE?", "DELIVERY_FEE"),
    ("library-loans", "What literal is MAX_LATE_FEE set to?", "MAX_LATE_FEE"),
    ("campus-cafe", "What's the total for a member ordering 645 worth of items for delivery?", None),
    ("campus-cafe", "What are the delivery fee and the free delivery threshold?", None),
    ("campus-cafe", "Does the delivery rule check the original amount or the amount after the member discount?", None),
    ("campus-cafe", "What is the pickup handling fee?", None),
    ("campus-shuttle", "If a student books on a weekend, how do the two fare adjustments combine?", None),
    ("campus-shuttle", "Can you explain what the surcharge does and when it applies?", None),
    ("library-loans", "What per-day late fee does each type of loan incur?", None),
    ("library-loans", "At exactly the maximum open loans, when can a borrower get a new loan?", None),
    ("acon", "What happens when the timeout is reached?", None),
    ("acon", "Do environment overrides change the actual default model used at runtime?", None),
    ("acon", "Compare MAX_OPERATIONS and MAX_WHILE_ITERATIONS and explain which trips first.", None),
    ("acon", "Why was the cache schema version changed?", None),
]

HELD_OUT = [
    ("compactor", "What is the declared ACON threshold value?", "ACON_THRESHOLD"),
    ("compactor", "Which summary rule string is declared for ACON?", "ACON_SUMMARY_RULE"),
    ("compactor", "How many last turns is ACON configured to preserve?", "ACON_PRESERVE_LAST_K_TURNS"),
    ("compactor", "Which parse keyword does the port declare for ACON?", "ACON_PARSE_KEYWORD"),
    ("harness", "What number of seconds is assigned to the shell timeout constant?", "SHELL_TIMEOUT"),
    ("harness", "Which character limit does MAX_TOOL_CHARS declare?", "MAX_TOOL_CHARS"),
    ("acon", "What value does the executor declare for MAX_LENGTH_TRUNCATE_CONTENT?", "MAX_LENGTH_TRUNCATE_CONTENT"),
    ("acon", "Which output subdirectory is declared as the default by the evaluation script?", "DEFAULT_OUTPUT_SUBDIR"),
    ("campus-shuttle", "How large is the student discount percentage constant?", "STUDENT_DISCOUNT_PERCENT"),
    ("library-loans", "What numeric cap is set for concurrently open loans in the rules?", "MAX_OPEN_LOANS"),
    ("compactor", "Will the ACON threshold trigger before or after the current message is appended?", None),
    ("compactor", "How does the ACON summary rule handle errors in the summarizer output?", None),
    ("harness", "How many characters will the read tool return if ASCC_READ_CHARS is 12000?", None),
    ("harness", "Why was SHELL_TIMEOUT chosen?", None),
    ("acon", "What decides whether the output is truncated in the middle or at the end?", None),
    ("acon", "Does the cache schema version also affect where cached results are stored?", None),
    ("campus-shuttle", "What's the weekend surcharge if the traveler is a student booking an 11 km trip?", None),
    ("campus-shuttle", "Is the long trip surcharge added before or after the weekend surcharge?", None),
    ("campus-cafe", "Do I always get free delivery if I pay with a cafe member account?", None),
    ("library-loans", "If someone has two loans and places another, is it denied?", None),
]


def measure(key, row):
    project, question, expected = row
    candidates = literal_candidates(PROJECTS[project], question)
    exact = [fact.name for fact in candidates if re.search(rf"\b{re.escape(fact.name)}\b", question, re.I)]
    start = perf_counter()
    result = try_jev_lookup(key, PROJECTS[project], question, [])
    elapsed = perf_counter() - start
    picked = next((fact.name for fact in candidates if result["sources"] == [fact.source()]), None)
    return {
        "question": question,
        "expected": expected,
        "top-ranked": candidates[0].name if candidates else None,
        "exact symbol": exact[0] if len(exact) == 1 else None,
        "Jev": picked,
        "result": result,
        "elapsed": elapsed,
    }


def report(key, name, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda row: measure(key, row), cases))
    print(f"{name} ({len(rows)} questions)", flush=True)
    for mode in ("top-ranked", "exact symbol", "Jev"):
        correct = sum(row[mode] is not None and row[mode] == row["expected"] for row in rows)
        wrong = sum(row[mode] is not None and row[mode] != row["expected"] for row in rows)
        print(f"  {mode}: {correct} correct answers, {wrong} wrong answers, {len(rows) - correct - wrong} deferred")
    for row in rows:
        if row["Jev"] != row["expected"]:
            print(f'  {row["question"]} Expected {row["expected"]}, got {row["Jev"]}.')
    measured = [row for row in rows if row["result"]["jev_score"] is not None]
    if measured:
        cost = sum(row["result"]["jev_cost"] or 0 for row in measured)
        tokens = sum(row["result"]["jev_tokens"] for row in measured)
        print(f'  {len(measured)} provider decisions, median {median(row["elapsed"] for row in measured):.2f}s, '
              f'{tokens:,} tokens, {cost:.6f} USD reported cost')
    unavailable = sum(row["result"]["lookup_status"] == "unavailable" for row in rows)
    if unavailable:
        print(f"  {unavailable} provider calls failed.")


def main():
    load_dotenv(repo_only=True)
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY to run the live Jev benchmark.")
    report(key, "Pilot", PILOT)
    report(key, "Held-out", HELD_OUT)


if __name__ == "__main__":
    main()
