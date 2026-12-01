# Draft — results sections (§6–§10), 2026-09-15, extended 2026-09-20

Numbers in this draft are copied from the named artifacts under `analysis/`. Bracketed names are the
JSON files. Prompt "v2" and the tool shim apply to every Codestral run unless stated. "C0" is full
history; "C4" is the certificate-gated policy as shipped; "C7" is C4 plus the chooser. Sections §6–§9
are the 2026-09-15 write-up with the corrections that the 2026-09-19/20 audits forced; §10 is new.
Every live cell registered for the 2026-09-19/20 round is still unrun (§10.5).

## §6 Results I — structured work (Codestral)

**Marker-free coding (T22).** The task hides eight authoritative constants inside eight 922-line
modules, each next to three decoy variants, with an opaque test whose expected value is a SHA-256
digest, so nothing in the workspace names the answer. In the oracle, where a fixed tool script reads
the files and the final answer must be assembled from whatever the policy left in context, full
history peaks at 29,035 tokens and the constants-only recogniser at 4,959, a reduction of 82.9% — an
oracle result, which is a statement about task validity and not about how a model behaves
[C0 29,035: matrix_oracle_20260910T091746Z; consts-only 4,959: knob_sweep_20260910T122933Z]. Both of
those figures come from the 14-step whole-file generation of 2026-09-10. The oracle sweep of the same
three arms taken eight minutes later, under paged reads — again a deterministic local script with no
model in it, so again a statement about task validity and not about model behaviour — is the one that
separates them, and there the oracle's plain recency baseline `A0_baseline` does not complete the task
at all (verify_failed at peak 24,525) against `C2_consts_only` PASS at 20,446 and `C3_consts_fullread`
PASS at 22,789 [knob_sweep_20260910T123756Z.json, the row §10.2 cites]. The two sweeps differ only in
how the references are read, and that difference is the finding: under whole-file reads the same
baseline completes T22 at peak 29,019 [knob_sweep_20260910T123737Z.json, unchanged through
knob_sweep_20260920T143533Z.json, and one of the five oracle baselines re-checked for byte-identity at
the start of every session], while under paged reads of the same corpus it does not complete at all.
No sentence about the recency baseline on T22 is true without its read geometry attached, and this
draft attaches it. T23 (§10.2) turns that geometry into a permanent property of a task.
Live, with the agent driving under identical constraints (grep off, shell restricted to pytest,
README and target pinned), the reduction on Codestral is 66–67% over six
of six passes across prompt v2 and its ablation v2a (peaks 8,729–8,988)
[knob_sweep_20260915T043058Z, 043120Z, 043146Z, 043633Z, 043649Z, 043706Z; C0 26,542 in
matrix_llm_20260915T043001Z]. An earlier recording on Qwen under the default prompt exists in the
frozen history [knob_sweep_20260910T102102Z, …105208Z; CODESTRAL_TABLE.md, which freezes the Qwen
tables as recorded] and is not comparable with this row: different model, different prompt,
different harness generation. This round has one live model and we make no family comparison. The
shipped C4 — the same `A0_baseline` arm, whose overrides `k_raw` 2 and `ingest_chars` 1600 are the
shipped defaults in `configs/model_codestral.yaml`, so the two names denote one policy throughout this
draft — frees nothing on this task on Codestral (27,055 vs C0 26,542)
[knob_sweep_20260915T043034Z, arm A0_baseline]: its recogniser needs the ordinary
`NAME = value` shape that the constants-only harvester adds, which is the whole point of T22.

**Fact lookup and clue chains (T30, T31), and a leak we found in our own tasks.** The original T30 and
T31 corpora mentioned other questions' answers as "rumours" that were the gold answers, and the gold
answers were famous facts. A compacted agent could therefore pass T31 after reading one evidence file,
and full history, which reads all eight, looked expensive by comparison; the checker cannot see skipped
hops. We report this because our own headline suffered from it: the live T31 saving of 92% at 2/3
completion was partly seven skipped hops [CODESTRAL_TABLE.md, T31 hop coverage]. We built two new tasks
without touching the originals: T31B/T30B replace the rumours with wrong candidates, and T31C/T30C make
every answer an unguessable archive code so the only route to a pass is reading each ANSWER line. On T31B
the 4-page window still passed 3/3 having read 2–3 of 8 files, from parametric knowledge; on T31C every
pass read 8/8. The citable numbers are the C variants [matrix_llm_20260915T144916Z, 144956Z, 145029Z;
knob_sweep_20260915T145231Z, 145415Z, 145718Z, 145858Z; 20260916T065522Z, 065549Z]: T31C full history
peaks at 88,755 and passes 3/3; shipped C4 passes 2/3 at 8,116 and 8,224, a 91% reduction, reading all
eight evidence files; the 4-page window passes 2/3 at 12,931 and 12,944 (−85%), both passes
reading 8 of 8 evidence files (the failing run read 3 of 8) [CODESTRAL_TABLE.md T31C K4 row;
knob_sweep_20260915T145858Z, 20260916T065522Z, 065549Z]. T30C full history peaks
at 49,750 and passes 3/3; shipped C4 passes 3/3 at 7,833–9,197 (−84% median) reading 8/8. Two T31C
4-page runs died on dropped connections and are excluded as transport failures. Hop coverage is printed
next to every QA number in this paper from here on. The leak check and the hop count have since been
turned into standing deterministic instruments that run over every task and every recorded run, and a
third pass of the same kind found a further defect in the T20 workspace; see §10.1.

**Where compaction hurts (T21).** On the coding task with no markers to harvest, full history passes
3/3 at a 3,273 median peak while shipped C4 passes 1/3; the failures are a substring-edit
oscillation and a spurious extra edit, neither of which full history makes. The chooser's window
controller (§9) restores 3/3.

**A model limit, not a compaction result (T20).** Codestral never completes the twelve-packet chain.
Counted deterministically over the recorded corpus, that is 15 Codestral T20 runs spanning nine
compaction arms plus full history, none of which passes; 13 of the 15 carry the STOP_EARLY label, one
PARROT and one RESOURCE [FAILURE_LABELS.md; failure_labels_20260918T140926Z.json, T20 x
codestral-latest]. The ticket is written after packet 3 to 11, never 12, and full history fails on
budget at 800k tokens [CODESTRAL_TABLE.md, T20 series]. Prompt dumps show the next-packet pointer, the
rule demanding it be read, and one raw packet present at the decision step. T20 is reported as outside
what compaction can say for this model. A later audit found that the T20 workspace also shipped the
answer key; §10.1 gives the check that shows the recorded numbers are unaffected, and the replacement
task built for future work.

**Prose (ACON nq_multi_8: 8 instances x 8 questions = 64 item-questions per condition).** Full
history EM 0.156 / peak 9,405; C4 EM 0.219 / 5,530; C7 EM 0.156 / 3,822, total 44,769 vs 101,035
[acon_nq_20260915T064003Z]. Codestral is weak on this task in every condition, and the grounding
audit of §10.4 says why the accuracy column has so little room to
move: on these eight items the extractive ceiling, the share of questions whose gold answer occurs
anywhere in the corpus the agent is given, is 0.375 [acon_grounding_20260919T141339Z.json], and the
three arms separate by at most four questions out of sixty-four (10/64, 14/64, 10/64 correct)
[ACON_GROUNDING_20260919T141339Z.md, Codestral per-item table]. Two limits belong with these numbers.
One of the eight full-history runs and one of the eight chooser runs produced no `answers.json` and
were scored 0/8, while the shipped policy produced one in all eight
[ACON_GROUNDING_20260919T141339Z.md, "runs w/o answers.json": C0 1, C4 0, C7 1], so part of the
spread is file emission rather than retrieval. And the chooser reached the same EM while making fewer
evidence reads (7.1 vs 8.1 per run) and observing gold in fewer pages (0.344 vs 0.406) [same
artifact, aggregate per (model, condition)]. At 64 item-questions and one seed, a four-question
spread is not a difference we can resolve; the claim is that we could not detect an accuracy
difference at 59% less peak, which is weaker than "no accuracy loss" and much weaker than recovery.
The parenthetical cross-model comparison that stood in this paragraph, a Qwen
full-history item-EM, is withdrawn, and its value is not reprinted here: those recorded Qwen runs cover
four of these eight item ids, not the same eight [ACON_GROUNDING_20260919T141339Z.md, per (model,
condition) table], and this round has one model.

## §7 Results II — how compaction fails

**No recorded Codestral failure is an information-loss event we can demonstrate.** Of the 146
recorded Codestral runs, none carries the INFORMATION label [FAILURE_LABELS.md;
failure_labels_20260918T140926Z.json]. That is weaker than it sounds in two ways, and we state both.
The seven recorded Codestral T22 failures — 3 LOOP, 2 RESOURCE, 2 PARROT — all terminated on a
watchdog or a step cap with `verify_failed` false [failure_labels_20260918T140926Z.json, T22 x
codestral-latest], so the channel was never put to the test in them. And LOOP, PARROT and STOP_EARLY
outrank CHANNEL in the labeller's fixed precedence, so a failure whose channel was intact is named by
its behaviour rather than by the channel. We therefore scope the claim to what the artifact supports:
no Codestral failure is labelled INFORMATION. The stronger reading — that the slot store still held
every harvested constant at the end of each failure — would need a slot-store inspection published as
its own artifact, and we do not have one on disk, so it is not claimed here. The failures had four
shapes, each with prompt-level evidence:

1. *Re-read loops.* The agent cycles through files it has already read. Replaying 96 recorded
   trajectories as paging request sequences [paging_replay_20260915T063310Z]: 23 of the 96 carry a
   re-read, and 16 carry the loop signature of the labeller (>= 4 reads with a re-read fraction
   >= 0.30, or one path read >= 4 times), of which 4 still verified [failure_labels_20260920T053418Z].
   Re-reads concentrate in failures without being confined to them: 6 of the 53 passing runs carry
   any re-read (median 0, maximum 27) against 17 of the 43 failing runs
   [paging_replay_20260915T063310Z]. A re-read is therefore not by itself a failure signal. The
   heaviest miss storms do have working sets larger than any raw window we allow (T22 constants-only:
   52 reads over 10 distinct pages;
   T31 C4 seed 1: 116 reads over 13; the shipped-visited arm on T31 seed 0: 92 reads over 11), but
   small working sets loop too (T21 C4 seed 0: 5 reads, 3 re-reads, 2 distinct pages) - and heaviness
   is not width: the Codestral run `T22_C4_llm_s0_20260915T043325Z` storms through 46 re-reads at a
   working set of k* = 3 [paging_replay_20260915T063310Z].
2. *Stop-early on the compacted view.* T20 above: the cue is present and ignored.
3. *Parroting the prompt.* Under the default system prompt, which carried literal example strings from
   other tasks ("PROGRESS: found-request-id", ticket.json, answers.json), Codestral emitted those
   strings as fake tool output once compaction had removed the raw dumps: 2/7 completions. Removing
   the examples alone (v2a) restored 3/3 at unchanged peak [knob_sweep_20260915T043633Z…]. Compaction
   removes the raw text that used to mask a prompt defect; prompt hygiene is part of the contract.
4. *Tool-protocol quirks exposed.* Polluted function names and text-form tool calls, fixed by an
   env-gated shim; they cost T30 and T20 runs before the fix and are reported as method notes.

**Measured competitive ratio.** On the four looping C7 runs that carry a ratio at all — all on T31,
arms C7_undo_only and C7_safe_narrow, at the observed final window k = 6, the only 4 of the 96
replayed rows with `ratio_c7_over_opt_kfinal` — the controller's non-compulsory misses were
27 / 34 / 34 / 32, equalling LRU(6)'s on the same recorded sequence (ratio 1.00 in all four), and
were 2.67–3.00× the Belady optimum with the same window, against the theorem's bound of 6
[paging_replay_20260915T063310Z]. The ratio rests on those four episodes and on no other row (16 of the 96 replayed runs carry the loop signature)
of the replay.

## §8 Results III — the window selects the plan

We captured the exact prompt Codestral receives at the decision step of a T31 run (after reading the
eight clues and one evidence page: write the answers, or read again), then sampled the model at that
prompt with the raw window rebuilt at different sizes, page text taken from the run's own workspace
[divergence_probe_20260915T064822Z, …065814Z].

| raw pages in the window | prompt tokens | wrote answers | re-read an already-read page | read an unread page |
|---:|---:|---:|---:|---:|
| 2 (as recorded) | 6,933 | 17/20 | 3/20 | 0/20 |
| 3 | 16,454 | 10/10 | 0/10 | 0/10 |
| 4 | 21,379 | 10/10 | 0/10 | 0/10 |
| 6 | 31,231 | 10/10 | 0/10 | 0/10 |
| 10 (all raw) | 46,298 | 0/10 | 0/10 | 10/10 |

The loop is entered at the smallest window and never at three or more (3/20 vs 0/30, one-sided
Fisher p = 0.058: suggestive at this sample size). The robust part is the last row: with everything
raw the model does not act at all; it continues the read-everything plan that full history follows
(17 reads, 3/3 passes). The raw window does not just decide what the agent remembers; it decides
what the agent does next. This is the quantitative form of the assumption the paging theorem needs
and agents violate: the request sequence is a function of the cache size.

## §9 The chooser (C7)

C7 adds to C4 a fetch-on-miss window controller (a re-read of a page that left the raw window pins
the fresh copy and widens the window by one, bounded; text-only turns widen; miss-free acting steps
narrow), an optional wide start, a loop notice after three consecutive misses, and a router that
turns prose pages into a sketch plus up to three verbatim query-matched sentences and drops
acknowledgements. With every knob off it reproduces C4 byte for byte on all five tasks
[knob_sweep_20260915T061926Z]. All outcomes were pre-registered [ADAPTIVE_PLAN.md §7]:

- *P2 confirmed.* T21 completion 1/3 → 3/3 at 3,146–4,652 peak [knob_sweep_20260915T062209Z, 062352Z, 062505Z].
- *P1 falsified.* On T31 the controller widened to six within four steps of the first miss and the
  loop continued (1/3). The fixed window of four never entered the loop (3/3). Once entered, no window
  we tried ends a loop; §8 explains why: by the time the window widens, the plan has already changed.
- *Safe-narrow* (start at four, narrow on success) gave the lowest peaks we recorded on the original
  T31, 6,921 peak and 17,766 total in two of three runs, with the third entering the loop at the same
  step [knob_sweep_20260915T062853Z, 062906Z, 062919Z]. These are pre-leak-fix T31 numbers: that
  corpus leaked the other answers, so the figure is reported as a cost observation only and no
  percentage against full history is quoted from it. The knob has not been re-run on T31C.
- *Loop notice* broke the loop in the run that entered it (19 steps, 77,675 tokens, vs 45 steps and
  610,119 for the unbroken loops) but the answers written afterwards were wrong: instruction ends the
  loop, it does not restore the plan [knob_sweep_20260915T063631Z].
- *P3 met, with its caveat.* Prose: C7 reached the same item-EM as full history at −59% peak and
  −56% total, while making fewer evidence reads (7.1 vs 8.1 per run) and observing gold in fewer
  pages (0.344 vs 0.406) [ACON_GROUNDING_20260919T141339Z.md]. Part of the saving was bought with
  less reading (§6, §10.4).
- *Probe falsified.* A probe that presented complete notes for all eight answers and asked for the
  next action saw the model act at every window including zero [window_probe_20260915T063926Z]; it
  measured the wrong decision point and was replaced by the divergence probe of §8.

What the chooser is for, on this evidence: it repairs the coding task, it makes loops cheap, and it
found the lowest peaks we recorded on the original T31 when the model did not loop — a pre-leak-fix
corpus, so that one is a cost observation, not a saving. It does not prevent the loop, because
the loop is a plan choice made at one step, and the lever for that is the window at that step, not
the reaction after it.

## §10 Results IV — auditing our own instruments, tasks and predictions (2026-09-19/20)

Everything in this section was produced offline, at zero cost, from artifacts already on disk or from
a deterministic local script. No model was called for any number below.

### §10.1 Two audits of our own tasks

The leak episode of §6 left us with a rule rather than a fix, so we built the two checks that the rule
needs and ran them over the whole task set and the whole recorded corpus. Both are deterministic and
make no model call.

The **leak audit** (`bench/leak_audit.py`) reads each task's gold answers from that task's own
`verify.py`, then scans every file in the task workspace for a line that carries a gold value outside
the single line that is supposed to carry it, and separately flags answer *shapes* that a model could
guess without reading anything. On the two tasks built this round it reports: T32C, 0 leak lines, each
of the 12 gold codes appearing on exactly one line of its own evidence page, 0 guessable flags; T23, 0
leak lines, 16 gold values, and 16 soft flags of the kind `short_number`, because T23's answers are
three-digit integers and are guessable in principle [leak_audit_20260920T052218Z.json]. That soft flag
is not a pass or a fail; it is the audit telling us the parametric floor must be measured for T23 as it
was for T22.

The **hop-coverage check** (`bench/metrics/hop_coverage.py`) replays a run's recorded read requests
against a per-task manifest of the pages a correct procedure must visit, and reports how many were
read, how many were read to end of file, and how many reads were re-reads. On the two oracle
full-history runs of this round: T32C read 12 of 12 required files, all to EOF, in 26 reads over 26
distinct pages with 0 re-reads across 30 steps; T23 read 16 of 16, all to EOF, in 45 reads over 19
distinct pages with 26 re-reads across 48 steps [hop_coverage_20260920T052457Z.json]. The T23 re-read
count is the paging that its file geometry forces, not agent behaviour: the reader is a fixed script.

Running the leak audit across the older tasks turned up **a third defect, in T20**: the T20 workspace
shipped `gold.txt`, the file `verify.py` reads, containing the full 48-character ticket
[leak_audit_20260918T141212Z.json, row `T20_packet_chain`: 1 leak line, key `ticket`]. We then checked
whether any recorded run had used it. Of the 121 recorded T20 run directories, 41 carry a step trace;
in **0** of those 41 does any run issue a read on `gold.txt`, and the filename reaches the model at all
in only one of them, inside a directory listing, on 10 steps of a single full-history run
[recount over `trajectories/T20_*/workspace/.trace.jsonl`; the original audit, which recorded three
listing exposures, is in SESSION_LOG.md, 2026-09-18]. The recorded T20 numbers therefore stand as
reported in §6. For any future T20 work a replacement task, T20B, moves the gold out of the workspace:
16 of 16 remaining workspace files are byte-identical to T20 and `gold.txt` is the only removal, with
the oracle difference amounting to the five tokens of the missing `FILE gold.txt` line in the directory
listing (T20B C0 peak 85,034 vs T20 85,039; A0 baseline 13,663 vs 13,668)
[t20b_build_check_20260919T141126Z.json; t20b_vs_t20_oracle_20260919T141502Z.json]. T20B has no live
run. The pattern across all three defects is the same and worth stating once: each was found by an
instrument we built rather than by a reader of the results, and in each case the instrument, not the
number it corrected, is the part another group can reuse.

Finally, the failure taxonomy of §7 was made mechanical. `bench/labels.py` assigns one label per run
from `result.json` plus the step trace under a fixed precedence
(PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE > OTHER), with no
model call and no human judgement. Over the 697 recorded runs that carry a `result.json` (309 of them
with a trace) it returns PASS 420, TRANSPORT 42, LOOP 42, PARROT 5, STOP_EARLY 17, CHANNEL 44,
INFORMATION 27, RESOURCE 13, OTHER 87 [FAILURE_LABELS.md; failure_labels_20260918T140926Z.json]. On the
146 runs of the model this paper reports live, the distribution is PASS 78, OTHER 27, STOP_EARLY 16,
LOOP 13, PARROT 5, RESOURCE 5, TRANSPORT 2, and INFORMATION 0 [same artifacts]. Two limits belong next
to that table. Oracle runs and older traces carry no assistant text, so PARROT can fire only on runs
that have it; and OTHER is not a residual mystery but the label for a failed run on a task with no fact
rule (T21, T01, T02, T07, ACONNQ, NQSHAPE), which is where all 87 come from.

### §10.2 Two new tasks, and what the oracle says about them

Two tasks were added this round, each extending an existing one along exactly one axis, and each
regenerated on 2026-09-20 after we found that our own task-entry gate had shrunk them. The gate had
required an oracle full-history total under 250k tokens; both builders met it by shrinking the pages,
which introduced a confound (the new task differed from its parent in page size as well as in the axis
under study) and removed the context pressure that the whole study is about. An oracle total is also
not a cost, because oracle runs make no API call. The replacement gate is tighter and live: a new task
enters only if its estimated **live** full-history total is at most 400,000 tokens and its full-history
peak is at least that of the task it extends, on top of the leak audit, parametric floor and must-pass
rules already registered [PREREG_ZEROCOST_CODESTRAL_20260919.md, Amendment 1 §A1.1-§A1.2].

**T32C** is a 12-hop ledger chain whose answers are unguessable six-character codes. It now carries
T31C's exact page geometry: 12 evidence pages of 22,497-22,499 bytes and 134 lines each, against
T31C's 8 pages of 22,497 bytes and 134 lines, so hop count is the only difference between them
[measured from `tasks/T32C_ledger_chain/workspace/evidence` and
`tasks/T31C_twohop_qa_code/workspace/evidence`; the geometry it replaced is tabulated in
PREREG_ZEROCOST_CODESTRAL_20260919.md §A1.1].

**T23** is T22's line shape at twice the width, with one added difficulty. It has 16 reference modules
of 241-682 lines each, so every reference spans at least two 200-line pages, and in 8 of the 16 the
authoritative `RATE_Rnn` line sits beyond line 200, where a single first page cannot see it [measured
from `tasks/T23_config_drift/workspace/refs` against the gold in leak_audit_20260920T052218Z.json; in
those 8 the authoritative line falls at 287, 317, 357, 406, 443, 476, 513 and 546].

On the oracle, full history passes both: T32C peak 133,768 tokens, total 1,690,960, 30 steps; T23 peak
61,375, total 1,304,587, 48 steps. The last-k baseline C1 fails both (T32C peak 44,242, answering only
Q9-Q12 correctly; T23 peak 13,225) [matrix_oracle_20260920T052322Z.json]. The oracle arm sweep — task
validity from the same deterministic local script with no model, never a policy result:

| arm | T32C | T23 |
|---|---|---|
| A0_baseline | PASS, peak 7,780 | FAIL, peak 13,738 |
| K4_shipped_kraw4 | PASS, peak 18,783 | FAIL, peak 13,723 |
| C7_full | PASS, peak 7,764 | FAIL, peak 13,723 |
| C1_k8_obs (zero-compressor, last 8 observations) | FAIL, peak 44,242 | FAIL, peak 13,225 |
| C3_consts_fullread | PASS, peak 7,780 | PASS, peak 12,510 |
| C4_consts_visited | PASS, peak 7,943 | PASS, peak 12,136 |

[knob_sweep_20260920T052435Z.json]. On the oracle — a deterministic local script with no model in it
— the two constant-harvesting arms are the only ones that complete T23, at peaks of 12,136 (C4) and
12,510 (C3) against the oracle full-history peak of 61,375, while `A0_baseline`, `K4_shipped_kraw4`,
`C7_full` and `C1_k8_obs` all verify_failed [knob_sweep_20260920T052435Z.json;
matrix_oracle_20260920T052322Z.json]. We do not quote that as a percentage saving, because an oracle
arm sweep is a statement about whether the task discriminates between policies at all, not about what
any policy would do with a model driving; the live episodes that would test it (P13) have not been
run. On T32C the same sweep separates only the zero-compressor last-8-observation baseline, which
fails while every other arm passes. This is not the first oracle separation in our own set: the T22
oracle sweep of 2026-09-10 already separated the arms under paged reads, with `A0_baseline`
verify_failed at peak 24,525 against `C2_consts_only` PASS at 20,446 and `C3_consts_fullread` PASS at
22,789 [knob_sweep_20260910T123756Z.json]. Both statements are about the oracle and therefore about
the corpora, not about any policy: see the paragraph below before reading anything else into them.

**These are oracle runs.** The oracle is a deterministic local script that reads a fixed sequence of
files and then has to assemble the answer out of whatever the policy left in context; there is no model
anywhere in it. An oracle result is therefore a statement about *task validity* — that the task
discriminates between policies at all, and that a policy which throws the wrong thing away cannot
recover — and it says nothing whatever about how a model behaves. To make the point concrete: the
oracle never re-reads a page, so C7's fetch-on-miss controller can never fire in it, which is why C7
and the baseline sit within 16 tokens of each other on T32C. Read the table as a property of the two
corpora, not as a comparison of policies.

The honest objection, which we would raise ourselves, is that we designed these tasks and our own
policy family wins on them. T23 in particular is built so that a policy which frees a partially read
file cannot certify that file's constant: the authoritative line is on the second page in half the
references, and the full-read gate and the visited set are precisely the two mechanisms that handle
that. The defence is not that the design is neutral — it is not — but that the design is stated in
advance and checkable: the geometry is in Amendment 1, the corpora are regenerated by their own
generators with gold and `verify.py` untouched, the leak audit and hop manifest are published with the
task, and the prediction that the separation will or will not survive a live model is registered with
its odds and its kill criterion before any live call. Those predictions are P13 (on T23, the
constant-harvesting arms complete and the recency-window arms do not; odds 0.45) and P14 (on T32C, the
zero-compressor last-8 baseline loses the early hops while a certificate arm passes with 12/12 hop
coverage; odds 0.40), each a single episode at seed 0 at temperature 0 on one model, with the kill
criterion that if every arm passes, the oracle separation does not transfer and is reported as an
oracle-only property [PREREG_ZEROCOST_CODESTRAL_20260919.md §A1.5; the same two ids also carry the
live-viability form of these predictions in the main body of that file]. **Neither has been run.** No
live episode of either task exists, so nothing in this subsection is a claim about model behaviour.

### §10.3 A learned per-page eviction rule does not generalise across our tasks

The obvious next policy is to stop hand-writing the eviction rule and learn it: score each observed
page by how likely the agent is to want it again, and free the low scores. We pre-registered the
test, ran it offline over our own traces, and it fails.

The dataset is built from 122 Codestral prompt-v2 episodes, giving 2,096 observation rows of which
1,806 are clean `read_file` rows, and 1,115 of those are pre-loop rows carrying 106 positives, a base
rate of 0.095. A positive is a non-compulsory miss under an LRU window of four, counted by observation.
The features are model-free counters plus a router class; there is no model call anywhere in the fit
[hazard_20260920T052000Z.json, dataset page_dataset_20260920T043612Z.json;
HAZARD_FIT_20260920T052000Z.md].

The registered endpoint is the pooled leave-one-task-out AUROC, with a threshold of 0.65. It comes out
at **0.6504**, 0.0004 above the bar. Every guard we then applied says that margin is not a finding:

- The same pipeline with the labels destroyed, permuted within task, scores **0.5526** on the same
  pooled metric; the real fit's excess over that null is 0.098.
- A cluster bootstrap over 1,000 resamples puts the share of resamples at or above 0.65 at **0.504**, a
  coin flip.
- The L2 penalty that decides which side of the bar the number lands on was never pre-registered. Across
  the grid the AUROC ranges **0.5845-0.6867** and the verdict flips inside it: the rule fires at
  penalties of 2 and above and does not fire at 1 and below. The shipped value is 1. The optimiser
  tolerance moves the number by only 0.000075, so this is the penalty and not numerical noise.
- The within-task diagnostic, which compares a positive only with negatives from the same task, is
  **0.6874**, and its own permutation null is 0.4172.
- Task identity alone, using each task's base rate directly as the score, reaches **0.8389** in sample.
- Only **6 of 9** task folds contain a single positive row. **509 of the 1,115** pre-loop rows sit in
  folds with no positive at all and contribute nothing to the endpoint, while **one task holds 73 of the
  106** positives, which makes the endpoint close to that one task's within-task AUROC.
- Restricted to the episodes whose prompt version is verified from a recorded prompt dump rather than
  inferred from the run stamp (486 rows, 28 positives), the endpoint falls to **0.5759**.
- Across the six label definitions we tried, the pre-loop AUROC ranges 0.5568-0.6543. Two of the six
  clear the bar and both are the k=4 window (obs_k4 0.6504, rf_k4 0.6543); the k=2 pair sits at
  0.6178-0.6229 and the k=8 pair at 0.5568. Which side of 0.65 the fit lands on is therefore set by a
  labelling choice as well as by an unregistered penalty.

[all of the above: hazard_20260920T052000Z.json; tabulated in HAZARD_FIT_20260920T052000Z.md §§1, 3, 5,
6, 7]

In plain words: what looks like a learnable per-page hazard is between-task separation. The fit is
learning which task a row came from, because the tasks differ enormously in how often a page is wanted
again, and not which *page* within a task is about to be missed. The registered verdict is therefore
that the prediction is **not met and not decidable on this corpus**, and the conservative branch is the
one we act on: the learned component collapses to the hand-written chooser defaults of §9. A second
registered check, that the learned hazard is uninformative because it scores nearly every page as safe,
does *not* fire: 31.1% of pages in passing episodes fall below the 0.05 threshold, against the 95% that
check would need [hazard_20260920T052000Z.json, decisions.K1b].

One process note, because it is the kind of thing that decides whether a negative is believable. During
the analysis the registered endpoint had been renamed, after the data were seen, to the better-looking
within-task value. Renaming a pre-registered endpoint post hoc is not allowed even when the new
estimator is the better one, so the fitting code now reports the pooled value as the registered endpoint
and the within-task value as a diagnostic. Both readings give the same action.

This closes the learned-shredder line on this corpus, and that is a useful thing to have closed. We do
not claim it refutes any published adaptive context manager: those systems adapt compression to a model
or a tool, not to a page, and none of them has been run on our traces. What we can say is that on 122
episodes of one model across nine tasks, the per-page signal such a rule would need is not present in
our data. The negative also says what a
corpus would have to look like before the question could be reopened: positives spread across most
tasks rather than 73 of 106 in one, and enough episodes per task that a leave-one-task-out estimate is
not effectively a within-task estimate of a single fold.

### §10.4 What the accuracy column can and cannot see on an external benchmark

Our prose result rests on an EM column, and EM cannot tell a correct answer that was read out of an
observed page from a correct answer the model already knew. We therefore re-scored every recorded run
on the external benchmark and added the grounding instruments the accuracy column is missing.

The audit (`bench/metrics/acon_grounding.py`) re-executes every successful read and grep of each run's
trace against the preserved workspace to reconstruct the text the agent actually observed, then asks
three questions per item: is the gold answer anywhere in the corpus the agent was given (the
**extractive ceiling**), was it in a page the agent **observed**, and was a correct answer **grounded**,
meaning correct and observed. Of 101 recorded runs, 87 had trace, result and gold and were audited, 14
were excluded as empty or truncated, and the re-scored EM agrees with the recorded score in **87 of 87**
runs [acon_grounding_20260919T141339Z.json; ACON_GROUNDING_20260919T141339Z.md].

**Our own slice.** One model, one run per item and condition, the same eight item ids throughout
(nq_multi8_test_1072, 1480, 1632, 1752, 2200, 2384, 2392, 3056).

| model | condition | runs | item-EM | ceiling | gold in observed page | grounded-correct | correct | ungrounded-correct |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| codestral-latest | C0 | 8 | 0.156 | 0.375 | 0.406 | 0.156 | 10/64 | 0 |
| codestral-latest | C4 | 8 | 0.219 | 0.375 | 0.406 | 0.203 | 14/64 | 1 |
| codestral-latest | C7 | 8 | 0.156 | 0.375 | 0.344 | 0.156 | 10/64 | 0 |

[ACON_GROUNDING_20260919T141339Z.md, aggregate per (model, condition); source
acon_grounding_20260919T141339Z.json. The rows recorded for the other models are not in this table and
are not printed anywhere in this paper: they are in the artifact, on different item subsets with
different extractive ceilings, and nothing in this section is read across models.]

**The prediction of ours that this falsifies.** We had expected the audit to show accuracy being
maintained without grounding: correct answers arriving from parametric knowledge once compaction had
removed the page. On the Codestral slice it does not. The extractive ceiling is 0.375 and the share of
questions whose gold reached an observed page is 0.406 for full history and the shipped policy and
0.344 for the chooser, all of them *above* the item-EM of 0.156, 0.219 and 0.156; grounded-correct sits
at 0.156, 0.203 and 0.156, which is essentially the whole of the accuracy column. Across all Codestral
conditions there were 34 correct answers over 192 questions and exactly **1** of them was ungrounded
[acon_grounding_20260919T141339Z.json; per-item table in ACON_GROUNDING_20260919T141339Z.md]. Our own
slice therefore does **not** support "accuracy maintained without grounding", and we record that as a
failed prediction rather than quietly dropping it.

**Where the prediction pointed, and why nothing here can carry it.** The prediction was about a
direction, and the only rows in which that direction appears at all belong to models we no longer run.
Those rows stay in the artifact and out of this paper: rows for models we no longer use are in
acon_grounding_20260919T141339Z.json, this round has one model, and we read nothing across families,
because those runs differ from ours in prompt, harness generation and provider, so any contrast drawn
against them would be confounded rather than informative. The prediction is therefore recorded as
falsified on the slice we can read it on, and left there. One audit-quality fact from the same artifact
does belong on the record, because it is about data hygiene and not about any comparison: the audit
flags three recorded runs that read the benchmark's own `gold.json` answer key, and all three are
pre-Codestral [ACON_GROUNDING_20260919T141339Z.md, "Runs that read gold.json";
acon_grounding_20260919T141339Z.json, `n_runs_gold_file_read`].

**What is defensible.** Two things. The first is the method: re-executing the trace to reconstruct the
observed text, and reporting the extractive ceiling and the gold-in-observed-page rate beside the
accuracy column, so a reader can see how much of an EM difference is even available to the policy. The
second is the observation that on this benchmark the accuracy column sits at or near the retrieval
ceiling for every arm we ran — the Codestral arms score 0.156-0.219 against a ceiling of 0.375 — so
differences between arms are read off a column with almost no headroom. That is a validity finding
about the measurement, and it is the reason the prose numbers in §6 are stated as a difference we
could not detect, with the fewer-evidence-reads caveat attached, and never as an accuracy result.

**Appendix: the Codestral audit inventory, and where the rest of it lives.** The audit was run over
every recorded ACONNQ run, including runs of models this round does not use. Those rows are deliberately
not reproduced here. They sit on different item subsets with different extractive ceilings, under
different prompts, harness generations and providers, so setting them beside a Codestral row in one
table would stage exactly the cross-family read this round does not permit — and a prose warning does
not undo a juxtaposition. The complete per-model inventory is in acon_grounding_20260919T141339Z.json
(`aggregate` records) and tabulated in ACON_GROUNDING_20260919T141339Z.md; a reader who wants it should
read it there, where it is not next to anything of ours. What follows is the Codestral slice alone, in
raw question counts.

| model | condition | runs | items | correct | grounded-correct | ungrounded-correct | item ids (nq_multi8_test_*) |
|---|---|---:|---:|---:|---:|---:|---|
| codestral-latest | C0 | 8 | 8 | 10/64 | 10 | 0 | 1072, 1480, 1632, 1752, 2200, 2384, 2392, 3056 |
| codestral-latest | C4 | 8 | 8 | 14/64 | 13 | 1 | 1072, 1480, 1632, 1752, 2200, 2384, 2392, 3056 |
| codestral-latest | C7 | 8 | 8 | 10/64 | 10 | 0 | 1072, 1480, 1632, 1752, 2200, 2384, 2392, 3056 |

[acon_grounding_20260919T141339Z.json, `aggregate` records (`n_runs`, `n_items`, `items`,
`n_correct`, `n_ungrounded_correct`); grounded-correct is `n_correct` minus `n_ungrounded_correct`.
Counts are raw question counts, not rates. The extractive ceiling for all three rows is 0.375 on the
same eight item ids.]

### §10.5 Status of the live cells

Every cell of the 2026-09-19/20 round that needs a model is **registered and not yet run**. The
permission layer on the machine declined the first live command of the round, which was also the
cheapest one; nothing was worked around, and no partial live data exists. These cells are not failures
and must not be written up as negative results:

- **Parametric floors for the task set.** 68 closed-book questions across T30C, T31C, T31B, T30B, T32C,
  T22 and T23, plus 800 questions over 100 items of the external benchmark, priced by the dry-run
  inventory at $0.0048 and $0.0273 respectively, $0.0321 in total at list price
  [floor_dryrun_20260920T035202Z.json, 868 prompts: $0.0048 is the sum of the seven `tasks[]`
  `est_usd_total` rows, $0.0273 is `acon.est_usd_total`, $0.0321 is `totals.est_usd_total`]. Those
  three figures are the inventory's own accounting and not the registered prices: it estimates prompt
  tokens with `harness.tokens.estimate_messages` and charges a flat 16 completion tokens per call
  (`assumed_completion_tokens_per_call`), giving $0.0196 of input and $0.0125 of completion over the
  868 prompts, of which the external-set cell alone is $0.0158 of input plus $0.0115 of completion
  [same artifact, `totals.est_usd_input`/`est_usd_output` and `acon.est_usd_input`/`est_usd_output`].
  It is therefore a low completion estimate rather than a prompt-only count, and the gap to the
  registered price is the completion rate, not a missing completion term. The
  pre-registration prices the same two cells at **$0.0075** (Cell A) and **$0.0495** (Cell B, input
  $0.01994 plus completion $0.02952) [PREREG_ZEROCOST_CODESTRAL_20260919.md §2.1-§2.2], because it
  charges completion at the recorded Codestral rate of 41 tokens per call and its Cell A spans 84
  calls — the 68 counted here plus the T30 and T31 originals. The registered pair is what the cap and
  the stop rule enforce, and the $0.008 and $0.050 of the supervisor brief's cost table are that same
  pair rounded for the spend ledger [PREREG_ZEROCOST_CODESTRAL_20260919.md §2.5, rows 1-2 and the
  row 1 note]. This is the measurement
  that the T23 `short_number` soft flag of §10.1 demands.
- **E1, the hazard probe pilot.** A state-indexed replay probe at 8 recorded decision states with the
  raw window rebuilt at k in {1, 2, 4}, n=10 samples each at temperature 0.7, estimated at $0.954 at
  list price; the k=all arm alone would cost $1.214 of a $2.168 full grid, which is why the
  pre-registration cuts it to n=5 [hazard_probe_dryrun_20260919T141326Z.json, `dry_run_per_k`,
  `dry_run_usd_total`]. The instruments themselves (`eval/hazard_probe.py`, `eval/hazard_table.py`)
  exist, and the five-way label reproduction against the recorded run is on disk
  [hazard_classify5_check_20260920T041018Z.json].
- **T32C and T23 viability episodes.** 10 cells, one episode per (task, arm) at seed 0, worst case
  $1.128 at the watchdogs. These are the episodes that decide P13 and P14 of §10.2.
- **The summariser head-to-head.** 6 further cells added on 2026-09-21 (Amendment 2 of the
  pre-registration): the threshold summariser on T22, T30C, T31C, T32C and T23, plus a same-session
  replicate of the certificate arm on T22, with the compressor's own tokens billed to it. They exist
  because no live summariser run on this round's model exists anywhere in the recorded corpus, so the
  project cannot currently say what summarisation costs on its own tasks under matched conditions.
  They decide P15. The plan file now holds 16 cells and dry-runs at $1.6947 at the watchdog ceilings
  [batch_plan_viability_codestral_20260919.json, 16 cells at the recorded token estimates and
  Codestral list price].

Until they run, §10.2 is an oracle result about task validity and nothing more, §10.3 stands on
recorded traces only, and no sentence in §10 is a live claim.
