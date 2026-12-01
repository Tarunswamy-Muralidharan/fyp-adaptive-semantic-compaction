# What the paper is allowed to say (2026-08-21)

## Allowed

- On the constructed packet chain, last-k / threshold-summary / delay-prune / oracle-C6 lose identifiers at \(N^*=6\)–\(9\) (`horizon_oracle_20260816T162316Z.json`).
- C0 hits a **resource** bound at N=24 under `max_tokens_episode=2e6`.
- Post-renderer-fix C4 succeeds through N=36 on the oracle (`horizon_oracle_20260816T172732Z.json`), with peak slope ~24–27 tok/hop vs C0 ~6780 (`horizon_slopes_20260816T172755Z.json`).
- C4-regex beats C1/C3 on T20/T30/T31 oracle **when facts are planted labels**.
- Live DeepSeek T30: C4 is much cheaper than C0 and than live C6 (`matrix_llm_20260816T141411Z.json`, `…142646Z.json`, `…171914Z.json`).
- Schema-free C4N **failed** three prompts (`notes/overnight-p1-boundary.md`). That is a result.
- RQ2: identifier loss dominates C1/C3 (`rq2_codebook.json`).
- Step inflation on live C4 (`step_inflation.json`).

## Forbidden

- We beat ACON on AppWorld or official `nq_multi_8`.
- C4 peak is flat / does not grow with N.
- A5 was a pre-registered prediction.
- C4 generalises off planted `ANSWER=` / harbor markers.
- Overwriting Qwen tables with DeepSeek.
- Counting `watchdog_tokens` / `llm_error` as a policy fail.

## Three failure modes

`analysis/failure_modes_overnight.md`: resource vs information vs channel.

---

# FREEZE (2026-08-25) — write-up phase

Experiments are **frozen**. Live compute is blocked (InferX tenant quota; see
`analysis/inferx-why-down-20260825.md`) and unblocking it does not change any claim
below. No new policies, no new tasks, no fourth C4N prompt. Outline: `paper/OUTLINE.md`.

## Contribution, ranked by how well it survives a hostile examiner

1. **N\* + three-mode failure taxonomy.** No published compaction work reports the
   depth at which a policy first fails, or separates *resource* / *information* /
   *channel* failure. Methods contribution even if C4 were unremarkable.
   Weakness: the chain is our task; A5 was found after the N=15 failure.
2. **Negative P1 (C4N) + official NQ EM 0.167 vs C0 0.667.** The obvious
   "just LLM-extract the facts" fix fails, in the direction that explains our NQ
   result. Weakness: one harvest model, three prompts, three items.
3. **C4-regex as a collector** (slots + coverage gate + invertibility). The
   slots-off ablation is the right isolation. Weakness: **planted labels** — without
   them C4 becomes C4N, which fails.
4. **Live C6 costs more than C4 while matching success.** Answers "why not just
   re-read files?". Weakness: C6 is last-k + disk, not a real retriever; live T20 C6
   never finished.

The 278× slope ratio is a **supporting** number, not the contribution. Do not lead
the abstract with it, and do not lead with the GC framing.

## The three attacks, and the answers we will actually give

- **"It only works because you planted the markers."** *Correct, and measured.*
  Concede in the abstract; point at P1 and official NQ as the measurement of that
  dependence. Do not deflect with the GC analogy.
- **"You failed at N=15, fixed the renderer, then claimed N\*>36."** Show **both**
  sweeps. Pre-fix `horizon_oracle_20260816T162316Z.json` stays in the paper. A5 is
  labelled a diagnosis, not a prediction.
- **"No AppWorld, and live C6 already matches success."** Concede both. The claim is
  cost and identifier survival under a matched tool script, not that agents cannot
  recover by paying to re-read. State that C6 is not a retrieval-literature baseline.

## Additional forbidden moves during write-up

- Raising `max_tokens_episode` so C0 stops hitting its resource bound.
- Merging an OpenRouter / Ox Alpha column into the Qwen or DeepSeek tables.
- Reporting post-fix N\* without the 2e6 cap and the pre-fix N=15 failure in the
  same section.

---

# CORRECTIONS forced by adversarial review (2026-08-30)

Five candidate "breakthrough" ideas were adversarially attacked. **All five died.**
The attacks surfaced four defects in our own reporting. All four verified by hand
against the repo before being recorded here.

## 1. The slope numbers were inconsistent. CANONICAL VALUE FIXED.

Artifacts on disk contain C0 slopes of 6943.6667 (n=2 points — not a fit),
6774.2712, and 6788.565; C4 slopes of 27.4633 (n=4) and 24.4085 (n=5).

**Cite one fit only: `horizon_slopes_20260816T172755Z.json`**
- C0 **6788.565** tok/hop, n=5 (N=15,18,24,30,36), R² 0.99987
- C4 **24.4085** tok/hop, n=5, R² 0.98524
- ratio **278×**

The earlier "~24–27 tok/hop" phrasing above is **superseded**. Never quote the
n=2 C0 fit; two points cannot have an R².

## 2. Seeds 0–2 are NOT independent replications.

Verified: of 49 (condition, horizon) cells carrying ≥2 seeds, **44 are identical**
across seeds. The 5 that differ are all C4 and differ **only in `peak_tokens`**
(e.g. N=15: seed0 12724, seed1 13503, seed2 13503) — never in success, reason, or
steps. Seed 2 equals seed 1 at N=15.

Cause: `seals_for(n, seed)` returns the frozen SEALS_12 for N≤12 and varies only the
*extra* seals beyond 12; all seals are 4 characters, so token identity changes but
token length does not.

**Write:** "three corpus variants, none of which changed any success outcome."
**Do NOT write:** "replicated across three seeds", and do not compute a CI or a
significance test over them.

## 3. `slots.facts` is TELEMETRY for every policy, not working memory.

`harness/agent.py:231` calls `slots.update_from_tool(...)` unconditionally for all
policies; only C4 renders it (`compactor/policies.py:653`). So a fact can appear in
`slots.facts` for C1/C3/C6 while never having been in the model's context.

**Consequence — CHANNEL needs a scope rule.** CHANNEL means *a policy that has a slot
channel failed to emit through it*. C1/C2/C3/C5/C6 have no slot channel, so they can
never be CHANNEL-bound; their failures are INFORMATION by construction.

The existing taxonomy in `analysis/failure_modes_overnight.md` is **not** affected: it
assigns RESOURCE from `reason=cap_exceeded` + total vs cap, and INFORMATION from the
*ticket shape in `verify_stdout`* (a suffix of gold), not from slots presence. State
the scope rule explicitly so no reader reconstructs it the naive way.

`analysis/poison_audit_*.json` is also unaffected — it filters to C4/C4N only, both of
which render slots.

## 4. C4's T20 harvest is a KEYED JOIN, not a bare grep. Strengthens our Attack-1 answer.

`harness/slots.py:129-141`: read `harbor=` from the observation header, then
`if harbor not in line: continue`, then take `{{SEAL}}` from a surviving line.
Decoys read "Relay from **{a different harbor}** logged spare mark {{TOK}}" and are
filtered by the key, not by the brace syntax.

So the honest description is **not** "we grepped our own label". It is: *the seal is
the braced token that co-occurs with this document's own key*. C4 and C4N both saw
`{{...}}`; only C4 used the key. That is why the poison rate is 0.000 vs 1.000.

**Limit — do not overstate.** The join key comes from the *same observation's header*,
not from a previously protected slot. It is a local (k=1) join, not cross-document
state. Say k=1.

## Also killed, with the reason (do not re-propose)

- **Information-theoretic "absolute floor"** — SEALS_12 is hardcoded, so a policy
  memorising 12 constants passes while carrying zero bits; and ALPH is 32, not 36.
- **Belady's anomaly for context** — C1 is `steps[-k:]`, a strict subset chain, i.e. a
  stack algorithm under Mattson's inclusion property. The anomaly is provably
  impossible. One-line theorem, not an experiment.
- **"Conservatism inversion" as a design law** — one instance, and CWL was misread.
- **Destruction receipts / justification logs** — C4N justified all its evictions and
  still failed; measures whether a policy *spoke*, not whether it was *right*.

---

# ADDED 2026-09-10 — the live, marker-free result (T22 ref_chain)

## Allowed

- On T22 (eight read-only Python modules, one authoritative `RATE_Rnn` constant each
  among `_LEGACY/_PROPOSED/_DEBUG` decoys, then one edit to `target.py`), structural
  harvest of ordinary `CONSTANT = value` lines lets the coverage gate free the reference
  dumps. **Zero planted markers.**
- Oracle (fixed tool script, opaque test): consts-only **−82.9% peak vs C0**, all pass
  (`knob_sweep_20260910T080046Z.json`; re-confirmed after the test-file leak was closed).
- Live, Qwen3.6-35B, environment: grep disabled, shell limited to pytest, README and
  target placeholder pinned (neither contains an answer value), test file opaque:
  consts-only vs shipped C4, same 8 refs at the same 200-line read size, both pass:
  **peak −67.3% and −63.9% across two runs** (`knob_sweep_20260910T102102Z.json`,
  `…105208Z.json`). 8/8 facts held, 8 compact events, correct edit in one call.
- Mechanism findings from the same runs: (1) **premature free on partial read** — the
  gate certifies on any harvested fact, so a read that stops before the real constant
  frees the file on decoy coverage (clean batch: 2/8 held, six files freed, task failed);
  (2) **framing displacement** causes both the shallow reads and the blocked-action
  lock-in — pinning the task framing removed both (0 blocked calls in both arms).
- Read-size confound was pre-registered and resolved with logged `read_file` limits.

## Forbidden

- Citing any live T22 number from before the test-file fix (six runs; the answer was in
  `tests/test_target.py`). "First live pass" at k=32 is withdrawn.
- Citing run 2's total tokens (episode ended on a connection error after the correct
  write; total is truncated). Cite peak, or run 1's completed total.
- Presenting pinning as a default: it is an opt-in environment constraint applied to
  both arms equally. The general rule it implies — protect task framing — extends the
  existing "named in the goal" logic and must be stated as such.
- Claiming a second model family until DeepSeek completes (both arms died on transport).
- Claiming this transfers to open prose (it does not; NQ result stands as negative).

## 2026-09-10 — Full-read coverage gate (analysis/FULL_READ_GATE.md)
ALLOWED (oracle, deterministic, artifacts `knob_sweep_20260910T123737Z/123756Z/123832Z.json`):
- "Under paged reads (24 read steps, every ref read to EOF), shipped C4 FAILS T22 in the oracle
  (window clip drops r01–r06; finalizer wrote [0,0,0,0,0,0,797,911]); consts-only passes at
  20,446 and the full-read gate passes at 22,789 (−7.1% vs the failing shipped peak)."
- "The full-read gate never certifies a page of a file that was not observed to EOF; with
  400-of-922-line reads it frees nothing and sits at the shipped peak (29,042 vs 29,019)."
- "Adding a `const:` branch to dump_supports_fact left every C2 number unchanged."
- "Opt-in; default config untouched; T20/T21/T30/T31 unchanged vs consts-only."
FORBIDDEN:
- Any live-model number for C3_consts_fullread (none exists; compute unavailable 2026-09-10).
- Calling the paged oracle "agent behaviour" — it is a scripted reader that shows the mechanism.
- Presenting the gate as a peak improvement over consts-only (it is +11% dearer under paging;
  its claim is safety, i.e. closing the premature-free hole seen with DeepSeek's 15-line pages).
- The Cohere North Mini Code runs (`…122601Z`, `…122717Z`) as anything but transport_failure.


## 2026-09-15 — Second model family (Codestral) on T22, prompt v2
ALLOWED (artifacts `matrix_llm_20260915T043001Z.json`, `knob_sweep_20260915T043034Z/043058Z/043120Z/043146Z.json`;
the n=6 count on the first line also draws on the v2a runs `knob_sweep_20260915T043633Z/043649Z/043706Z.json`):
- "On Codestral (Mistral), consts-only + visited cut T22 peak by 66-67% vs full history (n=6, 6/6 verify.py pass across prompt v2 and the v2a ablation; peaks 8,729-8,988 vs C0 26,542)."
  CORRECTED 2026-09-20 (two defects in one line). (1) ", matching the Qwen gain" is STRUCK: it is a
  cross-family comparison, FORBIDDEN by the 2026-09-20 section I and by the governing sentence "No
  sentence may compare a Codestral number with a Qwen number." (2) The count "n=3, 3/3" was stale and
  disagreed with the ALLOWED line in section A; re-verified on 2026-09-20 against the artifacts, the
  six live Codestral C4_consts_visited runs on T22 all pass at peaks 8,784 / 8,798 / 8,988 (v2) and
  8,729 / 8,729 / 8,729 (v2a) against C0 26,542, i.e. -66.1% to -67.1%
  (`analysis/knob_sweep_20260915T043058Z/043120Z/043146Z/043633Z/043649Z/043706Z.json`,
  `analysis/matrix_llm_20260915T043001Z.json`). Section A is the canonical form of this line.
- "Shipped C4 frees nothing on T22 on Codestral (27,055 vs C0 26,542)."
  (`analysis/knob_sweep_20260915T043034Z.json`, arm `A0_baseline`;
  `analysis/matrix_llm_20260915T043001Z.json`)
  CORRECTED 2026-09-20: "for either family" is STRUCK - it licenses a Codestral/Qwen pairing in one
  sentence, FORBIDDEN by section I. The Qwen T22 row is frozen history and may not travel with this one.
- "Every compacted Codestral episode, pass or fail, held all 8 constants: no channel information loss."
- "Under the default prompt, Codestral emitted the prompt's other-task example strings as fake tool output after
  compaction (1/4 completions); removing the examples restored 3/3." (mechanism + fix, both artifact-backed)
FORBIDDEN:
- Presenting Qwen and Codestral as the same prompt condition.
- Attributing the v2 recovery to example removal alone before v2a is recorded.
- Any Codestral number without ASCC_PROMPT stated.
- Calling the default-prompt Codestral failures a compaction information loss (facts were held).
- 2026-09-15 04:40Z: v2a ablation recorded -> the "attribute to example removal alone" and "before v2a" restrictions above are LIFTED. Allowed: "Removing the prompt's other-task example strings alone restored Codestral completion (v2a 3/3 vs default 2/7) at unchanged peak." v2a ablation (examples removed, no added rule): 3/3 pass, peak 8,729/8,729/8,729 (-67.1% vs C0 26,542), totals 22,105/22,078/22,140, 14 steps each, zero text-only turns (`knob_sweep_20260915T043633Z/043649Z/043706Z.json`).
- 2026-09-15 04:45Z ACCOUNTING: Codestral TOTAL-token columns are citable only from runs with per-step
  logging (`knob_sweep_20260915T044010Z.json` onward: ~72-77k for consts+visited, 14-15 steps). Earlier
  Codestral totals (22k) and the Qwen T22 totals (19-23k) are FORBIDDEN until re-derived. Peaks unaffected.
  Never compare oracle (chars/4) peaks with live (API) peaks; the local estimator is ~1.9x low on code.

## 2026-09-15 05:20Z — Codestral core table
ALLOWED: shipped C4 vs C0 peak −84.4% on T30 and −92.2% on T31 with verify.py passes (matrix_llm_20260915T045920Z.json, n=1, prompt v2 + tool shim). T22 consts+visited −66/−67% (n=6). Harness compatibility fixes (prompt v2, tool shim) as method notes.
FORBIDDEN: any T20 compaction claim for Codestral (closed as a model limit; C0 also fails); T21 as a stable shipped-C4 result (1/2); Codestral vs Qwen under one prompt; total-token columns before per-step logging.

**RETRACTED 2026-09-20 for the T31 half.** The -92.2% / -92% figures in this block are the ORIGINAL
T31 corpus, which leaked the other questions' answers through its rumour lines and used
world-knowledge answers, so a compacted run could pass after reading one evidence file of eight
(analysis/CODESTRAL_TABLE.md; the hop-coverage column). Both numbers are struck. The citable
replacements are the leak-free code-answer variants: T31C shipped C4 2/3 at 8,116 and 8,224 against
C0 88,755, a 90.7% reduction with 8 of 8 evidence files read in every counted pass, and T30C 3/3 at
-83.6% with 8 of 8 (analysis/CODESTRAL_TABLE.md, matrix_llm_20260915T144916Z / 144956Z / 145029Z,
knob_sweep_20260915T145231Z / 145415Z). The T30 half of this block survives only as the T30C row.
No T31 or T30 live number may be quoted as procedure evidence.

## 2026-09-15 05:30Z — Codestral core table at n=3 (seeds 0-2; artifacts in CODESTRAL_TABLE.md)
ALLOWED: 'On Codestral, shipped C4 completes T30 3/3 at −84% median peak vs C0 and T31 2/3 at −92%; on the marker-free coding task T21 it completes 1/3 vs C0 3/3.' The T21 drop is a finding (compaction lowers completion on this model/task), not a bug to hide.
FORBIDDEN: T31 as 3/3; any T20 statement for Codestral; presenting T21 shipped-C4 as neutral.

**RETRACTED 2026-09-20 for the T31 half.** The -92.2% / -92% figures in this block are the ORIGINAL
T31 corpus, which leaked the other questions' answers through its rumour lines and used
world-knowledge answers, so a compacted run could pass after reading one evidence file of eight
(analysis/CODESTRAL_TABLE.md; the hop-coverage column). Both numbers are struck. The citable
replacements are the leak-free code-answer variants: T31C shipped C4 2/3 at 8,116 and 8,224 against
C0 88,755, a 90.7% reduction with 8 of 8 evidence files read in every counted pass, and T30C 3/3 at
-83.6% with 8 of 8 (analysis/CODESTRAL_TABLE.md, matrix_llm_20260915T144916Z / 144956Z / 145029Z,
knob_sweep_20260915T145231Z / 145415Z). The T30 half of this block survives only as the T30C row.
No T31 or T30 live number may be quoted as procedure evidence.

## 2026-09-15 05:40Z — Codestral raw-window frontier
**SUPERSEDED 2026-09-20 in part - see section C and section I of the 2026-09-20 block.**
ALLOWED: 'On Codestral, shipped C4 at k_raw=4 completes T31 3/3 at −80% peak vs C0 (17,590 vs 88,596) and T21 2/3; at k_raw=2 it completes T31 2/3 and T21 1/3.' Artifacts listed in CODESTRAL_TABLE.md.
FORBIDDEN: k_raw=4 T21 as reliable (2/3); visited_set as a general loop fix (worked on T22 only, T31 1/3).
FORBIDDEN, added 2026-09-20: 'The reliable raw window is model-specific (Qwen: 2, Codestral: 4)' - STRUCK
from the ALLOWED line above. It pairs a Qwen number with a Codestral number in one sentence, which section I
forbids ("Any transfer, cross-family or model-ranking claim, including 'model-specific raw windows'"), and
section C already revokes it in the same words. This line is the third of the three unrevoked cross-family
ALLOWED sentences found on 2026-09-20; the other two were on the 2026-09-15 T22 block above. The surviving
T31 live numbers on this line remain subject to the 2026-09-15 15:10Z restriction (no live T31 number as
evidence the procedure ran).

## 2026-09-15 06:40Z — Chooser (C7) and paging framing (analysis/CHOOSER_RESULTS.md, PAGING_REPLAY.md, PAGING_THEORY.md)
ALLOWED:
- "Of 96 replayed trajectories, 23 carry a re-read; 16 carry the loop signature of `bench/labels.py`
  (>= 4 reads with re-read fraction >= 0.30, or one path read >= 4 times), of which 4 still verified.
  6 of the 53 passing runs carry a re-read (median 0, maximum 27) against 17 of the 43 failing runs,
  so a re-read is not by itself a failure signal; the heaviest miss storms - T31 at 92-116 reads over
  11-13 distinct pages - have working sets larger than any raw window we allow, but small working sets
  loop too." (`analysis/paging_replay_20260915T063310Z.json`; loop flags for the
  same run directories in `analysis/failure_labels_20260920T053418Z.json`, thresholds in `bench/labels.py`)
  CORRECTED 2026-09-20: the previous wording of this line ("every passing run had zero re-reads; every
  looping run was a miss storm whose working set (>= 9 pages) exceeded any window we allow") was
  falsified by the artifact it cited - see the FORBIDDEN block below.
  ALIGNED 2026-09-21: the passing/failing split and the "but small working sets loop too" qualifier are
  added here so that this line and the ALLOWED line in section B of the 2026-09-20 block are the SAME
  sentence; the two may not drift apart again, and neither may be read as licensing what the FORBIDDEN
  block below forbids. Re-verified against `analysis/paging_replay_20260915T063310Z.json` on
  2026-09-21: 96 rows, 53 `success=true`, the six passing `n_rereads` values 8 / 1 / 2 / 1 / 10 / 27
  (median over all 53 passing rows 0, maximum 27), 17 of the 43 non-passing rows with `n_rereads>0`,
  23 of 96 overall; and against `analysis/failure_labels_20260920T053418Z.json`, 16 of the 96 run
  directories carry `signals.loop`, of which 4 have `success=true`. Heaviest storm T31 C4 at 116 reads
  over 13 distinct pages; smallest looping run T21 C4 seed 0 at 5 reads / 3 re-reads / 2 distinct pages.
- "On the four looping C7 runs in the replay that carry a ratio, all on T31, at the observed final
  window k = 6, the controller's NON-COMPULSORY misses are 27 / 34 / 34 / 32 - exactly equal to LRU(6)
  on the same sequence (ratio 1.00 in all four) - and 2.67x to 3.00x the hindsight Belady optimum at
  the same window, under the theorem's bound of 6." (`analysis/paging_replay_20260915T063310Z.json`,
  fields `live_misses_c7`, `ratio_c7_over_opt_kfinal`, `ratio_c7_over_lru_kfinal`, `k_obs_final`;
  `analysis/PAGING_THEORY.md` Theorem)
  CORRECTED 2026-09-20: the previous wording ("on the looping runs the controller's misses equal
  LRU(6)'s exactly and are 2.7-3.0x Belady OPT(6)") licensed a general claim about "the looping runs"
  that the artifact does not support, and it dropped the non-compulsory qualifier. Re-verified against
  the artifact: only 4 of the 96 rows carry `ratio_c7_over_opt_kfinal` at all (3.0, 2.83, 2.83, 2.67),
  all four `T31_C7_llm_s0_*` - 062046Z (C7_undo_only, 37 reads / 10 distinct pages, the one that still
  verified), 062213Z, 062356Z (C7_undo_only) and 062748Z (C7_safe_narrow) - while 16 of the 96 rows
  carry the loop signature. The ratio therefore rests on FOUR looping episodes and must say so in the
  same sentence. This is now identical to the ALLOWED line in section B of the 2026-09-20 block, which
  is the canonical form; the two may not drift apart again. Quoting "2.7-3.0x" without the word
  non-compulsory is separately FORBIDDEN by section B (raw miss totals give 1.91-2.00x on those four
  rows, a different quantity).
- "On T21 the fetch-on-miss controller lifts completion from 1/3 to 3/3 at 3.1-4.7k peak." (knob_sweep_20260915T062209Z/062352Z/062505Z)
- "On T31 no window setting ends a loop once entered; fixed k=4 avoided it 3/3, start-at-4 2/3, start-at-2 1/3
  (n=3 each): the loop is a model decision at one step, not a cache-size effect." (CHOOSER_RESULTS.md)
- "A one-line loop notice breaks the loop (19 steps / 78k vs 45 steps / 610k) without recovering correctness." (knob_sweep_20260915T063631Z)
- "Safe-narrow and loop-break arms produced the cheapest T31 completions on record: 6,921 peak and
  17,766 total, in 2 of 3 runs. Pre-leak-fix T31 corpus: cost observation only, no percentage against
  full history, not re-run on T31C." (`analysis/knob_sweep_20260915T062906Z.json`,
  `...062919Z.json`; the third run `...062853Z.json` died on `watchdog_tokens` at 23,532 / 610,487)
  CORRECTED 2026-09-20: "-92% vs C0" is STRUCK. The peak and total are right, but the percentage is
  computed against full history on the ORIGINAL leaky T31 corpus, which `paper/DRAFT_results.md` §9
  refuses in terms ("that corpus leaked the other answers, so the figure is reported as a cost
  observation only and no percentage against full history is quoted from it. The knob has not been
  re-run on T31C"), and which `analysis/SUPERVISOR_BRIEF_20260920.md` records as retracted ("The
  headline -92.2% peak saving (6,943 vs 88,596) is retracted"). The 2026-09-15 15:10Z block below
  already forbids live T31 numbers as procedure evidence; this line was still licensing one. "17.8k
  total" is also replaced by the artifact value 17,766.
FORBIDDEN:
- **"Every passing run had zero re-reads."** - FORBIDDEN: falsified by the artifact that sentence
  cited. In `analysis/paging_replay_20260915T063310Z.json` six rows have `success=true` and
  `n_rereads>0`: `T22_C4_llm_s0_20260915T041102Z` (arm A0_baseline, 18 reads / 8 re-reads),
  `T30_C4_llm_s0_20260915T045823Z` (10/1), `T30_C4_llm_s1_20260915T051933Z` (11/2),
  `T30_C4_llm_s2_20260915T052324Z` (10/1), `T31_C4_llm_s0_20260915T052921Z` (23/10) and
  `T31_C7_llm_s0_20260915T062046Z` (37/27). The aggregate `analysis/PAGING_REPLAY.md` shows it too
  ("T30 | C4 | codestral | 4 | 3 | 10.0 | 9.0 | 1.0 ...": 3 of 4 passes at a median of 1 re-read).
- **"Every looping run was a miss storm whose working set exceeded any window we allow."** -
  FORBIDDEN: same artifact. `T21_C4_llm_s0_20260915T045707Z` is labelled LOOP with 5 reads, 3 re-reads
  and 2 distinct pages, and the Codestral run `T22_C4_llm_s0_20260915T043325Z` has 57 reads / 46
  re-reads at a working set of k* = 3; `T22_C4_llm_s0_20260911T020500Z` (47 reads / 41 re-reads over 6
  distinct pages) shows the same shape but is a `cohere/north-mini-code:free` run and may not stand
  beside a Codestral number without that label. Say "the heaviest miss storms", never "every looping
  run".
- Claiming the controller stops loops (P1 falsified); claiming any T31 arm is reliably > 2/3 except fixed k=4 (n=3).
- Presenting the theorem as covering agents in general: assumption A2 (fixed request sequence) is violated and we say so.
- Any NQ/prose claim until P3 is recorded.

- 2026-09-15 06:45Z P3 recorded: ALLOWED 'On Codestral, the chooser matched full-history EM on an 8-item NQ subset (0.156 = 0.156) at -59% peak and -56% total.' FORBIDDEN: 'prose recovered', any cross-model NQ comparison (Qwen C0 0.406 vs Codestral 0.156), and any probe claim (falsified).

- 2026-09-15 06:50Z divergence probe: ALLOWED 'At the recorded decision prompt Codestral re-entered the loop 3/10 times with a 2-page window, 0/10 with a 4-page window, and with all pages raw chose to keep reading unread evidence 10/10: the raw window selects the plan.' (divergence_probe_20260915T064822Z.json, n=10 per variant, one captured prompt). FORBIDDEN: generalising beyond T31/Codestral; calling the k=10 re-read a loop (it is an unread page).

- 2026-09-15 07:00Z divergence probe pooled (two artifacts): loop entry 3/20 at window 2 vs 0/30 at windows 3-6 (Fisher p=0.058); all-raw read-unread 10/10. Say 'suggestive' for the window-loop link and 'robust' for the plan switch. FORBIDDEN: p(loop)=0.3 (superseded by 3/20).

## 2026-09-15 07:30Z — after the literature check (paper/DRAFT_related.md)
FORBIDDEN: "we frame compaction as paging" as a novelty; "first to define a Belady optimum for context" (Neural
Paging 2603.02228 did); "first page-fault accounting for context" (Demand Paging 2603.09023 did); "per-step
reversible compaction is new" (ACE 2606.31564); "re-invocation-aware per-tool retention is new" (TRACER 2608.29363).
ALLOWED: "first competitive ratio measured for a live agent policy against a hindsight Belady optimum on real
agent traces"; "certified notes: fact requests cannot miss (A1), which none of the lossless-archive systems certify";
"policy-dependent access measured directly at a recorded decision prompt (empirical counterpart of Neural
Paging's Theorem 4)"; "miss-triggered automatic rehydration among qualitatively different methods, and the
finding that miss-triggered widening does not end an entered loop".

## 2026-09-15 15:00Z — after citation verification (agent report; ids checked on arXiv)
FORBIDDEN: "first to show compaction fails through behaviour rather than information loss" (2608.16370, 2608.06503,
2602.03664 precede us); citing 2608.01056 as a failure labeler (it is a control-instruction compression benchmark);
citing 2605.08563 for "capped loss / miss streak" (its Theorem 6.1 is clean-restart dominance).
ALLOWED: "we add prompt-level evidence per failure shape, the decision-step measurement, and the window-shape gating
of prompt-literal cascades"; "our competitive ratio on real traces equals the cyclic-scan value s/(s-k), which
confirms Neural Paging's Theorem 4 premise rather than extending it".

## 2026-09-15 15:10Z — T31 invalidated as a procedure result; T30 stands with hop coverage
FORBIDDEN: any live T31 peak/pass number as evidence compaction preserved the procedure (rumour leak + world-knowledge
answers; shipped completes 0/3 on the leak-free T31B; K4 passes T31B reading 2-3/8 files). The divergence probe's "act"
rows as "the model acted on its notes" (it answered from knowledge).
ALLOWED: T30 shipped C4 -84% with hop coverage 8/8 on both T30 and T30B (n=3 each); the T31 leak itself as a finding
about compaction evaluation ("maintained accuracy is not evidence the procedure ran; report hop coverage"); T31 oracle
numbers (fixed script, all hops). T31C/T30C (code answers) numbers once recorded.

## 2026-09-16 — T31C / T30C (code answers, no leak, no world knowledge): the citable clue-chain numbers
ALLOWED: "On the hop-enforcing clue chain (T31C) shipped C4 completes 2/3 reading all eight evidence files at -91% peak
vs full history (8,116 / 8,224 vs 88,755); on T30C 3/3 at -84% median with 8/8 files" (artifacts above, n=3).
Hop coverage must be printed next to every QA number from now on. K4 on T31C: 2/3 valid passes at 12,931 and
12,944 (-85.4% vs C0 88,755), both reading 8/8 evidence files to EOF; 1 verify_failed at 18,118 (3/8 files);
2 transport failures excluded (`llm_error:APIConnectionError`)
[`analysis/knob_sweep_20260915T145858Z.json`, `analysis/knob_sweep_20260916T065522Z.json`,
`analysis/knob_sweep_20260916T065549Z.json`, transport `analysis/knob_sweep_20260915T150049Z.json` and
`...150224Z.json`, hop coverage `analysis/hop_coverage_20260918T141208Z.json`]. The rerun is recorded; the
embargo is lifted.
CORRECTED 2026-09-20: the previous wording ("K4 on T31C: 1 valid pass (12,931, -85%), two transport failures;
cite only after the rerun") is STRUCK. It was stale: the rerun happened and is on disk, so the count was wrong
and the embargo forbade what `paper/DRAFT_results.md` §6 and `paper/OUTLINE_v2.md` §6 already publish ("the
4-page window passes 2/3 at 12,931 and 12,944 (-85%)").
FORBIDDEN: the original T31/T30 live numbers without the leak note.

---

# 2026-09-20

Covers everything added since the 2026-08-21 sheet above: the certificate claim, the measured
competitive ratio, the divergence probe, the chooser's confirmed and falsified predictions, the
leak-fix and hop-coverage rule, the hazard negative, the ACON grounding audit, the two new tasks, and
the single-model constraint. Every ALLOWED line carries the artifact it is read from; every FORBIDDEN
line carries the reason it is forbidden. Earlier sections are not superseded except where said.

Four sentences that govern the whole section:

- **"An oracle arm sweep is task validity, not a policy result."** The oracle is a deterministic local
  script with no model; it never re-reads, so C7's miss controller can never fire and no arm ordering
  it produces transfers to an agent.
- **"No sentence may compare a Codestral number with a Qwen number."** (Nor with a DeepSeek number.)
  One model this round; the other tables are frozen history.
- **"No sentence may say the learned rule works."**
- **"No live number from the 2026-09-19 round exists yet."**

## A. The certificate claim (C4 coverage gate)

ALLOWED
- "A tool observation is freed only after a verifiable fact has been extracted from it and traced back
  to it (`dump_supports_fact`, invertibility check, coverage gate)." (method statement;
  `compactor/policies.py`, `harness/slots.py`)
- "On T22, live on Codestral with grep off, shell limited to pytest, README and target pinned and the
  test opaque, consts-only + visited cut peak by 66-67% vs full history at 6/6 verify passes (peak
  8,729-8,988 vs C0 26,542)." (`analysis/knob_sweep_20260915T043058Z/043120Z/043146Z/043633Z/043649Z/043706Z.json`,
  `analysis/matrix_llm_20260915T043001Z.json`, `analysis/CODESTRAL_TABLE.md`)
- "Of 697 recorded runs, 44 are labelled CHANNEL (verify failed while the slot channel held every
  required fact) and 27 INFORMATION (a required fact missing), under a fixed-precedence deterministic
  labeller with no model call." (`analysis/FAILURE_LABELS.md`,
  `analysis/failure_labels_20260918T140926Z.json`)
- "On T22 the 12 INFORMATION labels in the corpus are all oracle-script runs from the 2026-09-10
  builds, including C0, which has no compactor; no live T22 run is labelled INFORMATION." (same
  artifact)

FORBIDDEN
- "No compacted run ever lost a fact" / "facts always survive compaction" - FORBIDDEN: the corpus
  carries 27 INFORMATION labels; the certified-channel property is scoped to the gated arms under
  prompt v2, not to the corpus.
- Reading a CHANNEL label as a channel failure for a policy that does not render slots - FORBIDDEN by
  the 2026-08-30 scope rule: `slots.facts` is telemetry for every policy.
- "-67% on two model families" - FORBIDDEN this round: one model; the 2026-09-10 Qwen row may be
  cited only as frozen earlier history, never beside a Codestral number as a family comparison.
- Any T22 live number from before the test-file fix (still forbidden, 2026-09-10 section).

## B. The measured competitive ratio

ALLOWED
- "On the four looping C7 runs in the replay, all on T31, at the observed final window k = 6, the
  controller's non-compulsory misses are 27 / 34 / 34 / 32 - exactly equal to LRU(6) on the same
  sequence (ratio 1.00 in all four) - and 2.67x to 3.00x the hindsight Belady optimum at the same
  window." (`analysis/paging_replay_20260915T063310Z.json`, fields `live_misses_c7`,
  `ratio_c7_over_opt_kfinal`, `ratio_c7_over_lru_kfinal`; `analysis/PAGING_THEORY.md`)
- "Of 96 replayed trajectories, 23 carry a re-read; 16 carry the loop signature of `bench/labels.py`,
  of which 4 still verified. 6 of the 53 passing runs carry a re-read (median 0, maximum 27) against
  17 of the 43 failing runs, so a re-read is not by itself a failure signal; the heaviest miss storms
  have working sets larger than any raw window we allow, but small working sets loop too."
  (`analysis/paging_replay_20260915T063310Z.json`; loop flags for the same run directories in
  `analysis/failure_labels_20260920T053418Z.json`, thresholds in `bench/labels.py`. Re-verified against
  both artifacts on 2026-09-20: 96 rows, 53 `success=true`, the six passing `n_rereads` values
  8 / 1 / 2 / 1 / 10 / 27, 17 of the 43 non-passing rows with `n_rereads>0`, and 16 of the 96 run
  directories carrying `signals.loop` of which 4 have `success=true`; the heaviest storm is T31 C4 at
  116 reads over 13 distinct pages, the smallest looping one T21 C4 seed 0 at 5 reads / 3 re-reads over
  2 distinct pages. Same wording as `paper/DRAFT_results.md` section 7 and as the ALLOWED line in the
  2026-09-15 06:40Z block, which is the canonical form.)
  CROSS-REFERENCE, binding: the 2026-09-15 06:40Z FORBIDDEN block above - the entries **"Every passing
  run had zero re-reads."** and **"Every looping run was a miss storm whose working set exceeded any
  window we allow."** - is NOT superseded by this 2026-09-20 section and governs this line. The
  previous ALLOWED wording here ("every passing run had zero re-reads; looping runs are miss storms
  whose working set exceeds any window we allow") was a FALSE ALLOWED: it licensed verbatim the
  sentence that block declares FORBIDDEN, and its own parenthetical ("23 of the 96 rows carry a
  re-read") falsified it. Never write "every passing run", "zero re-reads" or "every looping run";
  write "the heaviest miss storms". The two sections cannot be read as licensing opposite sentences.
- "A competitive ratio measured for a live agent policy against a hindsight Belady optimum on real
  agent traces." (positioning, with the prior art of 2603.02228 / 2603.09023 / MemGPT cited. Scope
  that travels with every ratio sentence: the measurement rests on four looping episodes, all T31,
  all C7 - the only four rows of the 96 that carry `ratio_c7_over_opt_kfinal` at all, 3.00 / 2.83 /
  2.83 / 2.67. It is never a property of the 96 replayed trajectories.)

FORBIDDEN
- "2.7-3.0x" without saying the ratio is over **non-compulsory** misses at k = 6 - FORBIDDEN: the
  denominator is the optimum's non-compulsory misses; quoting raw miss totals gives 1.91-2.00x on
  those same four rows (37/19, 44/22, 44/22, 42/22) and is a different quantity.
- Any T31 pass/peak number attached to this ratio as evidence the procedure ran - FORBIDDEN: the
  original T31 corpus leaked the other answers (2026-09-15 15:10Z section). The ratio is a statement
  about the read sequence only.
- "First to define a Belady optimum for context" / "first page-fault accounting for context" -
  FORBIDDEN, prior art (2603.02228, 2603.09023); the 2026-09-15 07:30Z restriction stands.
- Presenting the theorem as covering agents in general - FORBIDDEN: assumption A2 (fixed request
  sequence) is violated by our own data and we say so.

## C. The divergence probe

ALLOWED
- "At the recorded decision prompt, with a 2-page raw window the model re-entered the loop 3/20 times;
  with 3, 4 or 6 raw pages it wrote the answers 30/30; with all pages raw it kept reading unread
  evidence 10/10." (`analysis/divergence_probe_20260915T064822Z.json`,
  `analysis/divergence_probe_20260915T065814Z.json`)
- "An independent 5-way classifier re-derived the same counts from both probe artifacts: at the
  recorded 2-page window ACT 17 / REREAD 3 of n = 20 (expected 17 / 3, pass), k = 3 / k = 4 / k = 6
  ACT 10/10 each, all-raw READ-UNREAD 10/10." (`analysis/hazard_classify5_check_20260920T041018Z.json`,
  Gate W2)
- "The window-to-loop link is suggestive at this n (Fisher p = 0.06); the plan switch at full raw
  context is robust."

FORBIDDEN
- "The model acted on its notes" for the ACT rows - FORBIDDEN: the leaky T31 prompt means it could
  answer from the leaked page; ACT means "wrote answers", not "ran the procedure".
- Generalising beyond T31 / this one captured prompt / this model - FORBIDDEN: n = 1 prompt.
- "p(loop) = 0.3" - FORBIDDEN, superseded by the pooled 3/20.
- Calling the all-raw k = 10 behaviour a loop - FORBIDDEN: it is a read of an unread page.
- "The reliable raw window is model-specific (Qwen 2, Codestral 4)" - FORBIDDEN this round: it is a
  cross-family comparison (see section I).

## D. The chooser: confirmed and falsified predictions

ALLOWED (confirmed)
- "Under fetch-on-miss the coding task rose from 1/3 to 3/3 at 3.1-4.7k peak."
  (`analysis/knob_sweep_20260915T062209Z/062352Z/062505Z.json`, `analysis/CHOOSER_RESULTS.md`)
- "On the 8-item ACON slice the chooser matched full-history item-EM (0.156 = 0.156) at mean peak
  3,822 vs 9,405 (-59%) and mean total 44,769 vs 101,035 (-56%)."
  (`analysis/ACON_GROUNDING_20260919T141339Z.md` aggregate table; source runs
  `analysis/acon_nq_20260915T064003Z.json`)
- "It matched that EM while making fewer evidence reads (7.1 vs 8.1 per run) and observing gold in
  fewer pages (0.344 vs 0.406)." (same artifact - this caveat must travel with the -59% sentence)

ALLOWED (falsified, and reported as such)
- "Miss-triggered widening does not end a loop once entered." (`analysis/CHOOSER_RESULTS.md`)
- "A one-line loop notice breaks the loop (19 steps / 78k vs 45 steps / 610k) without recovering
  correctness." (`analysis/knob_sweep_20260915T063631Z.json`)
- "The one-minute sizing probe was falsified and replaced by the divergence probe."

FORBIDDEN
- "The controller stops loops" - FORBIDDEN: P1 falsified and reported.
- "Prose recovered" - FORBIDDEN: EM is matched, not improved, and every arm sits near the extractive
  ceiling.
- The -59% peak sentence without the fewer-evidence-reads caveat - FORBIDDEN: the audit shows the
  saving is partly bought with less reading.
- Any cross-model NQ comparison - FORBIDDEN (section I).

## E. The leak fix and the hop-coverage rule

ALLOWED
- "Maintained accuracy is not evidence the procedure ran; report hop coverage." (methods statement,
  arising from the T30/T31 leak)
- "Hop coverage is printed beside every QA number: required evidence pages actually read, to EOF."
  (`bench/metrics/hop_coverage.py`, `analysis/hop_coverage_20260920T052457Z.json`)
- "T30C 3/3 at -84% median peak with 8/8 files; T31C 2/3 at -91% peak with all eight evidence files
  read." (2026-09-16 section artifacts; the hop-coverage rule applies to both)
- "The leak audit checks every non-answer corpus line against gold and flags guessable answer shapes."
  (`bench/leak_audit.py`, `analysis/leak_audit_20260920T052218Z.json`)

FORBIDDEN
- Any QA number printed without its hop coverage - FORBIDDEN by the 2026-09-16 rule.
- The original T30/T31 live numbers without the leak note - FORBIDDEN (2026-09-15 15:10Z).
- "The leak audit proves the task is unguessable" - FORBIDDEN: it flags shapes (T23 carries 16
  `short_number` soft flags); only the closed-book parametric floor measures guessability, and that
  floor has not been run.

## F. The hazard negative (Track A' D1)

ALLOWED
- "On 122 Codestral prompt-v2 episodes (1,806 clean observation rows, 1,115 pre-loop rows, 106
  positive, base rate 0.0951, label obs_k4), the pre-registered endpoint - pooled leave-one-task-out
  AUROC - is 0.6504 against a 0.65 bar, a margin of 0.000439."
  (`analysis/hazard_20260920T052000Z.json`, `analysis/HAZARD_FIT_20260920T052000Z.md`; dataset
  `analysis/page_dataset_20260920T043612Z.json`)
- "That margin does not survive its guards: label-permutation null 0.5526 on the same metric; cluster
  bootstrap p(AUROC >= 0.65) = 0.5040; the unregistered L2 penalty moves it over 0.5845-0.6867 and
  flips K1 inside the grid; 6 of 9 task folds carry a positive; 509 of 1,115 rows sit in zero-positive
  folds; one task holds 73 of 106 positives; per-task base rate alone scores 0.8389 in sample;
  within-task diagnostic 0.6874; dump-verified episodes only 0.5759; across six label definitions
  0.5568-0.6543." (same artifacts)
- "Verdict: P1-preloop NOT MET and not decidable on this corpus; K1 recorded UNRESOLVED and acted on
  as FIRED; D1 collapses to C7 defaults; K1b does not fire (31.11% vs the 95% it would need)."
- "A per-page eviction hazard learned from model-free features does not generalise across tasks on our
  122 recorded episodes; what looks like signal is between-task separation."
- "The registered depth-3 GBDT arm was never fitted (sklearn is blocked on this machine)." (limit,
  stated with the result)
- "A fix had renamed the pre-registered endpoint to the within-task estimator after the data were
  seen; that is not allowed, so the pooled value is reported as the endpoint and the within-task value
  as a diagnostic. Both readings give the same action." (process note)

FORBIDDEN
- **"The learned rule works"**, in any wording - FORBIDDEN: the endpoint is NOT MET and not decidable.
- "AUROC 0.65 clears the pre-registered bar" as a positive result - FORBIDDEN: margin 0.000439, null
  0.5526, bootstrap 0.504, and the verdict flips on an unregistered penalty.
- Citing the within-task 0.6874 as the endpoint - FORBIDDEN: post hoc endpoint substitution.
- Citing P1-preloop as met from this run, on either number - FORBIDDEN, stated in the artifact itself.
- Citing the grouped-by-trajectory 0.7783 / 0.8113 as evidence of page-level signal - FORBIDDEN: the
  per-task base rate alone scores 0.8389 in sample.
- Reporting the hazard result without the 6-of-9-folds and 73-of-106-positives guards - FORBIDDEN:
  without them the number reads as page hazard rather than task composition.

## G. The ACON grounding audit

ALLOWED
- "Every recorded ACON nq_multi_8 run was re-scored with the benchmark's own scorer and each correct
  answer checked against the text the agent observed, by re-executing its reads against the preserved
  workspace: 101 runs found, 87 audited, re-scored EM agrees with each run's recorded EM 87/87."
  (`analysis/ACON_GROUNDING_20260919T141339Z.md`, `analysis/acon_grounding_20260919T141339Z.json`,
  `bench/metrics/acon_grounding.py`)
- "On our Codestral slice (8 runs per condition, one per nq_multi_8 instance, 8 questions each = 64
  item-questions; seed 0): item-EM 0.156 (C0), 0.219 (C4), 0.156 (C7); extractive ceiling 0.375;
  gold present in an observed page 0.406 / 0.406 / 0.344; grounded-correct 0.156 / 0.203 / 0.156; of
  34 correct Codestral answers, 1 was ungrounded."
- "Our own slice does not show accuracy maintained without grounding; every arm sits near the
  extractive ceiling, which is the validity point we make."
- "The audit flags three recorded runs that read `gold.json` (answer-key leak); all three are
  pre-Codestral." (audit-quality fact, reported without comparison)

FORBIDDEN
- "Compaction preserves accuracy without grounding" - FORBIDDEN on our data: 1 of 34 correct Codestral
  answers is ungrounded.
- Quoting the DeepSeek or Qwen ungrounded-correct rows beside a Codestral row - FORBIDDEN (section I).
- "C4 beats C0 on prose (0.219 vs 0.156)" as a result - FORBIDDEN: n = 8 runs over 8 distinct
  instances, one seed, and the gap is 4 of 64 questions.
- Any claim about ACON's published numbers as a head-to-head - FORBIDDEN (standing since 2026-08-21).

## H. The two new tasks (T32C, T23)

ALLOWED
- "T32C_ledger_chain: a 12-hop clue chain with unguessable 6-character answers, rebuilt at T31C's
  exact page geometry so hop count (8 -> 12) is the only difference. Oracle C0 PASS, peak 133,768,
  total 1,690,960, 30 steps; C1 FAIL; leak audit PASS (0 leak lines, 0 of 12 guessable); hop coverage
  12/12 to EOF." (`analysis/matrix_oracle_20260920T052322Z.json`,
  `analysis/leak_audit_20260920T052218Z.json`, `analysis/hop_coverage_20260920T052457Z.json`;
  generator `tasks/T32C_ledger_chain/make_corpus.py`)
- "T23_config_drift: 16 reference modules of 241-682 lines, every ref spanning at least two 200-line
  pages, with the authoritative RATE line beyond page 1 in 8 of 16. Oracle C0 PASS, peak 61,375, total
  1,304,587, 48 steps; C1 FAIL; leak audit PASS with 16 `short_number` soft flags; hop coverage 16/16
  to EOF." (same artifacts; generator `tasks/T23_config_drift/build_t23.py`)
- "Oracle arm sweep, task validity only: T32C A0 PASS 7,780 | C3_consts_fullread PASS 7,780 |
  C4_consts_visited PASS 7,943 | C7_full PASS 7,764 | K4 PASS 18,783 | C1_k8_obs FAIL 44,242. T23 A0
  FAIL 13,738 | K4 FAIL 13,723 | C7_full FAIL 13,723 | C1_k8_obs FAIL 13,225 | C3_consts_fullread PASS
  12,510 | C4_consts_visited PASS 12,136." (`analysis/knob_sweep_20260920T052435Z.json`)
- "On T23 the oracle separates the arms: only `C3_consts_fullread` (PASS, peak 12,510) and
  `C4_consts_visited` (PASS, peak 12,136) complete; `A0_baseline` (13,738), `K4_shipped_kraw4`
  (13,723), `C7_full` (13,723) and `C1_k8_obs` (13,225) all verify_failed."
  (`analysis/knob_sweep_20260920T052435Z.json`; task validity only, the oracle qualifier stays attached)
- "The task-entry gate was replaced before any live call and tightened: estimated live C0 total
  <= 400k tokens AND C0 peak >= the extended task's peak, plus the existing leak audit, floor and
  must-pass rules; on the oracle the re-geometry raised every T23 arm's peak by 2.1x to 3.4x without
  changing any arm's verdict (five arms measured both before and after)." (Amendment 1,
  `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`; the before/after figures from
  `analysis/knob_sweep_20260919T141556Z.json` and `analysis/knob_sweep_20260920T052435Z.json`)
  CORRECTED 2026-09-20: "made T23 harder for four of six arms" is STRUCK. Re-verified against both
  sweeps: pre-re-geometry T23 (141556Z) carries FIVE arms - A0_baseline FAIL 6,568, C3_consts_fullread
  PASS 3,654, C4_consts_visited PASS 3,886, K4_shipped_kraw4 FAIL 6,553, C7_full FAIL 6,553; post
  (052435Z) carries the same five verdicts at higher peaks - A0 FAIL 13,738 (2.09x), C3 PASS 12,510
  (3.42x), C4 PASS 12,136 (3.12x), K4 FAIL 13,723 (2.09x), C7 FAIL 13,723 (2.09x) - plus a sixth arm,
  C1_k8_obs FAIL 13,225, which has no pre-re-geometry row at all. No arm moved from PASS to FAIL, so
  there is no measured before/after "harder" for any arm, let alone four of six; three of five already
  failed before the re-geometry. NOTE, against the correction as received: Amendment 1 DID carry the
  phrase (`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`, "on the oracle the re-geometry made T23
  *harder* for four of six arms"), so the attribution was correct and the claim is what was wrong; the
  pre-registration's own tables record only the geometry change and the peaks (T23 15,654 -> 61,375
  oracle C0 peak), never a four-of-six arm result. The replacement range 2.1x-3.4x is read off the two
  sweeps, not off the correction, which said "roughly twofold"; twofold holds for A0/K4/C7 only.
  REPAIRED 2026-09-21 in `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md` (Amendment 1 preamble): the
  false clause is gone and the file now carries the same 2.1x-3.4x / five-arm wording as this entry.
- "Predictions P13 (T23) and P14 (T32C) are registered with thresholds, odds and kill criteria, at
  seed 0, n = 1; neither has been run." (same file; each must carry the phrase "one episode" when
  reported)

FORBIDDEN
- **"T23 is the first task in our set where the oracle separates the arms"** (in any phrasing:
  "first task", "the only task", "at all") - FORBIDDEN: false. The T22 oracle sweep of 2026-09-10
  already separated the arms - `A0_baseline` verify_failed at peak 24,525, `C2_consts_only` PASS at
  20,446, `C3_consts_fullread` PASS at 22,789 (`analysis/knob_sweep_20260910T123756Z.json`) - and one
  further 2026-09-10 paged T22 sweep separates the same way
  (`analysis/knob_sweep_20260910T122950Z.json`: `A0_baseline` FAIL 24,525, `C2_consts_only` PASS
  20,446, `C3_consts_fullread` PASS 30,065). `analysis/knob_sweep_20260910T122627Z.json` separates with
  C3 also failing (A0 FAIL 24,525, C2 PASS 20,446, C3 verify_failed 24,548), and
  `analysis/knob_sweep_20260910T075905Z.json` separates in the OPPOSITE direction (A0_baseline PASS
  28,967, C1_code_harvest PASS 26,019, C2_consts_only verify_failed 4,778). No artifact carries the
  "first" component in any case.
  CORRECTED 2026-09-20: the previous clause ("three further 2026-09-10 T22 oracle sweeps separate the
  same way", citing 075905Z / 122627Z / 122950Z) is STRUCK. The governing FORBIDDEN sentence is
  correct and stands; only its supporting citation was wrong. Two of the three cited sweeps do not
  separate the same way, as the figures above show, and 122950Z's C3 peak is 30,065, not the 22,789 of
  123756Z, so the two sweeps are not interchangeable either. Re-verified against all four artifacts on
  2026-09-20.
- **"An oracle arm sweep is task validity, not a policy result"** - so: any sentence of the form
  "C4_consts_visited beats A0 on T23" without the oracle qualifier is FORBIDDEN, because the oracle
  never re-reads and C7's miss controller can never fire in it.
- "The certificate arms solve the paged-constant task" - FORBIDDEN: no live episode of T23 exists.
- Comparing a T32C number with a T31C number on anything but hop count - FORBIDDEN before the
  re-geometry is reflected in both; the pre-re-geometry T32C numbers (oracle C0 peak 14,968) carry a
  page-size confound and may be cited only as the defect that Amendment 1 fixes.
- Citing any pre-re-geometry T32C or T23 arm number as a current task property - FORBIDDEN: the
  corpora were regenerated (T32C 14,968 -> 133,768; T23 15,654 -> 61,375 oracle C0 peak).
- Presenting the "verbatim eviction is enough" reading as refuted - FORBIDDEN until P14 runs live;
  C1_k8_obs failing in the oracle is task validity.

## I. The single-model constraint, and the live status of this round

ALLOWED
- "This round uses one model, `codestral-latest`; the Qwen and DeepSeek tables are frozen prior
  history." (`analysis/CODESTRAL_TABLE.md`; model fields in every cited artifact)
- "No live cell of the 2026-09-19 round has run: not the closed-book task floors, not the ACON F0
  floor, not the E1 hazard pilot, not the T32C/T23 viability episodes. They are costed, pre-registered
  and not yet run." (`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`,
  `analysis/batch_plan_viability_codestral_20260919.json`, `analysis/floor_dryrun_20260920T035202Z.json`,
  `analysis/hazard_probe_dryrun_20260919T141326Z.json`, `analysis/SESSION_LOG.md`)
- "The floor inventory prices 868 closed-book prompts (7 tasks plus 100 ACON items) at $0.032 total at
  Codestral list price, and found that 16 of the 800 ACON prompts contain their own gold string, while
  the task blocks contain none." (`analysis/floor_dryrun_20260920T035202Z.json`)
- "The E1 hazard pilot dry run costs $2.17 at 8 states x k in {1,2,4,all} x n = 10, of which k = all
  alone is $1.21, so the pre-registration cuts k = all." (`analysis/hazard_probe_dryrun_20260919T141326Z.json`)

FORBIDDEN
- **"No sentence may compare a Codestral number with a Qwen number."** (Nor with a DeepSeek number.)
  FORBIDDEN because this round has one model and the other runs differ in prompt, harness generation
  and provider; any such pair is a confounded comparison, not a family result.
- Any transfer, cross-family or model-ranking claim, including "model-specific raw windows" -
  FORBIDDEN for the same reason.
- **"No live number from the 2026-09-19 round exists yet."** So any floor value, any hazard-pilot
  outcome, any T32C or T23 live pass/peak, and any P13/P14 verdict is FORBIDDEN as a number.
- Writing "did not work" for a blocked live cell - FORBIDDEN: the permission layer blocked the call;
  the correct phrase is "not yet run".
- Any dry-run cost quoted as a spend - FORBIDDEN: nothing was spent.
