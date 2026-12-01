# How to present the live demo

Written 2026-09-22, after a first showing where the reviewer said she could not tell what the page
was showing. The page now narrates itself: there is one large sentence at the top that says, in
words, what happened at each step, and a strip at the bottom that keeps every run on screen so the
comparison is visible at once.

Start it:

    PYTHONIOENCODING=utf-8 python demo/server.py        then open http://localhost:8800

## The one-line answer to "what are you showing me"

> "The same task, run three times. The only thing that changes between the runs is the rule for
> deleting old material from the prompt. The bottom strip shows which rules finish the task and how
> big the prompt got."

## Before the review

Press **Run (free)** once for each of the three policies so the bottom strip is already populated,
then press **clear** and do it again live in front of her. Open one file in its own tab beforehand.

## Use the question task

The default task is now **Answer 8 plain questions about REAL source code [T24Q]**. It asks things
like *"How many seconds does a command get before the environment times it out?"* and
*"Which model does the evaluation script use when none is chosen?"*, answered from four files
copied unmodified from Microsoft's ACON repository.

It is the same corpus and the same eight values as T24, phrased as questions, and it exists so a
reviewer can follow what is being asked. **It is a demonstration task and must not appear in a
results table.** T24 stays the measured one.

The eight questions are pinned at the top left and fill in, one at a time, as the run answers them.
Under a policy that loses the values they stay blank, which is the point.

## The order

**1. The problem, before clicking anything.**

> "An agent reading a large codebase runs out of context. Everything it reads stays in the prompt,
> the prompt grows every step, and eventually it costs too much or stops fitting. The fix is to
> delete old material. The risk is deleting something you still needed."

**2. Show that the files are real.** Task is *Collect 8 settings from REAL source code [T24]*.
Click **src/local_python_executor.py**; it opens in its own tab with line numbers.

> "1,641 lines, copied unmodified from Microsoft's ACON repository. The agent reads 200 lines per
> call, so this one file is nine reads. The yellow lines are the settings it has to end up with."

Scroll to the dashed *page 1 ends here* line. Close the tab.

**3. Run 1: Keep everything (no compaction).** Press Run. The run itself takes about four seconds;
the page then replays it at reading speed. Use the speed box and the pause button. Let the sentence
do the talking, and point at the growing blue stack on the right.

> "Nothing is deleted, so every page it reads stays in the prompt. It finishes — 44,232 tokens at
> the worst point."

**4. Run 2: Keep only the last 8 pages.** Press Run.

Every deletion now reads: *"Nothing was kept from it: those lines are simply gone."*

> "This is the obvious way to save room. Cheaper, 19,560. And it fails — read the last sentence, it
> names the settings it could not produce."

**5. Run 3: OURS.** Press Run.

Two kinds of disappearance now appear, and the narration tells them apart per page:
*"Deleted ... Its values were copied into the notes first and checked, so nothing was lost"* for a
page the certificate freed, and *"Dropped out of view ... it has simply aged out of the last 8 pages
the model is shown"* for a page with nothing the rule recognised. On a scripted T24Q run that was 4
certified frees and 9 age-outs. Say plainly: for content the rule does not recognise, the method
behaves like keep-last-8.
Point at the green notes block and the **values saved** counter.

> "Same deletions, one condition added. A page is only deleted once its values have been copied out
> and checked. 20,891 tokens — the same price as the rule that failed — and it finishes."

**6. Finish on the bottom strip.** All three rows are on screen.

> "Half the peak context of keeping everything, at the cost of throwing things away blindly, without
> the failure. The rule is: do not delete a page until you can show what you took out of it."

## Numbers, measured 2026-09-22 (scripted backend)

T24Q, the question task, run through the demo server:

| Policy | Finished | Biggest prompt | Total tokens |
|---|---|---|---|
| Keep everything (C0) | yes | 44,066 | 458,253 |
| Keep only the last 8 pages (C1_k8_obs) | **no** | 19,552 | 295,559 |
| OURS (C4_consts_visited) | yes | 20,881 | 303,032 |

T24, the measured task, same three policies:

| Policy | Finished | Biggest prompt | Total tokens |
|---|---|---|---|
| Keep everything (C0) | yes | 44,232 | 462,361 |
| Keep only the last 8 pages (C1_k8_obs) | **no** | 19,560 | 297,171 |
| OURS (C4_consts_visited) | yes | 20,891 | 306,315 |

The best single line to read out on the failing run is the verifier's own output, which names the
questions that were lost:

    Q1 The sandbox cuts off output that is too long. How many characters does it keep?
         answered None  correct '20000'  -> WRONG
    ...
    Q5 How many seconds does a command get before the environment times it out?
         answered '30'  correct '30'  -> RIGHT

Q1 to Q4 are wrong and Q5 to Q8 are right: it forgot the questions it was asked first.

These reproduce exactly between the command line and the demo server. They are demonstration runs,
not table numbers: every demo run sets `ASCC_DUMP_PROMPTS=1`, so a `list_dir` sees an extra file.

## Questions to expect

**"Is it a real model or a script?"** The free runs use the deterministic local agent, so the
mechanism is visible without wifi. The orange button runs the same thing on the real model over the
API. Rehearse that before using it, and do not show it if it did not pass in rehearsal.

**"Why does it say 24 values saved when the task asks for 8?"** The policy copies out every
constant it recognises, not only the eight the task names. The extra ones are harmless.

**"Does this work for everything?"** No. Say so. The check works when what must survive is a value
that can be copied out and matched. For open-ended reasoning that cannot be written down as a value,
the policy keeps the page instead of freeing it.
