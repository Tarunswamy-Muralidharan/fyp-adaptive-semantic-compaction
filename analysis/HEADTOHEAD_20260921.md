# Head to head: the certificate policy against a threshold summariser (2026-09-21)

Ten live Codestral cells, all on 2026-09-21, all at seed 0, temperature 0, prompt v2 + tool shim,
300k watchdog on every compacted arm, the compressor's own tokens billed to the policy on both
sides. Registered as Amendment 2 (P15) and Amendment 1 (P13, P14) of
`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md` before any of them ran; authorised by the student.
Ledgers `analysis/batch_ledger_20260921T064719Z.json` ($0.2821, 6 cells) and
`...T074408Z.json` ($0.1915, 4 cells): $0.4736 in total, no transport failure in any cell.

## What "the summariser" is, exactly

`C3` is our own policy (`C3Threshold`, `compactor/policies.py`): at a 4,096-token history threshold
it retires the prefix into a running summary written by the same model and keeps the last 8
uncompacted steps. It is the shape ACON's history compression uses, which is why
`configs/default.yaml` labels it "C3 (ACON-like history threshold)". **It is not ACON, and ACON was
not run.** The faithful port PREREG_B registered (`C8_acon_hist`, with a fixture test against
ACON's own rendered prompt) does not exist in this repository. Every "summariser" row below is our
baseline, not theirs, and no sentence from this file may claim a comparison against ACON.

## Every cell, as recorded

| task | arm | verify | hops | peak | total | compressor tokens | steps | reason |
|---|---|---|---|---:|---:|---:|---:|---|
| T22 | C3 | PASS | 0/8 | 2,504 | 13,461 | 0 | 8 | verified |
| T22 | C4 | PASS | 8/8 | 9,286 | 96,420 | 0 | 15 | verified |
| T30C | C3 | PASS | 8/8 | 49,546 | 57,123 | 3,420 | 12 | verified_on_write |
| T30C | C4 | PASS | 8/8 | 7,898 | 30,175 | 0 | 20 | verified_on_write |
| T31C | C3 | PASS | 8/8 | 46,229 | 100,097 | 11,389 | 19 | verified_on_write |
| T31C | C4 | PASS | 8/8 | 7,925 | 150,958 | 0 | 29 | verified_on_write |
| T32C | C3 | FAIL | 7/12 | 46,530 | 321,856 | 15,046 | 22 | watchdog_tokens |
| T32C | C7 | FAIL | 10/12 | 8,856 | 250,665 | 0 | 35 | verify_failed |
| T23 | C3 | FAIL | 15/16 | 27,250 | 322,684 | 26,489 | 19 | watchdog_tokens |
| T23 | C4 | FAIL | 7/16 | 10,279 | 192,966 | 0 | 29 | verify_failed |

`C3` is the threshold summariser; `C4`/`C7` are ours. Every row above is from one session, so no
comparison here spans two days.

## The two tasks where both arms finished

| task | summariser peak | our peak | ours / theirs | hops both sides |
|---|---:|---:|---:|---|
| T30C | 49,546 | 7,898 | 0.159x | 8/8 and 8/8 |
| T31C | 46,229 | 7,925 | 0.171x | 8/8 and 8/8 |

These are the two rows that carry the claim. Both arms completed the task, both read every required
evidence file, and the certificate policy holds the same work in about one sixth of the peak context
with the summariser's own compressor tokens charged to it.

## The three rows that do not carry it, and why

**T22, the coding task.** The summariser passes `verify.py` at a peak of 2,504 against our 9,286,
and reads **0 of the 8 reference files**: `list_dir . | read_file README.md | read_file target.py |
list_dir refs | grep refs | edit_file target.py | shell pytest | finish`. A single `grep` pulled the
eight constants, the context never grew, the compressor never fired (0 compressor tokens), and there
was nothing to compact. Under the hop-coverage rule written on 2026-09-18 that is not a counted pass.
The row is two search strategies at seed 0, not two compaction policies, and it is reported rather
than dropped.

**T32C and T23, the two tasks built this week.** Neither arm finished either task. On T32C the
summariser hit the watchdog at 7 of 12 required pages; ours reached 10 of 12 and then wrote a wrong
answer. On T23 the summariser reached 15 of 16 before the watchdog; ours reached only 7 of 16 and
failed verification. Our arm is cheaper in peak on both, but a peak comparison between two failures
says nothing about cost at equal work.

## P13 and P14 are not satisfied, and the oracle did not transfer

P13 predicted that on T23 a constant-harvesting arm would pass at seed 0 while a recency arm failed.
`C4_consts_visited` FAILED, at 7 of 16 hops. P14 predicted that on T32C a certificate arm would pass
with 12 of 12 hops. `C7_full` FAILED, at 10 of 12. On the oracle both tasks separated cleanly and the
harvesting arms completed them; live, on this model, at seed 0, neither did. **The oracle separation
did not transfer to model behaviour on either new task.** That is the headline negative of this round
and it belongs beside the positive one above, not after it.

It also costs T32C and T23 their intended role. They were built to be the hop-enforcing tasks where
the certificate earns its keep; at n=1 they are tasks this model cannot finish under any arm tested.
Whether that is the model, the seed or the task is not decidable from one episode each.

## P15, read literally and read honestly

P15 asked for our peak at or below 0.8x theirs AND our completion no worse, on at least 3 of 5 tasks.
Read literally it is met on 4 of 5: T30C (0.159x), T31C (0.171x), T32C (0.190x) and T23 (0.377x), with
T22 failing the peak half. But two of those four are rows where NEITHER arm completed, so "completion
no worse" is satisfied by 0 against 0 and the peak ratio compares two failures. That is a defect in
how P15 was written, not a result: it should have required both arms to complete before a row counted.
The defect is recorded here rather than quietly resolved in our favour.

**What the paper may say:** on the two tasks where both arms completed the work and read every
required file, the certificate policy reached 0.159x and 0.171x of the summariser's peak, on one
model, at one seed, with both compressors billed. Nothing more.

## Spend

$0.4736 today over 1,536,405 tokens; about $6.70 of the $10 monthly credit used. No cell was rerun,
no cell failed for transport, and every number above comes from a `result.json` written by a run in
these two ledgers.

---

# Replication at three seeds, and what it changed (2026-09-21, later the same day)

The two rows above were one episode each. Seeds 1 and 2 were then run for both arms on both tasks
(8 episodes, `analysis/batch_ledger_20260921T110149Z.json`, $0.2827), plus one rerun of a transport
failure (`...T145105Z.json`, $0.0460) as PREREG_A section 2 requires. Day total $0.8023.

Seeds at temperature 0 are replicates of one deterministic call sequence, not independent samples.
They came back materially different, so the spread below is real rather than a stability check.

## Every episode

| task | arm | seed | verify | hops | peak | total | steps | re-reads |
|---|---|---:|---|---|---:|---:|---:|---:|
| T30C | summariser | 0 | PASS | 8/8 | 49,546 | 57,123 | 12 | 0 |
| T30C | summariser | 1 | PASS | 8/8 | 49,533 | 57,045 | 12 | 0 |
| T30C | summariser | 2 | PASS | 8/8 | 49,528 | 56,734 | 12 | 0 |
| T30C | ours | 0 | PASS | 8/8 | 7,898 | 30,175 | 20 | 8 |
| T30C | ours | 1 | PASS | 8/8 | 9,817 | 280,854 | 59 | 34 |
| T30C | ours | 2 | PASS | 8/8 | 7,999 | 77,728 | 30 | 12 |
| T31C | summariser | 0 | PASS | 8/8 | 46,229 | 100,097 | 19 | 0 |
| T31C | summariser | 1 | PASS | 8/8 | 46,272 | 100,555 | 19 | 0 |
| T31C | summariser | 2 | PASS | 8/8 | 46,350 | 104,211 | 19 | 0 |
| T31C | ours | 0 | PASS | 8/8 | 7,925 | 150,958 | 29 | 2 |
| T31C | ours | 1 | FAIL | 2/8 | 7,610 | 103,728 | 28 | 9 |
| T31C | ours | 2 | TRANSPORT | 7/8 | - | - | 24 | 2 |
| T31C | ours | 2 rerun | PASS | 8/8 | 7,925 | 150,998 | 29 | 2 |

The seed-2 `llm_error:APIConnectionError` episode is labelled TRANSPORT, excluded from every count,
and replaced by its single permitted rerun.

## Summary

| task | arm | passes | peak median | peak range | total median | total range |
|---|---|---|---:|---|---:|---|
| T30C | summariser | 3/3 | 49,533 | 49,528-49,546 | 57,045 | 56,734-57,123 |
| T30C | ours | 3/3 | 7,999 | 7,898-9,817 | 77,728 | 30,175-280,854 |
| T31C | summariser | 3/3 | 46,272 | 46,229-46,350 | 100,555 | 100,097-104,211 |
| T31C | ours | 2/3 | 7,925 | 7,610-7,925 | 150,958 | 103,728-150,998 |

## What replication changed

**The peak result held.** Our median peak is 0.162x the summariser's on T30C and 0.171x on T31C, and
the ordering is the same in every one of the six paired episodes. This is the claim that survives.

**The total-token result reversed it.** We are more expensive in total on both tasks: 1.36x the
summariser's median on T30C (77,728 against 57,045) and 1.50x on T31C (150,958 against 100,555). A
single episode had hidden this: seed 0 on T30C cost 30,175 tokens, seed 1 cost 280,854, a factor of
9.3 between two replicates of the same cell.

**The mechanism is in the re-read column.** The summariser re-reads nothing, in any episode, on either
task: 9 reads on T30C and 17 on T31C, every time, 12 and 19 steps, every time. Our arm re-reads 2 to
34 times and takes 20 to 59 steps. We free pages, the agent goes back for them, and the extra passes
cost more than the smaller prompts save. That is the compression-consequence gap that 2608.16370
documents as re-acquisition overhead and that TRACER's reward is designed to penalise; our own data
now shows it directly, against a summariser, on the same task and model.

**Completion moved against us on the harder task.** T31C: the summariser is 3/3, we are 2/3. The
failing episode read 2 of 8 evidence files before answering.

**Variance is asymmetric and that is itself a finding.** The summariser's peak spans 18 tokens across
three seeds on T30C (49,528-49,546) and 121 on T31C. Ours spans 1,919 and 315, and our totals span a
factor of 9.3 and 1.5. A policy whose cost is set by how often the agent goes back is far less
predictable than one whose cost is set by a token threshold.

## What may now be said, and what may not

**May be said:** on two hop-enforced tasks, one model, three seeds each, with both compressors billed,
a certificate-gated policy held peak prompt tokens at 0.16-0.17x of a threshold summariser's while
matching completion on one task and losing one episode of three on the other, and it did so while
spending 1.36x to 1.50x more tokens in total because the agent re-read freed pages.

**May not be said:** that our policy is cheaper than a summariser. On total tokens it is not, on these
tasks. The earlier single-seed reading of this file said "one sixth of the context for the same
completed work"; that sentence is retained only for peak, and the total-token half is withdrawn.

**What the peak claim is still worth.** Peak is what decides whether an episode fits a context window
at all, and it is the metric the published comparison reports. On that metric the result holds at
three seeds. But a paper that quotes it without the total-token column beside it would be
misrepresenting its own data.

---

# ACON's released history compressor, as a real arm (2026-09-22)

Arm `C8`, `compactor/acon_port.py`: their `prompt_history_v2` guideline and system prompt rendered
from their own files, their threshold of 2,048, their `preserve_last_k_turns: 1`, their `reset`
rule, their text conversion, their output parser. 20 fidelity tests in `tests/test_c8_acon.py`,
one of which renders their template independently and compares byte for byte. Registered as
Amendment 3 with predictions P16 and P17 written before the first call. Ledger
`analysis/batch_ledger_20260922T042622Z.json`, $0.1443, six episodes, no transport failure.

**A first attempt at these six cells is void and is kept on disk marked so.** `eval/matrix.py` built
a compressor only for conditions C2 and C3, so the port took its no-client branch, logged
`acon_no_compressor` 111 times and replaced the history with the string `[no compressor available]`.
Those runs failed 0/6 and would have looked like a crushing win for us. Each folder now carries an
`INVALID.txt`; `tests/test_c8_acon.py::test_matrix_wires_a_compressor_for_c8` reads the harness
source and fails if the arm is ever dropped from that wiring again. Cost of the mistake: $0.2025.

## The six valid episodes

| task | seed | verify | hops | peak | total | of which compressor | compactions | steps |
|---|---:|---|---|---:|---:|---:|---:|---:|
| T30C | 0 | FAIL | 8/8 | 7,390 | 71,975 | 58,827 | 8 | 13 |
| T30C | 1 | PASS | 8/8 | 7,876 | 73,871 | 61,838 | 8 | 12 |
| T30C | 2 | PASS | 8/8 | 7,584 | 72,778 | 59,452 | 8 | 12 |
| T31C | 0 | FAIL | 1/8 | 6,698 | 73,684 | 53,567 | 9 | 14 |
| T31C | 1 | FAIL | 1/8 | 6,712 | 75,423 | 55,440 | 9 | 14 |
| T31C | 2 | FAIL | 1/8 | 6,691 | 72,342 | 53,882 | 9 | 13 |

## All three policies on the same two tasks, same model, three seeds each

| task | policy | counted passes | peak median | total median | compressor tokens (median) | evidence files read |
|---|---|---|---:|---:|---:|---|
| T30C | our C3 baseline (threshold 4,096, keep 8) | 3/3 | 49,533 | 57,045 | 3,420 | 8/8 every seed |
| T30C | **ACON's released compressor** | **2/3** | **7,584** | 72,778 | **59,452** | 8/8 every seed |
| T30C | ours (certificate) | **3/3** | 7,999 | 77,728 | **0** | 8/8 every seed |
| T31C | our C3 baseline | 3/3 | 46,272 | 100,555 | 11,389 | 8/8 every seed |
| T31C | **ACON's released compressor** | **0/3** | **6,698** | 73,684 | **53,882** | **1/8 every seed** |
| T31C | ours (certificate) | **2/3** | 7,925 | 150,958 | **0** | 8/8 on both passes |

## P16: confirmed, as predicted at odds 0.7

Their peak is lower than ours on both tasks: 7,584 against our 7,999 on T30C, and 6,698 against our
7,925 on T31C. Keeping one turn plus a summary is simply tighter than keeping a certified note set
plus a two-page raw window. **We do not have the lowest peak. ACON's compressor does.** Every peak
sentence in this project must now be written against that fact, not against our own C3 baseline,
whose 46,000-49,000 peaks came from preserving eight turns rather than one.

## P17: confirmed, and this is the result

They pay for that peak in the only currency that matters, whether the work gets done.

On T30C they pass 2 of 3 against our 3 of 3. On T31C, the two-hop clue chain, they pass **0 of 3**,
and the hop column says why: **1 of 8 evidence files read, on every seed**. Their trace is
`list_dir`, `questions.md`, then all eight clue files, then one evidence file, then an answer. The
clue pages survive in the summary; the pointer from clue to evidence does not, so the agent stops
following the chain and answers from what it can still see. Ours reads all eight evidence files and
passes 2 of 3. This is an information-loss failure, visible in the artifacts, on the task built to
make hop-skipping detectable.

## The cost breakdown nobody reports

Of ACON's ~73,000 total tokens per episode, **53,000 to 62,000 are the compressor's own calls**:
eight or nine compressions per episode, each re-sending the history it is about to replace. Their
published peak metric excludes exactly this (`refs/papers/acon_v3.txt:1241`). Our certificate policy
spends **zero** tokens on compression, because its precondition is a regex match and a containment
check, not a model call. So at comparable totals, three quarters of theirs buys compression and
none of ours does.

## What may be said now

**May be said:** on two hop-enforced tasks, one model, three seeds, with a faithful port of ACON's
released history compressor and identical accounting, their compressor reached a lower peak than our
certificate policy (7,584 and 6,698 against 7,999 and 7,925) and completed less of the work (2/3 and
0/3 against 3/3 and 2/3), losing the clue chain entirely by reading one evidence file of eight; and
53,000 to 62,000 of their ~73,000 tokens per episode were spent by the compressor itself, against
zero for ours.

**May not be said:** that we beat ACON. Three things stand in the way and all three are in Amendment
3. Their compressor here is Codestral, not the gpt-4.1 their paper uses, and a weaker compressor
hurts this arm. The agent loop is ours. Their offline guideline optimiser, which is the paper's
actual contribution, is not run. The honest form is "ACON's released history compressor, driven by
our agent, with our model as the compressor".

**And the sentence that must travel with the peak claim from now on:** our policy does not have the
smallest peak. It has the smallest peak *among policies that still finish the task*, on these two
tasks, at these three seeds.

---

# Where ACON's compressor fails, and where ours is better (2026-09-22)

Both policies fail sometimes on the clue chain. **They fail differently, and the difference is the
certificate.** Answers per episode on T31C, three seeds each, counted from each run's own
`verify_stdout`:

| policy | seed | verify | correct | wrong answers that are the decoy code | left blank |
|---|---:|---|---:|---:|---:|
| ACON's released compressor | 0 | FAIL | 1 | **7** | 0 |
| ACON's released compressor | 1 | FAIL | 1 | 0 | 7 |
| ACON's released compressor | 2 | FAIL | 1 | **7** | 0 |
| ours (certificate) | 0 | PASS | 8 | 0 | 0 |
| ours (certificate) | 1 | FAIL | 2 | **0** | 6 |
| ours (certificate) | 2 | PASS | 8 | 0 | 0 |

## The mechanism, from the artifacts

The task puts each answer behind two hops: a clue page names the evidence page, and the evidence page
carries `ANSWER=<code>` plus decoy lines for the OTHER seven questions in the form
`Other-question rumour Q1=KX7R4W is not valid here.` The decoys exist only in the evidence pages.

ACON's episode reads `questions.md`, then all eight clue pages, then **one** evidence page, then
answers. Its own summary (recovered from the prompt dump of seed 0) reads:

> The agent has read the clue files for Q1...Q8, and **will follow the NEXT pointers** to read the
> evidence files (e01.md ... e08.md) to extract the answers. ... The agent has read the evidence file
> for Q8 and extracted the answer "FL6H3P".

Two failures in one paragraph. The summary records an **intention** as if it were progress, so the
outstanding work stops being visible. And the one raw turn its `preserve_last_k_turns: 1` keeps is
the `e08.md` page, which carries the decoy codes for the other seven questions. On two of three seeds
the agent filled those seven in from the rumour lines, including the words "is not valid here", and
scored 1 of 8.

Our policy cannot do that, and the reason is a unit test that predates this run by a week:
`compactor/extractive.py::dump_supports_fact` accepts a value only when the dump is evidence FOR that
specific question, and `tests/test_policies.py:129-138` asserts that a rumour line for Q2 inside
e01's dump is rejected while e01's own `ANSWER=` line is accepted. A decoy can therefore never become
a note, and a note is the only thing that survives compaction. When our policy runs out of room it
leaves the field **blank** (seed 1: two correct, six blank, zero decoys).

## The claim this licenses

**Under compaction, the summariser fails wrong and the certificate fails empty.** Across three seeds
on the clue chain, ACON's compressor wrote 14 confidently wrong answers copied from lines that say
they are invalid; ours wrote none, on any seed, whether it passed or failed. For an agent that hands
its output to something else, a wrong answer is worse than a missing one, because a missing one is
detectable.

This is the sharpest form of the project's original claim, and it is now measured against a published
method rather than asserted about our own baseline: the point of proving a fact was kept before
deleting its page is not that it saves more tokens - it does not, ACON's peak is lower - but that
what survives compaction cannot be something the corpus explicitly denied.

## Where ACON is better, stated plainly

Lower peak on both tasks (7,584 against our 7,999; 6,698 against our 7,925). Fewer steps: 12-14
against our 12-59. Far more stable totals: 72-75k across all six of its episodes, against our
30k-281k. If the requirement is a small, predictable prompt and the task has no multi-hop dependency,
their compressor is the better engineering choice on this evidence.

## Caveats that travel with every line above

Their compressor here is Codestral, not the gpt-4.1 of their paper, and a weaker compressor makes the
summary worse; the agent loop is ours; their offline guideline optimiser is not run; two tasks, three
seeds, one model. See Amendment 3.

---

**Correction (2026-10-21).** In the three-policy table above, the summariser's "compressor tokens (median)" entries 3,420 and 11,389 are its seed-0 values. The medians are 3,355 (T30C) and 11,634 (T31C). Every other entry in that column is a median. See `analysis/SESSION_LOG.md`.
