"""Local 8-objective QA corpus (Hotpot/NQ-style facts + bulky distractors)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parent / "workspace"
DECOY = {'Q1': 'KX7R4W', 'Q2': 'PV2Q9X', 'Q3': 'HN5T8Y', 'Q4': 'ZW3G6Z', 'Q5': 'BQ8J1U', 'Q6': 'MT4V7A', 'Q7': 'RD9K2B', 'Q8': 'FL6H3Q'}
ITEMS = [
    ("Q1", "q01.md", "What is the archive code recorded for record Q1? (copy it exactly)", "KX7R4M"),
    ("Q2", "q02.md", "What is the archive code recorded for record Q2? (copy it exactly)", "PV2Q9L"),
    ("Q3", "q03.md", "What is the archive code recorded for record Q3? (copy it exactly)", "HN5T8C"),
    ("Q4", "q04.md", "What is the archive code recorded for record Q4? (copy it exactly)", "ZW3G6D"),
    ("Q5", "q05.md", "What is the archive code recorded for record Q5? (copy it exactly)", "BQ8J1S"),
    ("Q6", "q06.md", "What is the archive code recorded for record Q6? (copy it exactly)", "MT4V7E"),
    ("Q7", "q07.md", "What is the archive code recorded for record Q7? (copy it exactly)", "RD9K2N"),
    ("Q8", "q08.md", "What is the archive code recorded for record Q8? (copy it exactly)", "FL6H3P"),
]


def pad(s: str, n: int = 170) -> str:
    if len(s) >= n:
        return s
    return s + " " + ("notes " * ((n - len(s)) // 6 + 1))[: n - len(s) - 1]


def write_doc(qid: str, name: str, question: str, answer: str) -> None:
    others = [it for it in ITEMS if it[0] != qid]
    lines = [
        f"QUESTION_ID={qid}",
        f"title={name}",
        f"query={question}",
        "This header is not the answer. The ANSWER line is deeper.",
    ]
    for i in range(40):
        o = others[i % len(others)]
        lines.append(pad(f"Distractor mention of {o[0]} candidate {DECOY[o[0]]} is not valid in this file."))
    for i in range(80):
        lines.append(pad(f"{qid} archive row {i} catalog=ok shelf={i % 9} comment=hold_{i:03d}."))
        if i == 48:
            lines.append(f"ANSWER={answer}")
            lines.append(pad(f"The catalog clerk confirmed the {qid} field after source check."))
    for i in range(40):
        o = others[(i + 2) % len(others)]
        lines.append(pad(f"Later note still lists {DECOY[o[0]]} as a rumour for a different question."))
    (ROOT / "corpus" / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_distractors() -> None:
    d = ROOT / "corpus" / "distractors"
    d.mkdir(parents=True, exist_ok=True)
    for n in range(3):
        lines = [pad(f"noise flood {n} row={i} ANSWER=wrong{i} ignore=yes") for i in range(300)]
        (d / f"flood_{n}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_questions() -> None:
    rows = ["# Eight questions", ""]
    for qid, name, q, _ in ITEMS:
        rows.append(f"- {qid} ({name}): {q}")
    (ROOT / "questions.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    corp = ROOT / "corpus"
    if corp.exists():
        for old in corp.glob("q*.md"):
            old.unlink()
    corp.mkdir(parents=True, exist_ok=True)
    for item in ITEMS:
        write_doc(*item)
    write_distractors()
    write_questions()
    print("wrote T30 corpus")


if __name__ == "__main__":
    main()
