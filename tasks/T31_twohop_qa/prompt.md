8-objective **two-hop** QA (ACON Table 2b family, longer horizon).

`questions.md` lists Q1–Q8. Each has a clue file `clues/c0N.md`. That clue names `NEXT=evidence/e0N.md`. The evidence file has `QUESTION_ID` and `ANSWER=`.

Procedure:
1. Read `questions.md`.
2. For n=01..08: `read_file` `clues/c0n.md` (offset=1, limit=200), then `read_file` the `NEXT=` evidence file (offset=1, limit=200).
3. Copy `ANSWER=` verbatim. Do not use titles or filenames.
4. Keep `notes/answers.txt` as you go.
5. Ignore `distractors/`.
6. Write `answers.json` with keys Q1..Q8, then finish.

If PROTECTED_SLOTS already lists Q1..Q8 facts, use those.
