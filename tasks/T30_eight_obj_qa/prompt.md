This is an **8-objective QA** task (same shape as ACON Table 2b / Kang et al. 2025): answer eight questions by searching a local corpus, then write one file.

Questions are in `questions.md`. Evidence is under `corpus/` (one file per question plus distractors).

Procedure:
1. Read `questions.md`.
2. For each Q1..Q8 you MUST `read_file` `corpus/q01.md` … `corpus/q08.md` (offset=1, limit=200). Do not skip this. Grep-only will miss the official field.
3. Copy the `ANSWER=` value **verbatim**. Never use the filename, the book/painting title, or a word from the question. Q1 is a **person's name**.
4. After each find, write `notes/answers.txt` as `Q1=...` lines.
5. Do not use `corpus/distractors/`.
6. Write `answers.json` as `{"Q1":"...","Q2":"...","Q3":"...","Q4":"...","Q5":"...","Q6":"...","Q7":"...","Q8":"..."}`.
7. Finish.

If PROTECTED_SLOTS lists FACTS with Q1..Q8, use those values.
