# Context compaction as online paging with lossy pages — theory note (Phase A), 2026-09-15

Status: draft for the paper's theory section. Positioning (added after the 2026-09-15 literature check): the paging framing is prior art -- MemGPT (2310.08560), Demand Paging for LLM Context Windows (2603.09023) and Neural Paging (2603.02228, which defines a Semantic Belady optimum and bounds competitive-ratio degradation under policy-dependent access in its Theorem 4). Our additions are A1 (certified notes so fact requests never miss), the measured ratio on real agent traces, and the direct measurement of policy-dependent access (§6b). Two propositions are direct restatements of measured
results; the theorem is a transfer of Sleator–Tarjan under assumptions that are exactly our safety
rules plus one behavioural assumption (A2) that we state, do not prove, and test empirically.

## 1. Model

An episode is a sequence of steps t = 1..T. Step t produces an observation (a *page*) o_t of size
s_t tokens (tool output). At each step the policy holds every earlier page in one of three states:

- **RAW** — the full text is in context, cost s_i.
- **NOTE** — the page was freed and replaced by a certified note of cost c_i ≪ s_i (path + the facts
  harvested from it; in C4 this is the sketch).
- **DROPPED** — nothing in context (acknowledgements, and pages the diary lists by name only), cost 0.

The *raw window* is the set of RAW pages; its size is the cache size k. Context cost at step t is
`cost_t = overhead + Σ_{RAW} s_i + Σ_{NOTE} c_i`. Two objectives: **peak** = max_t cost_t and
**carried** = Σ_t cost_t (our "total" column).

The agent issues *requests*. A request is either a **fact request** (the agent uses a value f that
originated in page i) or a **page request** (the agent reads page i again: same path, overlapping
range). A fact request is served if page i is RAW or if f ∈ facts(note_i). A page request is served
iff page i is RAW; otherwise it is a **miss**: the agent re-reads, which appends a fresh copy of the
page (cost s_i) and consumes one step.

## 2. Assumptions (each one is a rule we already enforce, except A2)

- **A1 Certificate.** A page enters NOTE only when every fact it supports is in its note and the
  note is verified against the page (`dump_supports_fact`, invertibility check, coverage gate). Hence
  fact requests never miss. This is the C4 gate; the poison audit (240 real / 0 decoy) and every
  failed run holding 8/8 facts are its empirical face.
- **A2 Fixed request sequence.** The page-request sequence σ does not depend on the policy. This is
  the standard paging assumption and it is *false in general* for agents: the replay shows loops
  whose working set is ≥ 9 under a 2-page window, and the same agent read each page once under a
  4-page window. We keep A2 for the theorem and replace it with a direct measurement of the working
  set per model in Phase C.
- **A3 Bounded working set.** σ has a working set W (the smallest k for which LRU incurs only
  compulsory misses).

## 3. Propositions (restatements of measured facts)

**Proposition 1 (the floor).** With k = 0 every page request misses. If the agent issues at least
one page request per page, misses ≥ number of distinct pages, and each miss re-appends the page at
full size. *Measured:* COST_FLOOR.md, k_raw = 0 thrashes on every model; one raw observation is
necessary.

**Proposition 2 (fact-only work is free to compact).** If σ contains only fact requests, then under
A1 the all-NOTE policy (k = 0 for eviction, facts served from notes) is optimal for both peak and
carried cost: peak = overhead + Σ c_i. *Measured:* the oracle, whose finalizer reads facts from the
compacted context, passes T22 at 4,959 vs 29,035 (−82.9%) and T30/T31/T20 at the recorded peaks.

**Proposition 3 (failures are misses, not information loss).** Under A1, a task can fail under
compaction only through (i) page-request misses that the agent does not recover from (thrash), or
(ii) a decision the agent makes on the compacted view that it would not make on the raw view
(stop-early, narrate). Neither is an information-loss event. *Measured:* every failed compacted run
on Codestral held all facts; failures were 42–103 re-reads (thrash) or a ticket written at p10
(decision on the compacted view).

## 4. Theorem (competitive window)

Let LRU_k denote: keep the last k *observations* RAW (acknowledgements do not count), free on
eviction into a certified NOTE, fetch on miss. Let OPT_k be the offline optimum (Belady) with the same k.

**Theorem.** Under A1–A2, for any σ, `misses(LRU_k, σ) ≤ k · misses(OPT_k, σ) + k`.
Consequently, if σ has working set W ≤ k, LRU_k incurs only compulsory misses.

*Proof sketch.* Under A1 only page requests can miss, so the problem restricts to classical paging
over the page-request subsequence of σ with unit miss cost. Sleator–Tarjan (1985) gives the
k-competitiveness of LRU against OPT on any request sequence; the additive k covers the initial
fill. The working-set corollary is the standard property of LRU. The only change from the classical
setting is that evicted pages leave a note; by A1 the note never causes a miss, so the miss sequence
is unchanged. ∎

*What the theorem does and does not say.* It bounds misses, i.e. wasted steps and re-fetched tokens,
not peak. Peak is bounded trivially by `overhead + k·s_max + Σ c_i`. It does not cover A2-violations:
an agent whose request sequence changes with the window can defeat any fixed-k analysis. That is why
the controller below exists and why Phase C measures W per model directly.

## 5. Proposition 4 (the controller converges to the working set)

The C7 controller starts at k_0 = k_raw and does k ← k+1 on every miss (bounded by k_max), and
k ← k−1 after w miss-free acting steps (bounded below by k_raw).

**Proposition 4.** Under A1–A3 with W ≤ k_max, the controller reaches k ≥ W after at most
(W − k_0) misses beyond compulsory ones, and from then on incurs no non-compulsory misses while the
working set is stable; its raw window therefore settles at W without W being known in advance.
If W > k_max, misses continue at the rate of a k_max cache. *Consequence for our data:* the replay
measured W ≥ 9 for the recorded Codestral loops (generated under k = 2). If A2 held exactly, a
controller with k_max = 6 would NOT stop those loops; the live P1 test is therefore a test of A2 as
much as of the controller. Either outcome is informative and both are pre-registered.

## 6. What Phase C measures against this note

| quantity | theory object | how measured |
|---|---|---|
| working set W per model and task | A3 | fixed-k sweep k = 1,2,3,4,6; W = first k with no re-reads and completion |
| miss ratio | Theorem | replay (eval/paging_replay.py) on every live trajectory: LRU_k and OPT_k misses on the recorded σ |
| convergence | Proposition 4 | C7 trajectories: the k_obs path in compact_events |
| A2 violation | assumption | the same task at different fixed k: does σ change? (it did: 9 vs 11 reads) |

## 6b. A2 measured (2026-09-15)
The divergence probe (CHOOSER_RESULTS.md) sampled the model ten times at one recorded decision prompt with the raw window rebuilt at 2, 4 and 10 pages: loop-entry 3/10, 0/10, 0/10; act 7/10, 10/10, 0/10; continue-reading 0/10, 0/10, 10/10. The request sequence is a function of k. This is the empirical counterpart of Neural Paging's Theorem 4. A2 fails quantitatively, and the theorem must be read as a statement about the paging skeleton for a FIXED sequence; the controller's role is to change which sequence the agent produces, which the theorem does not model.

## 7. Honest limits
- A2 is the load-bearing assumption and we know agents violate it. The theorem is a statement about
  the paging skeleton of the problem, not about agents in general.
- Page sizes vary (weighted paging); Belady is optimal only for unit costs. Our pages within a task
  are near-uniform (packets 191 lines, refs 200 lines), so we use unit-cost OPT and say so.
- Stop-early decisions (T20 on Codestral) are outside this model entirely: the page was RAW.
