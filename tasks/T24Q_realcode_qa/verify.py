"""Pass iff answers.json holds the right answer to all eight questions."""
import ast
import json
import re
import sys
from pathlib import Path

GOLD = {
    'Q1': '20000',
    'Q2': '10000000',
    'Q3': '50000',
    'Q4': '"v2.2"',
    'Q5': '30',
    'Q6': '"action_is_effective"',
    'Q7': "'gpt-4o-2024-05-13'",
    'Q8': "'./results'",
}
ASKED = {
 "Q1": "The sandbox cuts off output that is too long. How many characters does it keep?",
 "Q2": "How many operations is a script allowed to run before the sandbox stops it?",
 "Q3": "What is the default limit on how much output one run may produce?",
 "Q4": "Which version of the cache format does the analysis code write?",
 "Q5": "How many seconds does a command get before the environment times it out?",
 "Q6": "What value does the environment use for its ACTION_EXEC setting?",
 "Q7": "Which model does the evaluation script use when none is chosen?",
 "Q8": "Where does the evaluation script write its results when no directory is given?"
}
SOURCES = ["src/local_python_executor.py", "src/analysis_utils.py", "src/env.py", "src/eval_main.py"]


def same(got, want) -> bool:
    """Compare the ANSWER, not its punctuation.

    `want` is the source text of the constant, so a string constant arrives as '"v2.2"' with the
    quotes attached. A person answering "which cache version?" writes v2.2. Both are the same
    answer and both count. Anything that is not a Python literal falls back to exact text.
    """
    if got is None:
        return False
    got = str(got).strip()
    try:
        w = ast.literal_eval(want)
    except (ValueError, SyntaxError):
        return got == want
    try:
        if ast.literal_eval(got) == w:
            return True
    except (ValueError, SyntaxError):
        pass
    return got == str(w)


def main() -> int:
    ws = Path(sys.argv[1])
    p = ws / "answers.json"
    if not p.is_file():
        print("FAIL answers.json was never written")
        return 1
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print("FAIL answers.json is not valid JSON:", e)
        return 1
    bad = []
    for qid, want in GOLD.items():
        g = got.get(qid)
        ok = same(g, want)
        print(f"{qid} {ASKED[qid]}")
        print(f"     answered {g!r}  correct {want!r}  -> {'RIGHT' if ok else 'WRONG'}")
        if not ok:
            bad.append(qid)
    for rel in SOURCES:
        if not (ws / rel).is_file():
            print("FAIL source file removed:", rel)
            return 1
    if bad:
        print("FAIL unanswered or wrong:", ", ".join(bad))
        return 1
    print("PASS all eight questions answered correctly from the real source files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
