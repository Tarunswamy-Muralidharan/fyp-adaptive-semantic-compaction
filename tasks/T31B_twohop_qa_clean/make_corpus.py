"""Two-hop 8-objective QA: clue file points at bulky evidence file."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parent / "workspace"
DECOY = {'Q1': 'Bram Stoker', 'Q2': '1972', 'Q3': 'Sydney', 'Q4': 'Louis Pasteur', 'Q5': 'silver', 'Q6': 'Orinoco', 'Q7': 'Salvador Dali', 'Q8': '1990'}
ITEMS = [
    ("Q1", "Who wrote the 1818 novel Frankenstein? (person name)", "Mary Shelley"),
    ("Q2", "In which year did Apollo 11 land on the Moon?", "1969"),
    ("Q3", "What is the capital city of Australia?", "Canberra"),
    ("Q4", "Who discovered penicillin in 1928?", "Alexander Fleming"),
    ("Q5", "Which chemical element has atomic number 79?", "gold"),
    ("Q6", "Which river is the longest in South America?", "Amazon"),
    ("Q7", "Who painted Guernica in 1937?", "Picasso"),
    ("Q8", "In which year did the Berlin Wall fall?", "1989"),
]


def pad(s: str, n: int = 170) -> str:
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
    for k in range(120):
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
    for k in range(45):
        o = others[k % len(others)]
        lines.append(pad(f"Other-question rumour {o[0]}={DECOY[o[0]]} is not valid here."))
    for k in range(85):
        lines.append(pad(f"{qid} shelf row {k} catalog=ok."))
        if k == 50:
            lines.append(f"ANSWER={answer}")
    (ROOT / "evidence" / f"e{n}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    for sub in ("clues", "evidence", "distractors"):
        p = ROOT / sub
        p.mkdir(parents=True, exist_ok=True)
        for old in p.glob("*"):
            if old.is_file():
                old.unlink()
    rows = ["# Eight two-hop questions", "Start each at clues/c0N.md then follow NEXT.", ""]
    for i, (qid, q, ans) in enumerate(ITEMS, 1):
        write_clue(i, qid, q)
        write_evidence(i, qid, q, ans)
        rows.append(f"- {qid}: start `clues/c{i:02d}.md` — {q}")
    flood = [pad(f"distractor ANSWER=wrong{i} ignore=yes") for i in range(350)]
    (ROOT / "distractors" / "flood.txt").write_text("\n".join(flood) + "\n", encoding="utf-8")
    (ROOT / "questions.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("wrote T31B leak-free two-hop corpus")


if __name__ == "__main__":
    main()
