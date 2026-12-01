# Decision memo: what to build in the next 14 days

Written 2026-08-30. Advisor memo. Every claim below was checked against the repo on disk
or against the adversarial novelty pass. Where a claim in the candidate list was wrong, it
is corrected here rather than repeated.

---

## 1. THE ONE RECOMMENDATION

**Build the binding-depth measurement as the spine of the results chapter — show that
grepping your planted marker yields ~1% precision and that C4's actual selection rule is a
keyed join that yields 1.000 — and support it with exactly two things: the render-stage
ceiling (a hard, pre-registered failure of your own method at N=49) and the per-fact
survival table (which fixes your n without a single model call). Everything else on the
candidate list is either dead, derivative, or a paragraph.**

---

## 2. SURVIVORS

Ranked. Total: 3 + 3 + 3 = 9 days of analysis, leaving 5 days to write. Do not add a
fourth item.

---

### S1. Binding depth: the marker is not the mechanism

**Claim (one line).** C4's extractor does not select on your planted marker shape; it
selects on a *join* between the marker shape and a second, structurally distinct field the
compactor has already resolved — and it is the join, not the label, that carries the
entire result.

**Why this is the headline.** It does not defend against "you grepped for your own labels."
It refutes it with a number computed from the frozen corpus. Grepping `{{XXXX}}` on T20
selects 96 candidates per packet of which 1 is authentic. The label is *useless on its own*.
An examiner cannot press the attack once the precision of the label-only rule is on the page.

**VERIFIED IN CODE — and one correction you must make.**
`C:/Users/tmswa/Projects/fyp-adaptive-semantic-compaction/harness/slots.py:113-142`,
`_harvest_packet_seals`. The mechanism is real:

```
header = HARBOR_RE.search(text or "")     # line 121  -> resolves harbor from the header
...
for line in (text or "").splitlines():
    if harbor not in line:                # line 132  -> THE JOIN
        continue
    sm = BRACE_SEAL_RE.search(line)
```

**Correction to the candidate write-up:** the harbor is read from the *header of the same
observation*, not from a value already sitting in a protected slot. Do not write "joins
against a value already bound in a protected slot" — an examiner who opens `slots.py` will
catch it in thirty seconds and you will lose the room. Write it accurately:

- **k=0** — selection on token shape alone (`{{[A-Z0-9]{4}}}`). This is what the examiner
  accuses you of, and, per `analysis/POISON_AUDIT.md`, it is empirically what C4N did.
- **k=1 (local key)** — shape restricted to lines carrying a value resolved from a
  structurally privileged field of the *same* observation (the harbor header). This is
  what `_harvest_packet_seals` actually does.
- **k=2 (carried key)** — shape restricted by a value carried in protected state from a
  *prior* observation (the `.next` chain pointer, `pNN.md.next:pMM.md`). This is the only
  rung that genuinely consumes prior protected state, and you should say so.

The ladder is more honest with three rungs than with a false claim on rung one, and rung
two→three is still a real, unclaimed distinction.

**Exact offline experiment.** Write
`C:/Users/tmswa/Projects/fyp-adaptive-semantic-compaction/eval/binding_depth.py`.

1. Enumerate every `trajectories/*/workspace` on disk. For each observation file, generate
   three candidate sets by three selection rules (k=0, k=1, k=2 as defined above) for T20,
   and the analogous three for T31 (`^Q\d=`, restricted to the active `QUESTION_ID`,
   restricted through the two-hop bridge).
2. Score each candidate set against the frozen gold (from `verify.py` requirements and
   `workspace/answers.json`) — precision, recall, F1, candidate-set size.
3. Report the **distribution across all workspaces**, not the two-workspace figure. The
   candidate list quotes T20 k=0 = 12/1152 = 0.0104 and k=1 = 12/12 = 1.000, and T31 k=0 =
   8/64 = 0.125 → k=1 = 8/8 = 1.000. Those were computed on two directories. Recompute
   across all of them and print n. If the number moves, print the number that moves.
4. Cross-tabulate against `analysis/poison_audit_20260830T042046Z.json`: show that C4N's 32
   bound decoy tokens are all members of the k=0 candidate set and none are in the k=1 set.
   That converts P1 from "the LLM variant was worse" into "the LLM harvester is empirically
   a depth-0 selector."

**Days:** 3.

**Closest prior work.**
Constraint Pinning — https://arxiv.org/abs/2606.22528 (pinned buffer, re-injected verbatim;
the protected set is write-only with respect to extraction).
Bei et al., symbolic re-expression at matched budget — https://arxiv.org/abs/2606.14875.
MemGym's distractor hierarchy — https://arxiv.org/abs/2605.20833 (near-miss distractors
exist; the *keyed selector* is what is unclaimed).

**Tightest defensible phrasing.**
> On T20 the planted marker is not diagnostic: 96 syntactically identical `{{XXXX}}` tokens
> appear per packet and exactly one is authentic, so a shape-only selector achieves
> precision 0.010. C4's recogniser is not a shape selector. It resolves the packet's
> harbor from the document header and then admits only the shape-matching token on a line
> carrying that harbor, achieving precision 1.000 over 240 bindings across 24 runs. We call
> the number of independently-resolved fields a selection rule must consume its *binding
> depth*, and we report precision as a function of depth. The schema-free variant C4N
> operates at depth 0 and binds 32 decoys and zero authentic seals. The contribution is not
> that markers were planted — they were, and a depth-0 rule over them fails — but that
> retention state has a second, unclaimed function: it is a disambiguation key over future
> observations, and only that function explains the result.

---

### S2. The render is a second lossy stage, and it caps your own method at N=48

**Claim (one line).** Every published bound on compaction constrains the *store*; none
models the deterministic function that turns the store into the prompt, and in this system
that function — not information loss — is the binding constraint at long horizon.

**VERIFIED IN CODE.** `harness/slots.py:194-225`:

- line 201: `parts = [by[f"p{i:02d}.md"] for i in range(1, 49) ...]` — `packet_concat`
  iterates p01..p48 and stops.
- line 205: `crit = ", ".join(sorted(self.critical_ids)[:48])`.
- line 209: `facts = " | ".join(seal_facts + other[:24])` — post-fix, seal facts are
  uncapped, *other* facts are capped at 24.
- line 210: `progress_events[-16:]`, line 222: `last_error[-800:]`.
- `compactor/policies.py:653` is the **only** call site of `slots.render()` outside C4's own
  gate checks. Only C4 renders slots. This matters (see KILLED, K3).

So C4 has a render ceiling at N=48 fixed in source, entirely independent of any
information-theoretic argument.

**Correction to the candidate write-up.** Do not sell the `horizon_oracle.json` (N=15 C4
FAIL) vs `horizon_oracle_20260816T162358Z.json` (N=15 C4 PASS) pair as a "contradiction I
discovered in the archive." Your own `analysis/horizon_READ_ME.md` already documents it as
a dated renderer fix and instructs which file to cite for what. Presenting it as a
discovery when your repo already explains it looks worse than presenting it as what it is:
a controlled single-variable manipulation you performed. Frame it as: *store held constant,
render changed, outcome flipped.*

**Exact offline experiment.** Write `eval/render_replay.py`. Zero model calls.

1. For every `trajectories/*/result.json`, load the archived `slots` dict, feed it to the
   current `SlotStore.render()` and `packet_concat()`, and compute **held-not-rendered**:
   gold strings present in `slots.facts` but absent from the rendered block. Report per
   policy and per task. The pre-fix N=15 C4 cell is the positive control and must come out
   positive.
2. Report the paired manipulation as your figure: identical `slots`, identical
   `compact_events`, identical step count, ~13-token peak delta, PASS/FAIL flip.
3. **Pre-register in the text, before running:** because `packet_concat` iterates
   `range(1, 49)` and `critical_ids` renders `[:48]`, C4 must pass at N=48 and fail at
   N=49, with `slots.facts` still containing all 49 hop facts at the failure. Then run the
   oracle sweep to N=60. It is deterministic — `model: "oracle-script"`,
   `compressor_prompt_tokens: 0` — so it costs nothing but wall time. If it fails earlier,
   you have found a second render bound; report that instead. Either outcome is a result.
4. Fold in the store-hash checker as the *instrument*, not as a separate contribution:
   hash `(task_id, condition, seed, horizon, slots, compact_events)`, group, and flag any
   group with more than one distinct `success`. That is a mechanical, judgement-free
   definition of CHANNEL, which is what your taxonomy currently lacks.

**Days:** 3.

**Closest prior work.**
Rate-distortion Fano bound conditioned on store budget B —
https://arxiv.org/html/2607.08032v1.
VISTA Proposition 1, conditioned on `H(R) <= B` — https://arxiv.org/html/2606.30005v1.
TRACE, which states its verifier "may not capture silent state corruption" —
https://arxiv.org/abs/2608.06503.

**Tightest defensible phrasing.**
> Existing lower bounds on compaction constrain the retained store. Deployed compactors
> have a second stage: a deterministic render that emits a bounded prompt from that store.
> In our harness that function truncates at `critical_ids[:48]` and concatenates only
> `p01..p48`, so C4 carries a render ceiling at N=48 that no information-theoretic argument
> predicts and that we confirm by pre-registered prediction. We also exhibit a paired run
> in which the serialised store, the compaction-event log and the step count are identical
> and only the render differs, and the task outcome flips. The bounds are therefore not
> tight for any compactor with a distinct render stage, and the strongest instance of this
> is a hard ceiling in our own method.

---

### S3. Per-fact survival: fix your n without a model call

**Claim (one line).** Re-index the archive by *fact* rather than by *run*, giving thousands
of censored observations of how many successive compaction events a fact survives — which
answers a gap the field's own survey names as almost never measured.

**Exact offline experiment.** Write `eval/fact_survival.py` over all
`trajectories/*/result.json`.

For each run, take the gold fact set from the frozen task (T20: the twelve `pNN.md:SEAL`
pairs and their N>12 extensions; T30/T31: the eight `Qn` answers, recoverable from
`workspace/answers.json`). For each gold fact record: birth index (first `compact_events`
index at or after the step whose observation contained it), death index (first index after
which the fact is absent from the **rendered context**, see the correction below), required
index, and a censoring flag. Emit one row per (run, fact). Plot fact-presence against
compaction-event count, stratified by policy and by eviction reason class.

**TWO CORRECTIONS THAT ARE NOT OPTIONAL.**

1. **Evaluate presence against what the policy RENDERS, not against `slots.facts`.**
   `slots` is populated by `harness/agent.py` for every policy as telemetry, but
   `compactor/policies.py:653` shows only C4 renders it. Any "fact present" test run against
   `slots.facts` will report every C1/C2/C3/C5/C6 failure as CHANNEL and none as
   INFORMATION, which is an instrumentation artifact that would refute your own headline.
   Use `build_messages` output.
2. **Drop the inferential statistics.** The oracle cells are deterministic and seeds 0/1/2
   are byte-identical. A log-rank test over identical replicates has no sampling
   distribution, and a bootstrap CI over three copies of one number is fabrication. Report
   the survival curves as *descriptive*, state that oracle mode is deterministic, print the
   diff proving seeds are identical, and report no error bars with an explicit reason. That
   is a stronger answer to "you ran it once" than any manufactured interval.

**Days:** 3.

**Closest prior work.**
Rate-distortion survey naming repeated compaction as uncovered —
https://arxiv.org/html/2607.08032v1.
Governance Decay's constraint survival across R=0..4 compaction rounds —
https://arxiv.org/abs/2606.22528.
Time-To-Inconsistency (survival with right-censoring on LLM turns; single event type) —
https://arxiv.org/html/2510.02712.

**Tightest defensible phrasing.**
> Compaction is reported per episode; the quantity that matters is per fact. We re-index
> 262 archived runs by gold fact, yielding N observations of fact presence in the rendered
> context as a function of the number of compaction events elapsed since the fact was
> produced. Verbatim copy-through is idempotent under repeated application and LLM
> rewriting is not, which predicts a flat survival curve for C4's slot facts and geometric
> decay for C2/C3; we state the prediction before the fit. Oracle mode is deterministic and
> we report no confidence intervals, because there is nothing to resample.

---

### S3b. Extension, only if S1–S3 land early: depth or interference?

Reuse the S3 per-fact table and add two covariates — hop distance from production to
required use, and the count of same-shape decoy candidates introduced in that interval
(computable with the S1 k=0 matcher). Then run the identifying manipulation: hold N=12
fixed and ablate decoy lines from *archived copies* of the workspace (95, 48, 24, 12, 6, 0
per packet), replaying the deterministic oracle. That varies interference with distance
held constant, which the horizon sweep cannot do. Prediction: distance dominates for C1
(FIFO drops by position regardless of content), interference dominates for C4N (capture
happens at extraction time), neither predicts much for C4 until the S2 render ceiling
binds. **+2 days.** Do not start this until S1, S2 and S3 are written up.

---

### S4. The replay-gap paragraph (NOT a chapter)

Downgraded from the candidate list. Your live coverage is principally T30 with C0/C4/C6
plus fragments. A Kendall tau over that many pairs is not a statistic and printing one
invites the attack it was meant to prevent. Do this instead, in **half a day**:

Build one table from `analysis/matrix_latest.json`,
`analysis/live_scoreboard_20260825T085225Z.json` and
`analysis/live_c0_c4_c6_curated.md`: (task, policy, oracle outcome, oracle peak, live
outcome, live peak, live total, live steps). Print n in the first sentence. Then ship the
licensing statement, which is the actual deliverable:

> Oracle isolation licenses claims about whether a fact was carried through compaction,
> because that is a string-membership property of the rendered context and does not depend
> on the agent's choices. It does not license claims about step count, total cost, or
> recovery behaviour, because those are closed-loop quantities — our own live data shows
> C4 taking 1.5–2.3x more steps than C0, and C6 succeeding by re-reading at 314,875 total
> tokens against C4's 32,218, neither of which the oracle's fixed tool script can express.

Cite The Replay Gap (https://arxiv.org/abs/2608.08239), state that it is about model
switching and says nothing about compaction, and pre-empt the transfer rather than claiming
to have measured it.

---

## 3. KILLED

Do not re-propose these. Each has a kill shot that survives.

### K1. "The Absolute Floor" / ratio-to-information-theoretic-optimum — **DEAD**

**Kill shot.** The counting argument is false for your own generator.
`tasks/T20_packet_chain/make_packets.py` hardcodes `SEALS_12` and derives every longer
chain from a deterministic recurrence over `seed`, so a policy that memorises twelve
constants passes while holding zero bits. `ALPH` is 32 characters, not 36, so the figure
h = 4·log2(36) in the candidate write-up is wrong. And the move is already published twice:
Nagle et al. build a synthetic corpus *precisely because* the optimum is computable, draw
the floor, and plot methods against it (https://arxiv.org/abs/2407.15504 — which you cite
as prior work while misreading it), and Context Compaction Theory transports it to agent
compaction, picking set membership because "its optimal context compaction budget is known"
and comparing a production endpoint to a Bloom filter of matched size
(https://arxiv.org/abs/2608.01326). Also: the slope figures quoted (6789 tok/hop, R² .9999;
24 tok/hop, R² .985) are not in your artifact —
`analysis/horizon_slopes_overnight.json` records C0 slope **6671.03**, R² **0.99944**, and
C4 slope **27.46**, intercept 13095.4, R² **0.99617**. Fix those numbers everywhere.

**What you may keep (half a page, in the C4 limitations section, framed against yourself):**
each seal is stored twice — once in `critical_ids`, once path-prefixed in `facts` — so C4's
growing state carries a measured ~2x duplication plus an 8-character path prefix per fact.
C4's near-flat slope is not evidence of near-optimal encoding; it is evidence that the
growing part of C4's state is small in absolute terms while still several times larger than
the payload it protects. That is an encoding-overhead audit, not an optimality claim, and
it is the only new sentence available here.

### K2. "The Conservatism Inversion" as a design law — **DEAD**

**Kill shot.** The law has exactly one instance: yours. CWL gates on the *absence* of
un-evicted dependents, so a false edge over-retains — conservative-safe, not inverted, and
CWL already analyses annotator error itself (https://arxiv.org/abs/2606.11213). CoACT's
next-action preservation is a behavioural sufficiency test, not an extraction-completeness
certificate, so under your own law it sits in the safe class
(https://arxiv.org/abs/2607.02911). Strike both generalisation targets and what remains is
the tautology that a fallible predicate authorising deletion deletes things when it is
wrong, instantiated solely by your own broken ablation. Worse, the repair is published: the
rate-distortion survey states "never irreversibly discard what you cannot re-derive
cheaply" (https://arxiv.org/html/2607.08032v1), ARC replaces observations with citations
into an append-only log (https://arxiv.org/abs/2607.25066), and Blast Radius / HCRC already
names gate-licensed compaction *and* concedes its misclassification exposure
(https://arxiv.org/html/2608.07440). The exposure is also published as an attack (COMA,
https://arxiv.org/html/2510.22963v4).

**Feasibility kill, separately.** The proposed experiment is not runnable. Verified on
disk: `compact_events` carry `{reason, count, sometimes path}` with no span id and no fact
id; `tool_trace` is a list of command strings; slot facts are bare `k:v` strings with no
provenance; no observation text is stored in `trajectories/`. There is no fact→dump join in
the archive, so no invertibility predicate can be evaluated over `compact_events`.

**What you may keep (one paragraph, inside the P1 section):** C4's gate overloads one event
— "a fact was bound from dump D" — with two independent roles, a retention reason for the
fact and a completeness certificate for D. Role one is precision-tolerant; role two is not.
Therefore extractor *precision*, not recall, decides whether true evidence survives. Cite
Blast Radius for gate-licensed compaction and ARC / the rate-distortion survey for the
repair; claim only the measurement.

### K3. "Competing Risks and Censoring" — **DEAD**

**Kill shot, two of them.** (a) Your seeds are inert: seeds 0/1/2 return byte-identical
success, reason, steps and peak in every oracle cell, so the bootstrap CI resamples one
number three times and the log-rank test has no sampling distribution. (b) The "no
judgement calls" cause rule returns CHANNEL for *every* verify failure and INFORMATION for
*none*, including the C1 cells your thesis calls identifier loss — because `slots.facts` is
telemetry populated for every policy while only C4 renders it
(`compactor/policies.py:653`). The analysis does not add rigour to your headline; it
refutes it with an instrumentation artifact. Separately,
`analysis/RQ2_CODEBOOK.md` states your taxonomy is multi-label and that "counts are label
occurrences, not exclusive partitions" — competing risks requires exactly one cause per
unit, so the estimator does not apply. And the conclusions are each published: Ord already
attacks METR's logistic on parsimony grounds (https://arxiv.org/abs/2505.05115); Aegis
already defines resource exhaustion as a first-class failure type and already reports that
it masks true capability (https://arxiv.org/pdf/2508.19504).

**What you may keep (three sentences, half a day):** declare determinism and print the
seed diff instead of faking replication; report N* as a sweep-relative interval
(`N*(C4) ∈ (30, ∞)` on the declared grid, never `N* = 36`); and convert C0's censoring into
a budget-equivalence number — C0 has no information failure on this family at any tested N,
it has a budget failure, and reaching N=36 would require raising `caps.max_tokens_episode`
(2e6) by 2.9x, at which point C0 costs 10.4x C4. Verified totals: C0 needs 2,672,391 at
N=24 and 3,990,754 at N=30 (`analysis/horizon_slopes_overnight.json`).

**Hard prerequisite for anything horizon-shaped:** do not put pre-fix and post-fix rows in
one table. `analysis/horizon_READ_ME.md` says C4 fails at N=15 pre-fix and passes post-fix,
and C1/C2/C3/C5/C6 have *never* been re-run with the fixed renderer. There is currently no
single code version on which a cross-policy horizon comparison exists. Say that out loud in
the methods section or an examiner will say it for you.

### K4. "Destruction Receipts" — **DEAD**

**Kill shot.** Your own P1 result is the counterexample. C4N stated an appraisal ground for
all 354 of its evictions, emitted not one budget-driven event, and failed 11/11. You would
be measuring whether the policy *spoke*, not whether it was *right*. Pooled, the headline
looks true (budget-ground runs fail 30/39 = 0.77 vs appraisal-ground 41/82 = 0.50) but the
comparison is confounded 1:1 with policy identity — only 3 of 134 event-bearing runs
contain both classes. Within C4, the only policy where both occur, the effect **reverses**
(budget 2/7 = 0.29 fail, appraisal 30/71 = 0.42). The one-liner also contains a factual
error: C0 emits zero events because it never evicts (72/72), while holding the best
absolute success count (41/72), so "destroying context with no record" is simply wrong.
And the artifact is published: MemLineage emits tombstones naming the deleted entry id and
the deletion reason in a Merkle log (https://arxiv.org/pdf/2605.14421); OpenHands ships
`AgentCondensationAction` records in an append-only event log; the failure-attribution move
is done more rigorously one layer down by KV-cache error certificates
(https://arxiv.org/html/2607.21475v2).

**What you may keep (one paragraph):** the set of reason codes a policy can emit is fixed
by its trigger design, and every baseline here is single-ground (C2: `every_n` only; C3:
`token_threshold` only; C5: `agentdiet_delay` only; C6: `retrieval_externalise` only; C0/C1:
none). C4 is the only policy whose individual eviction decisions are *contestable*. Then
the counterweight, which is the publishable half: multi-ground expressiveness is necessary
but not sufficient — C4N has six grounds and fails 11/11, so a stated ground makes an
eviction contestable, not correct. Drop MUSTIE and FRE 1006; they will read as ornament.

### K5. "Belady's Anomaly for Context" — **DEAD**

**Kill shot.** `compactor/policies.py:272` — `tail = state.steps[-self.k:]`. Retention at k
is a strict subset of retention at k+1. That is Mattson's inclusion property, C1 is a stack
algorithm, and Belady's anomaly is *provably impossible* for it. Your monotonicity test on
C1 is a one-line theorem, not an experiment. Independently, the substantive finding is
already published: ARC sweeps recall budget and reports "accuracy is a single-peaked,
inverted-U function of recall budget, not monotonic," attributing it verbatim to distractor
admission (https://arxiv.org/html/2607.25066), and budget non-monotonicity in KV
compression is a paper title (https://arxiv.org/html/2605.08234). Also fatal to the C3 arm:
`eval/horizon.py` calls `make_policy(cond, cfg, summariser=None)`, so C2/C3 in the oracle
corpus fall through to an extractive stub. A T_hist sweep would measure a four-line
truncation, not an ACON-like gate.

**What you may keep, if anything:** the inclusion property as a *proof device*. Retention
is provably monotone, so any non-monotonicity in end-task success is localised to the
readout — first-match-in-blob binding order in the finalizers, where a larger window admits
an earlier decoy that shadows the correct binding. That is a fourth failure mode
(SHADOWING) living in your own extractor, which is honest, but it is a footnote to S1, not
a section.

### K6. Store-hash audit as a standalone contribution — **FOLDED**

Not wrong, but thin on its own: `analysis/horizon_READ_ME.md` already documents the N=15
PASS/FAIL pair as a dated renderer edit and already instructs which artifact to cite for
what. Presenting your own documented bookkeeping as a discovered contradiction is worse
than presenting it as a controlled manipulation. Ship the checker as the *instrument* inside
S2, step 4.

### K7. Standing "do not pursue" list

Checked and occupied. A hostile examiner finds all of these in ten minutes.

- **MVCC / tombstones / staleness for agent memory** — https://arxiv.org/abs/2606.26511.
- **Content-addressed store + recall handles as a contribution** — ARC does this completely
  with lower bounds, https://arxiv.org/abs/2607.25066. Your C6 is a baseline, not a method.
- **The GC analogy itself** — roots, reachability, weak refs, tri-colour, write barriers,
  generational collection are all published as framing, including Self-GC
  (https://arxiv.org/pdf/2607.00692). Cite it as inherited vocabulary; put novelty in the
  measurement.
- **"Protected slots" as a novel mechanism** — Constraint Pinning, including the
  slots-off-style ablation, https://arxiv.org/abs/2606.22528.
- **"Slots beat prose summaries at matched budget"** — https://arxiv.org/abs/2606.14875.
- **"Oracle isolation" as a novel design** — MemGym's memory-isolated scoring,
  https://arxiv.org/abs/2605.20833.
- **"We discovered three failure modes"** — F1/F2/F3 in the EMNLP'26 survey
  (https://github.com/YerbaPage/Awesome-Agent-Context-Compression) and L0–L8 in
  https://arxiv.org/abs/2607.22448 anticipate INFORMATION and CHANNEL. Reposition as: *we
  ship a deterministic, log-computable discriminator that assigns a mode.* Only RESOURCE is
  absent from both, and Aegis has that too (https://arxiv.org/pdf/2508.19504).
- **Beating ACON** — https://arxiv.org/abs/2510.00615. You do not. Do not construct a
  metric under which you appear to.

---

## 4. WHAT IS GENUINELY UNCLAIMED IN THIS FIELD

Short and honest. This is what is left after the adversarial pass.

1. **Retained state as a disambiguation key.** Every published pinning/retention scheme
   uses the protected set as an *output* of the compactor. Nobody feeds it back as an
   *input* to the next extraction decision, so nobody has measured the precision gain from
   doing so. Constraint Pinning explicitly concedes it "requires the constraint to be
   extractable as a quotable rule" and never treats the *selector* as an attack surface —
   https://arxiv.org/abs/2606.22528. **This is S1 and it is your best ground.**

2. **The render stage as a distinct binding constraint.** All 2026 bounds condition on the
   store budget: Fano on B (https://arxiv.org/html/2607.08032v1), VISTA's pigeonhole on
   `H(R) <= B` (https://arxiv.org/html/2606.30005v1). Two-stage "draft then render under
   budget" exists as engineering in production harnesses, never as analysis. **This is S2.**

3. **Repeated compaction.** Named as open by both the rate-distortion survey ("the repeated
   compaction that agents actually perform is almost never measured",
   https://arxiv.org/html/2607.08032v1) and Context Compaction Theory ("we leave extending
   our model to a sequence of context compactions as an open problem",
   https://arxiv.org/abs/2608.01326). **This is S3.** Note: the theory paper's open problem
   is how error grows with the *number* of compactions — that is exactly your per-fact
   cycle axis, and it is the one bound-flavoured target still available.

4. **Composition of add-attack and delete-attack on the compactor.** Governance Decay makes
   the summariser *drop* a rule (https://arxiv.org/abs/2606.22528); memory poisoning makes
   the compactor *keep* a decoy (https://arxiv.org/abs/2606.04329). The coupled case —
   decoy gets *admitted* and admission itself licenses *deletion* of the true evidence — is
   not in the literature, and `analysis/POISON_AUDIT.md` already documents an accidental,
   adversary-free instance. Report it exactly as your own audit already frames it, including
   its "What this does NOT establish" section. Do **not** upgrade it into a designed attack;
   the non-adversarial framing is the stronger claim and it is the one your data supports.

5. **Removal provenance.** The execution-provenance survey covers write, retrieval,
   temporal-validity and conflict provenance and omits removal
   (https://arxiv.org/html/2606.04990v4). But MemLineage and OpenHands both ship removal
   records, so the correct position is "we report a removal-provenance log as a by-product
   of a coverage gate," never "nobody can produce this artifact."

6. **Not unclaimed, contrary to the candidate list:** absolute/information-theoretic floors
   (K1), competing-risks/threshold statistics (K3), budget non-monotonicity (K5), per-eviction
   rationale logs (K4), conservative-GC safety asymmetry as a design law (K2).

---

## 5. IF COMPUTE COMES BACK

Two experiments. Nothing else. Do not spend recovered compute on making C4 pass more tasks.

**C1. Re-run C1/C2/C3/C5/C6 on the post-fix renderer.** This is the highest-priority
purchase and it is not glamorous. Right now `analysis/horizon_READ_ME.md` says the baselines
were measured on a code version that no longer exists, so your cross-policy horizon table
compares across renderer versions. Everything in the results chapter rests on that table.
Fix it first. Cost: the oracle path is free; only the live/summariser policies (C2, C3) need
model calls, and `eval/horizon.py` currently passes `summariser=None`, so you would also be
fixing the fact that C2/C3 in the oracle corpus are extractive stubs, not the policies you
describe in the paper. Until that is done, label every C2/C3 oracle result "with extractive
fallback summariser" or drop it.

**C2. C4N replication at n > 2.** Your entire P1 negative result — the evidential core of
survivor S1's cross-tabulation and of the threat-model paragraph — rests on **two** C4N runs
on T20 and five on QA, one harvest model, three frozen prompts
(`analysis/POISON_AUDIT.md`). A poison rate of 1.000 over two runs is not a rate. Ten runs
across two harvest models would make it one. This is cheap and it is the single number an
examiner is most likely to attack.

**Do not buy:** more tasks, more policies, an AppWorld attempt, or a rerun of nq_multi_8.

---

## 6. WHAT THIS DOES NOT FIX

Be explicit about all of this in the thesis, before the viva, in your own words.

1. **ACON is unbeaten and stays unbeaten.** Official nq_multi_8, 3 items: C0 mean EM 0.667,
   C4 0.167, C4N 0.167 (`analysis/acon_nq_20260816T155842Z.json`,
   `analysis/acon_nq_20260816T163751Z.json`). Nothing in this memo changes that, and no
   metric proposed here should be constructed so that it appears to. AppWorld was never
   attempted. Say both in the abstract.

2. **Planted-marker dependence is measured, not erased.** S1 shows the *label* is not the
   mechanism — a depth-0 selector over your own markers achieves precision 0.010 and fails.
   It does **not** show that C4 would work on unlabelled prose. The keyed join still
   requires a structurally privileged field (a harbor header, a `QUESTION_ID`) to exist and
   to be locatable by a hand-written rule. Your tasks supply that; natural corpora may not.
   The honest statement is: *significant properties here are declared, not discovered, and
   we measure both the benefit of declaring them (slots-off ablation) and the cost of trying
   to discover them (C4N).* That is a scoping limitation, and it is load-bearing.

3. **n is small and the seeds are inert.** 262 archived runs, but oracle seeds 0/1/2 are
   byte-identical, live coverage is principally T30 with C0/C4/C6, and C4N is n=2 on T20.
   S3 raises the *unit count* by re-indexing to facts; it does not raise the number of
   independent experiments. Do not let the fact-level n be mistaken for run-level n.

4. **The oracle does not license cost or behaviour claims.** Step inflation (C4 at 1.5–2.3x
   C0's steps) and C6's re-read recovery are invisible to a fixed tool script. S4 states
   this; it does not measure it away.

5. **The T20 instance family is nearly degenerate.** `SEALS_12` is hardcoded and longer
   chains come from a deterministic seed recurrence, so the task family as generated carries
   ~log2(3) bits across your three seeds and 0 bits for N ≤ 12. That kills K1 outright and it
   also weakens any claim that C4 is "learning" anything; it is copying constants through.
   Volunteer it.

6. **Every horizon number in the current draft may cite the wrong slope.** The repo says C0
   6671.03 tok/hop (R² 0.99944) and C4 27.46 tok/hop (R² 0.99617). The draft says 6789 /
   0.9999 and 24 / 0.985. Fix this globally before anything else — a wrong number an
   examiner can check in your own JSON is more damaging than a weak claim.
