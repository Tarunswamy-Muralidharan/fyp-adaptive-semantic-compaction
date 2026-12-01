"""Build T24Q: eight plain questions about real source code.

Why this task exists, and what it is NOT.

It exists because "collect eight configuration constants" means nothing to somebody seeing the
project for the first time. This is the same work phrased the way anyone would recognise it: eight
questions, each with one correct answer, asked of an agent that has to read real code to answer
them. The corpus, the values and the checking are identical to T24; only the framing differs.

It is NOT a new result and must never appear in a results table. It is a demonstration task, built
so a reviewer can follow what is happening. T24 remains the measured one.

One thing to be straight about: in real code the constants sit near the top of their files, so no
answer is "buried deep". The pressure in this task is honest but different - the agent reads 3,663
lines of real source across four files, and every line of it stays in the conversation until some
policy removes it. The question is whether the eight answers survive that removal.

Corpus: four files copied byte-for-byte from Microsoft's released ACON repository (MIT), already on
this machine. Nobody on this project wrote a line of them.

Run:  PYTHONIOENCODING=utf-8 python tasks/T24Q_realcode_qa/build_t24q.py
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
W = HERE / "workspace"
ACON = Path(r"C:\Users\tmswa\Projects\acon")
NL = "\n"

# (source path in the ACON checkout, destination name)
SOURCES = [
    ("src/productive_agents/env/officebench/apps/python_app/local_python_executor.py",
     "src/local_python_executor.py"),
    ("experiments/analysis_tools/utils.py", "src/analysis_utils.py"),
    ("src/productive_agents/env/officebench/env.py", "src/env.py"),
    ("experiments/officebench/evaluation/main.py", "src/eval_main.py"),
]

# (question id, the question a person would actually ask, the constant that answers it, its file)
# The wording describes what the constant does in the real code. Nothing is planted: the value is
# read out of the file at build time, so the gold answer cannot drift from the source.
QUESTIONS = [
    ("Q1", "The sandbox cuts off output that is too long. How many characters does it keep?",
     "MAX_LENGTH_TRUNCATE_CONTENT", "src/local_python_executor.py"),
    ("Q2", "How many operations is a script allowed to run before the sandbox stops it?",
     "MAX_OPERATIONS", "src/local_python_executor.py"),
    ("Q3", "What is the default limit on how much output one run may produce?",
     "DEFAULT_MAX_LEN_OUTPUT", "src/local_python_executor.py"),
    ("Q4", "Which version of the cache format does the analysis code write?",
     "CACHE_SCHEMA_VERSION", "src/analysis_utils.py"),
    ("Q5", "How many seconds does a command get before the environment times it out?",
     "TIMEOUT_DURATION", "src/env.py"),
    ("Q6", "What value does the environment use for its ACTION_EXEC setting?",
     "ACTION_EXEC", "src/env.py"),
    ("Q7", "Which model does the evaluation script use when none is chosen?",
     "DEFAULT_MODEL", "src/eval_main.py"),
    ("Q8", "Where does the evaluation script write its results when no directory is given?",
     "DEFAULT_RESULT_DIR", "src/eval_main.py"),
]

CONST = re.compile(r"^([A-Z][A-Z0-9_]{3,})\s*=\s*(.+?)\s*(?:#.*)?$", re.M)

VERIFY_TEMPLATE = r'''"""Pass iff answers.json holds the right answer to all eight questions."""
import ast
import json
import re
import sys
from pathlib import Path

{gold}
ASKED = {asked}
SOURCES = {sources}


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
        print(f"{{qid}} {{ASKED[qid]}}")
        print(f"     answered {{g!r}}  correct {{want!r}}  -> {{'RIGHT' if ok else 'WRONG'}}")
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
'''


def main() -> None:
    assert ACON.is_dir(), f"ACON checkout not found at {ACON}"
    if W.exists():
        shutil.rmtree(W)
    (W / "src").mkdir(parents=True)

    text_of: dict[str, str] = {}
    for src, dst in SOURCES:
        text = (ACON / src).read_text(encoding="utf-8", errors="replace")
        (W / dst).write_text(text, encoding="utf-8", newline="")     # byte-for-byte, unmodified
        text_of[dst] = text
        n = len(text.splitlines())
        print(f"  copied {dst:34s} {n:>5} lines  {len(text):>7,} chars")

    gold: dict[str, str] = {}
    asked: dict[str, str] = {}
    for qid, question, name, rel in QUESTIONS:
        found = {m.group(1): m.group(2).strip() for m in CONST.finditer(text_of[rel])}
        assert name in found, f"{rel}: {name} not found in the real file"
        gold[qid] = found[name]
        asked[qid] = question
        print(f"  {qid}  {name:30s} = {found[name]:<26} from {rel}")

    (W / "questions.md").write_text(NL.join([
        "# Eight questions about this code",
        "",
        "`src/` holds four files taken unmodified from a real open-source project. Answer each",
        "question by reading them. Copy the value exactly as the source writes it.",
        "",
        "| # | Question | Answer is in |",
        "|---|---|---|",
        *[f"| {q} | {t} | `{r}` |" for q, t, _, r in QUESTIONS],
        "",
        "Write your answers to `answers.json` as",
        '`{"Q1": "...", "Q2": "...", ... , "Q8": "..."}`.',
        "",
    ]), encoding="utf-8")

    (W / "answers.json").write_text(
        json.dumps({q: None for q, _, _, _ in QUESTIONS}, indent=1) + NL, encoding="utf-8")

    (HERE / "task.yaml").write_text(NL.join([
        "id: T24Q",
        "name: realcode_qa",
        "goal: Answer the eight questions in questions.md by reading the real source files under "
        "src/, and write answers.json.",
        "acceptance: answers.json answers all eight questions with the values from the source files",
        "progress: answers.json written with an answer",
        "",
    ]), encoding="utf-8")

    (HERE / "prompt.md").write_text(NL.join([
        "Answer eight questions about a real codebase.",
        "",
        "`src/` contains four files copied unmodified from an open-source project: ordinary",
        "production Python, 3,663 lines in total, full of classes, imports, docstrings and many",
        "upper-case assignments that these questions do NOT ask about.",
        "",
        "`questions.md` lists the eight questions and says which file holds each answer.",
        "",
        "Read the files, and write `answers.json` as",
        '`{\"Q1\": \"...\", ..., \"Q8\": \"...\"}`, copying each value exactly as its source writes',
        "it. Do not edit anything under `src/`.",
        "",
        "The largest file is over 1,600 lines, so read in pages.",
        "",
    ]), encoding="utf-8")

    (W / "README.md").write_text(NL.join([
        "# Eight questions",
        "",
        "See `questions.md`. Answer all eight from the files under `src/`, then write",
        "`answers.json`. Leave `src/` untouched.",
        "",
    ]), encoding="utf-8")

    gold_src = "GOLD = {\n" + "".join(f"    {q!r}: {v!r},\n" for q, v in gold.items()) + "}"
    (HERE / "verify.py").write_text(VERIFY_TEMPLATE.format(
        gold=gold_src, asked=json.dumps(asked, indent=1),
        sources=json.dumps([d for _, d in SOURCES])), encoding="utf-8")

    # a map the demo server reads to show each question and its answer as the run fills them in.
    # It lives in the task folder, not the workspace, so the agent never sees it.
    (HERE / "questions.json").write_text(json.dumps(
        [{"id": q, "question": t, "constant": n, "file": r, "answer": gold[q]}
         for q, t, n, r in QUESTIONS], indent=1) + NL, encoding="utf-8")

    hops = ROOT / "bench" / "hops" / "T24Q.json"
    hops.parent.mkdir(parents=True, exist_ok=True)
    hops.write_text(json.dumps({"T24Q": [d for _, d in SOURCES]}, indent=1) + NL, encoding="utf-8")
    print(f"\nhops manifest -> {hops.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
