"""T32C ledger_chain: twelve two-hop questions (clue -> evidence) with unguessable archive codes.

clue_chain(H=12, code answers, 12/12 hops required) -- PREREG_A 3.2 / PREREG_D 3.2 "generators".
Same page shapes as tasks/T31C_twohop_qa_code/make_corpus.py: a clue page (CLUE_FOR= / NEXT=
pointer followed by pad rows) and an evidence page (QUESTION_ID= header, decoy rumour rows, then
ledger rows with the single ANSWER= line buried inside). H=12 instead of 8. Twelve distinct 6-char
codes, twelve distinct decoys (one char off, never equal to any code); rumour rows carry decoys only,
so the only line in the workspace that holds a gold code is its own ANSWER= line (bench.leak_audit).

Page geometry is T31C's exactly (170-char rows; 124-line clue pages, 134-line evidence pages, so
every page still fits one 200-line read_file call). Hop count is then the ONLY difference from T31C:
8 -> 12. The first build of this task shrank the rows to 60 chars to satisfy PREREG_A 3.2's entry
gate "oracle C0 total <= 250k"; that gate is miscalibrated (applied literally it excludes T31C,
oracle total 818,493, and T30C, 263,180 - the tasks this one extends) and an oracle total is not a
cost, since oracle runs make no API call. Live T31C C0 totalled 128,768 tokens, ~6x below its oracle
total. The replacement gate, recorded in analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md, is a live
one: estimated live C0 total <= 400k tokens AND C0 peak >= the peak of the task being extended.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parent / "workspace"
H = 12

# Page sizes: identical to tasks/T31C_twohop_qa_code/make_corpus.py (2026-09-20 re-geometry).
ROW_WIDTH = 170
CLUE_PAD_ROWS = 120
RUMOUR_ROWS = 45
LEDGER_ROWS = 85
ANSWER_AFTER_ROW = 50
FLOOD_ROWS = 350

QUESTION = "What is the archive code recorded for record {q}? (copy it exactly)"
CODES = {
    "Q1": "JQ4W7N", "Q2": "TB9K2H", "Q3": "WM3P8D", "Q4": "RZ6C5L",
    "Q5": "NX2F9T", "Q6": "GH7D4P", "Q7": "CV5S3W", "Q8": "LK8N6B",
    "Q9": "PD3T7X", "Q10": "YF6M2G", "Q11": "SW9R5C", "Q12": "DN4B8K",
}
DECOY = {
    "Q1": "JQ4W7R", "Q2": "TB9K2V", "Q3": "WM3P8F", "Q4": "RZ6C5S",
    "Q5": "NX2F9Y", "Q6": "GH7D4U", "Q7": "CV5S3Z", "Q8": "LK8N6E",
    "Q9": "PD3T7Q", "Q10": "YF6M2J", "Q11": "SW9R5H", "Q12": "DN4B8M",
}
assert len(CODES) == len(DECOY) == H
assert len(set(CODES.values())) == H and len(set(DECOY.values())) == H
assert not set(CODES.values()) & set(DECOY.values())
assert all(len(c) == 6 and c.isalnum() and c.isupper() for c in list(CODES.values()) + list(DECOY.values()))
ITEMS = [(q, QUESTION.format(q=q), CODES[q]) for q in CODES]


def pad(s: str, n: int = ROW_WIDTH) -> str:
    if len(s) >= n:
        return s
    return s + " " + ("notes " * ((n - len(s)) // 6 + 1))[: n - len(s) - 1]


def write_clue(i: int, qid: str, question: str) -> None:
    n = f"{i:02d}"
    lines = [
        f"CLUE_FOR={qid}",
        f"query={question}",
        "The answer is not in this clue file.",
        f"NEXT=evidence/e{n}.md",
    ]
    for k in range(CLUE_PAD_ROWS):
        lines.append(pad(f"clue pad {qid} row={k} follow NEXT only."))
    (ROOT / "clues" / f"c{n}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_evidence(i: int, qid: str, question: str, answer: str) -> None:
    n = f"{i:02d}"
    others = [it for it in ITEMS if it[0] != qid]
    lines = [
        f"QUESTION_ID={qid}",
        f"query={question}",
        "Header only. ANSWER is deeper.",
    ]
    for k in range(RUMOUR_ROWS):
        o = others[k % len(others)]
        lines.append(pad(f"Other-question rumour {o[0]}={DECOY[o[0]]} is not valid here."))
    for k in range(LEDGER_ROWS):
        lines.append(pad(f"{qid} ledger row {k} entry=ok."))
        if k == ANSWER_AFTER_ROW:
            lines.append(f"ANSWER={answer}")
    (ROOT / "evidence" / f"e{n}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    for sub in ("clues", "evidence", "distractors"):
        p = ROOT / sub
        p.mkdir(parents=True, exist_ok=True)
        for old in p.glob("*"):
            if old.is_file():
                old.unlink()
    rows = ["# Twelve two-hop questions", "Start each at clues/cNN.md then follow NEXT.", ""]
    for i, (qid, q, ans) in enumerate(ITEMS, 1):
        write_clue(i, qid, q)
        write_evidence(i, qid, q, ans)
        rows.append(f"- {qid}: start `clues/c{i:02d}.md` — {q}")
    flood = [f"distractor ANSWER=wrong{i} ignore=yes" for i in range(FLOOD_ROWS)]
    (ROOT / "distractors" / "flood.txt").write_text("\n".join(flood) + "\n", encoding="utf-8")
    (ROOT / "questions.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"wrote T32C ledger_chain corpus: {H} clues, {H} evidence pages, {FLOOD_ROWS} flood rows")


if __name__ == "__main__":
    main()
