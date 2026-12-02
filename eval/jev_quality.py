"""Grade the Jev chat routes against source-derived facts and citations.

Live mode uses a fresh upload and the production chat's first-question route
for each cell. Offline mode grades recorded chats without a provider request.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from time import monotonic, sleep

from demo.codebase import CodebaseChats
from eval.jev_head_to_head import CASES as ORIGINAL_QUESTIONS
from harness.env import ROOT

NON_RUPEE_AMOUNT = ("unsupported currency unit",
                    r"[$€£¥]\s*\d|\b(?:usd|eur|gbp|jpy)\s*\d|"
                    r"\b(?:\d+|presumably|likely|probably|assumed to be)\s+"
                    r"(?:(?:us )?dollars?|euros?|pounds?|yen|usd|eur|gbp|jpy)\b")
UNSPECIFIED_CURRENCY_AMOUNT = (
    "unsupported currency unit",
    NON_RUPEE_AMOUNT[1] + r"|₹\s*\d|\b(?:inr|rs\.?)\s*\d|"
    r"\b(?:\d+|presumably|likely|probably|assumed to be)\s+(?:rupees?|inr)\b",
)
SEARCH_SPECULATION = ("incorrect search behavior", r"\b(?:grep|search)\b[^.\n]{0,100}\bcase-sensitive\b")


@dataclass(frozen=True)
class Case:
    name: str
    kind: str
    project: str
    question: str
    required: tuple[tuple[str, str], ...]
    refs: tuple[tuple[str, int], ...]
    forbidden: tuple[tuple[str, str], ...] = ()
    max_citation_span: int = 35


def original(name, required, refs, forbidden=(), *, max_span=35):
    _, kind, project, question, _ = next(row for row in ORIGINAL_QUESTIONS if row[0] == name)
    return Case(name, kind, project, question, required, refs, forbidden, max_span)


# The known scenarios come from the example projects; numbers/rules follow the
# source and the numbered citation target marks where that evidence is present.
ORIGINAL = (
    original("library-limit", (("three loans", r"(?<!\d)3(?!\d)|\bthree\b"),), (("rules.mjs", 1),)),
    original("cafe-discount", (("ten percent", r"(?<!\d)10(?!\d)|\bten\b"),), (("rules.py", 1),)),
    original("shuttle-weekend", (("surcharge of ten", r"(?<!\d)10(?!\d)|\bten\b"),), (("fares.py", 4),)),
    original(
        "cafe-delivery",
        (("member discount of 64", r"\b64\b"), ("discounted subtotal of 581", r"\b581\b"),
         ("delivery fee of 45", r"\b45\b"), ("total of 626", r"\b626\b")),
        (("rules.py", 1), ("pricing.py", 26)),
        (("incorrect discount of 61", r"\bdiscount\b[^\n]{0,30}\b61\b"), NON_RUPEE_AMOUNT),
    ),
    original(
        "shuttle-booking",
        (("booking confirmed", r"\b(?:confirmed|can book|can be booked|enough seats|yes)\b"),
         ("student discount applied", r"\bstudent\b[^\n]{0,50}\bdiscount\b|\bdiscount\b[^\n]{0,40}\bstudent\b"),
         ("per-person fare 82", r"\b82\b"), ("two-person total 164", r"\b164\b"),
         ("one seat remains", r"\b(?:1|one)\s+(?:free\s+|remaining\s+)?seats?\b|"
          r"\bseats?[_ ](?:left|remain\w*)\b[^\n]{0,40}(?:=|\||:)[ \t]*(?:1|one)\b")),
        (("routes.csv", 3), ("fares.py", 12), ("booking.py", 18)),
        (("un-discounted fare", r"\b(?:105|210)\b"),
         ("discount omitted", r"\b(?:no|without)\s+(?:the\s+)?student discount\b"),
         ("incorrect route field", r"""["']route["']\s*[:=]\s*["']green["']"""), NON_RUPEE_AMOUNT, SEARCH_SPECULATION),
    ),
    original(
        "library-fee",
        (("fee capped at 100", r"\b100\b"), ("explains the cap", r"\bcap(?:ped|s)?\b|\bmax_late_fee\b")),
        (("rules.mjs", 2), ("loans.mjs", 44)),
        (("conflicting final fee", r"\b(?:you (?:owe|would owe|pay)|fee (?:you owe|due|owed)|"
          r"fee you owe|the (?:final |total |late )?fee (?:is|of)|final (?:amount|fee)|you would pay)"
          r"[^\d\n]{0,28}(?:25|75|150)\b"), UNSPECIFIED_CURRENCY_AMOUNT),
    ),
    original(
        "acon-inventory",
        (("operation limit", r"\b10000000\b"), ("iteration limit", r"\b1000000\b"),
         ("environment timeout", r"\b30\b"), ("default model", r"\bgpt-4o-2024-05-13\b"),
         ("cache version", r"\bv2\.2\b")),
        (("local_python_executor.py", 76), ("local_python_executor.py", 77), ("env.py", 22),
         ("eval_main.py", 19), ("analysis_utils.py", 44)),
        max_span=8,
    ),
)

HELD_OUT = (
    Case("eval-tag", "lookup", "acon-source", "What literal text is assigned to DEFAULT_TAG in eval_main.py?",
         (("default tag is test", r"\btest\b"),), (("eval_main.py", 20),)),
    Case("library-fee-cap", "lookup", "library-loans",
         "What upper bound does rules.mjs declare for the total fee per late return?",
         (("fee cap of 100", r"(?<!\d)100(?!\d)"),), (("rules.mjs", 2),), (UNSPECIFIED_CURRENCY_AMOUNT,)),
    Case("shuttle-long-surcharge", "lookup", "campus-shuttle",
         "What integer does the fare file declare as the surcharge for a long trip?",
         (("long-trip surcharge of 15", r"(?<!\d)15(?!\d)"),), (("fares.py", 2),)),
    Case("cafe-guest-delivery", "reasoning", "campus-cafe",
         "A guest orders one latte, one sandwich, and two teas for delivery. What are the subtotal, delivery fee, "
         "and final bill? Explain the free delivery rule and cite all source files used.",
         (("subtotal of 580", r"\b580\b"), ("fee of 45", r"\b45\b"), ("total of 625", r"\b625\b"),
          ("threshold of 600", r"\b600\b")),
         (("menu.json", 5), ("pricing.py", 26), ("rules.py", 2)),
         (("member discount for a guest", r"\b(?:discount|deduct\w*)\b[^\n]{0,25}\b58\b"), NON_RUPEE_AMOUNT)),
    Case("shuttle-orange-weekend", "reasoning", "campus-shuttle",
         "A non-student rider books one seat on the ORANGE shuttle on a weekend. Two seats are already taken. "
         "Does the long-trip surcharge apply, what does the rider pay, and how many seats remain? Cite the code and route data.",
         (("fare of 80", r"\b80\b"), ("five seats left", r"\b(?:5|five)\s+(?:free\s+|remaining\s+)?seats?\b|"
           r"\bseats?[_ ](?:left|remain\w*)\b\W*(?:5|five)\b"),
          ("no long-trip surcharge", r"\b(?:no|not|doesn.t|never|without)\b[^\n.]{0,55}long.trip\b|"
           r"\blong.trip\b[^\n.]{0,55}\b(?:not|doesn.t|none|does not|doesn.t|no|0)\b")),
         (("routes.csv", 4), ("fares.py", 9), ("fares.py", 14), ("booking.py", 24)),
         (("incorrect long-trip fare", r"\b(?:95|85)\b[^\n]{0,15}\b(?:per person|per rider|total)\b"),
          NON_RUPEE_AMOUNT, SEARCH_SPECULATION)),
    Case("library-projector-two-days", "reasoning", "library-loans",
         "I return the Portable projector exactly two days late. How much is the actual late fee, and does "
         "the cap change it? Cite the item data, fee rule, and calculation.",
         (("actual fee of 50", r"\b50\b"), ("equipment fee 25 per day", r"\b25\b"), ("mentions cap", r"\b100\b"),
          ("cap does not change it", r"\b(?:cap\b[^\n.]{0,75}\b(?:does not|doesn.t|not|no effect)|"
           r"(?:below|under|less than)\b[^\n.]{0,30}\b(?:cap|100)|min\s*\(\s*(?:50\s*,\s*100|100\s*,\s*50)\s*\))")),
         (("catalog.json", 5), ("rules.mjs", 6), ("loans.mjs", 44)),
         (("conflicting actual fee", r"\b(?:you (?:owe|pay)|(?:actual|final|total) (?:late )?fee|fee you owe)"
           r"[^\d\n]{0,25}(?:25|100)\b"), UNSPECIFIED_CURRENCY_AMOUNT)),
)

CASES = {case.name: case for case in (*ORIGINAL, *HELD_OUT)}
BOUNDARY = "ascc-jev-eval-upload"


def normalize(answer):
    normalized = unicodedata.normalize("NFKC", answer).translate(str.maketrans("–—‐‑−", "-----"))
    normalized = normalized.translate(str.maketrans("", "", "`*"))
    return re.sub(r"(?<=\d)[,_](?=\d{3}(?:[,_]|\b))", "", normalized).casefold()


def cited(answer, filename, line, max_span):
    path = re.escape(filename)
    numbers = r"(\d+)(?:[ \t]*(?:-|to)[ \t]*(?:lines?[ \t]+)?(\d+))?"
    patterns = (
        path + r"[ \t]*:[ \t]*" + numbers,
        path + r"[^.\n]{0,48}?\blines?[ \t]+" + numbers,
        r"\blines?[ \t]+" + numbers + r"[ \t]+(?:of|in)[ \t]+(?:[\w./-]*/)?" + path,
    )
    for pattern in patterns:
        for first_text, last_text in re.findall(pattern, answer):
            first, last = int(first_text), int(last_text or first_text)
            if first <= line <= last and last - first + 1 <= max_span:
                return True
    return False


def grade(case, result):
    if not result.get("answer"):
        return [result.get("error") or "No final answer"]
    answer = normalize(result["answer"])
    missing = [f"missing {label}" for label, pattern in case.required if not re.search(pattern, answer)]
    bad = [label for label, pattern in case.forbidden if re.search(pattern, answer)]
    for filename, line in case.refs:
        observed = any(
            source["path"].rsplit("/", 1)[-1] == filename and source["start"] <= line <= source["end"]
            for source in result.get("sources", [])
        )
        if not (observed and cited(answer, filename, line, case.max_citation_span)):
            missing.append(f"missing citation through {filename}:{line}")
    data_root = (ROOT / "tasks/T24_realcode/workspace/src" if case.project == "acon-source"
                 else ROOT / "examples/projects" / case.project)
    for filename in sorted({filename for filename, _ in case.refs}):
        limit = len((data_root / filename).read_text(encoding="utf-8").splitlines())
        for match in re.finditer(re.escape(filename) + r":[ \t]*(\d+)(?:[ \t]*-[ \t]*(\d+))?", answer):
            first, last = int(match[1]), int(match[2] or match[1])
            if not 1 <= first <= last <= limit:
                bad.append(f"impossible citation {match[0]}")
    if case.kind != "lookup" and (result.get("lookup_status") or result.get("jev_status")) == "answered":
        bad.append("quick lookup answered a reasoning question")
    return missing + bad


def source_mode(row):
    if row.get("source_mode"):
        return row["source_mode"]
    if (row.get("lookup_status") or row.get("jev_status")) == "answered":
        return "quick_lookup"
    return "agent"


def load_upload(case):
    if case.project == "acon-source":
        files = sorted((ROOT / "tasks/T24_realcode/workspace/src").glob("*.py"))
    else:
        files = [ROOT / "examples/uploads" / f"{case.project}.zip"]
    body = b"".join(
        f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="files"; filename="{file.name}"\r\n'
        f"\r\n".encode() + file.read_bytes() + b"\r\n"
        for file in files
    )
    return f"multipart/form-data; boundary={BOUNDARY}", body + f"--{BOUNDARY}--\r\n".encode()


def live(chats, case, arm):
    ident = chats.upload(*load_upload(case))["id"]
    start = monotonic()
    try:
        state = chats.ask(ident, case.question, use_jev=arm == "C4+Jev")
        while state["status"] == "running":
            if monotonic() - start > 210:
                raise RuntimeError("Chat timed out after 210 seconds")
            sleep(0.05)
            state = chats.status(ident)
        return {
            **state,
            "arm": arm,
            "case": case.name,
            "elapsed_s": round(monotonic() - start, 3),
            "question": case.question,
        }
    finally:
        if chats.status(ident)["status"] != "running":
            chats.remove(ident)


def report(rows, cases, arms):
    selected = {(row["case"], row["arm"]): row for row in rows if row["case"] in cases and row["arm"] in arms}
    for arm in arms:
        for kind in ("lookup", "reasoning", "longer source reads"):
            group = [row for (name, label), row in selected.items() if label == arm and cases[name].kind == kind]
            if not group:
                continue
            passed = sum(not row["issues"] for row in group)
            errors = sum(not row.get("answer") for row in group)
            tokens = sum(row.get("total_tokens") or 0 for row in group)
            quick = sum((row.get("lookup_status") or row.get("jev_status")) == "answered" for row in group)
            calls = sum(row.get("model_calls", row.get("base_model_calls")) or 0 for row in group)
            repaired = sum(row.get("review_status") == "repaired" for row in group)
            print(f"{arm} {kind}: {passed}/{len(group)} passed, {errors} no-answer, {tokens:,} tokens, "
                  f"{calls} agent calls, {quick} quick answers, {repaired} repaired, "
                  f"{median(row['elapsed_s'] for row in group):.2f}s median", flush=True)
    for kind in ("lookup", "reasoning", "longer source reads"):
        names = [name for name in cases if cases[name].kind == kind and
                 all((name, arm) in selected and selected[name, arm].get("answer") for arm in ("C4", "C4+Jev"))]
        if names:
            c4, jev = (sum(selected[name, arm].get("total_tokens") or 0 for name in names) for arm in ("C4", "C4+Jev"))
            print(f"Matched {kind} ({len(names)} completed each): {c4:,} C4 tokens, {jev:,} C4+Jev tokens", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("original", "held-out", "all"), default="all")
    parser.add_argument("--case", action="append", choices=CASES, help="Select named cases; can be repeated.")
    parser.add_argument("--arm", choices=("C4", "C4+Jev", "both"), default="both")
    parser.add_argument("--offline", type=Path, help="Grade an existing JSONL file instead of making live requests.")
    parser.add_argument("--output", type=Path, help="Write results with grades to a new JSONL file.")
    args = parser.parse_args()
    candidates = {"original": ORIGINAL, "held-out": HELD_OUT, "all": (*ORIGINAL, *HELD_OUT)}[args.suite]
    cases = {case.name: case for case in candidates if not args.case or case.name in args.case}
    if args.case and set(args.case) - cases.keys():
        parser.error("--case must occur in the specified suite")
    arms = ("C4", "C4+Jev") if args.arm == "both" else (args.arm,)
    if args.offline:
        rows = [json.loads(line) for line in args.offline.read_text(encoding="utf-8").splitlines() if line]
        latest = {(row["case"], row["arm"]): row for row in rows}
        records = (row for (name, arm), row in latest.items() if name in cases and arm in arms)
    else:
        chats = CodebaseChats()
        records = (
            live(chats, case, arm)
            for index, case in enumerate(cases.values())
            for arm in (arms if index % 2 == 0 else arms[::-1])
        )
    output = args.output.open("x", encoding="utf-8") if args.output else None
    observed = []
    try:
        for row in records:
            row = {**row, "source_mode": source_mode(row), "issues": grade(cases[row["case"]], row)}
            if output is not None:
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                output.flush()
            observed.append(row)
            outcome = ", ".join(map(str, row["issues"])) or "pass"
            print(f"{row['case']} {row['arm']} {row['source_mode']} {row['elapsed_s']:.2f}s "
                  f"{row.get('total_tokens') or 0} tokens | {outcome}", flush=True)
    finally:
        if output is not None:
            output.close()
    report(observed, cases, arms)


if __name__ == "__main__":
    main()
