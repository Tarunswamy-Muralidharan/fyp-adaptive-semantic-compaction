# Plan for a breakthrough, deadline set aside — 2026-09-15

Premise: a breakthrough is a claim that changes what people believe, backed by theory AND evidence
that others can reproduce. Numbers alone (92% → 95%) are not one. Below is the one claim our evidence
points at, why it would be a breakthrough, and the program to earn it. Every phase has a falsifiable
statement and a "what if it fails" line. Nothing here weakens a task, a checker, or a rule.

## 0. The claim

> **Context compaction for agents is an online paging problem with lossy pages.**
> The raw window is a cache of size k. Every tool observation is a page. The agent's future reads are
> the request sequence, which the policy cannot see. "Harvest-and-free" is compressing a page into a
> certified summary that may still serve a request. A re-read of a freed page is a cache miss whose
> cost is a fetch (tokens + a step). The failures we recorded on two model families are the classic
> paging pathologies: thrash when k is below the working set (re-read loops), eviction of a page still
> being loaded (premature free on partial read), and stale compressed pages that no longer satisfy a
> request (stop-early on a partial concatenation).

Why this is a breakthrough if it holds: it gives the field (a) a 40-year-old theory with known
optimal and competitive algorithms, (b) a definition of the per-model "working set" that explains why
Qwen needs k=2 and Codestral k=4, (c) a policy with a provable guarantee (certificate-gated
compression + fetch-on-miss is competitive with the offline optimum that knows the future), and (d) a
way to *predict* a model's safe window from a cheap probe instead of running the task. No paper in
our 2026 set frames compaction this way; ACON, VISTA, Slipstream treat it as summarisation quality.

## 1. Phase A — Theory (no compute, 1–2 weeks)

A1. Write the model. State: window of k raw pages; freed pages carry a certificate (the note contains
    every fact the page supports, verified by `dump_supports_fact`). Requests: read(path, range) and
    "use fact". A request is served from raw (cost 0 extra), from a certified note (cost 0 if the request
    is for a certified fact, miss otherwise), or by fetch (re-read: cost = page tokens + 1 step).
    Objective: total tokens carried over the episode (our "total") subject to task completion.
A2. Prove: with perfect certificates, fetch-on-miss + LRU eviction of raw pages is k-competitive on
    total cost against the offline optimum (this should follow Sleator–Tarjan almost directly; the
    new part is the lossy-page case with certificates).
A3. Prove the floor: with k=0 no online policy is competitive (every read is a miss) — this is our
    COST_FLOOR result stated as a theorem.
A4. Characterise the working set: k*(model, task) = the smallest k with no misses in the model's own
    request sequence. Show k* is a property of the sequence, hence of the model, not of the policy.
    Falsifiable: if k* measured on Codestral varies wildly across tasks with identical page sizes,
    the working-set framing is wrong.
Deliverable: a 4-page theory note with definitions, two propositions, one theorem. If A2 does not go
through cleanly, the fallback is a stated conjecture with the empirical competitive ratio measured in
Phase C, still novel.

## 2. Phase B — The algorithm (1 week, oracle only, $0)

B1. Implement the chooser exactly as the theory says: raw window = LRU cache of k_obs pages; freed
    pages = certified compressed pages; **fetch-on-miss** = the undo rule (restore raw on re-read);
    per-page method = the method table in ADAPTIVE_PLAN.md (FREE / SENTENCE STUB / DROP / POINTER /
    CLIP / LLM SUMMARY). k_obs adapts: +1 on a miss, −1 after w miss-free uses.
B2. Build an **offline optimum** for our tasks: replay any finished trajectory's request sequence and
    compute the best possible eviction/compression schedule (Belady on the recorded reads). This is
    only possible because we log every read. It gives, per trajectory, OPT and the policy's ratio to
    it: **the first measured competitive ratio for an agent compaction policy.**
B3. Oracle regression: chooser-off == C4 byte-identical; chooser-on ≤ C4 on every task.
Falsifiable: if the chooser is worse than a fixed k on the recorded sequences, the adaptive rule is
wrong, not the theory.

## 3. Phase C — Evidence on two families (2 weeks, ≤ $3 Mistral + any free model that appears)

C1. Working-set measurement: for Codestral and (when a Qwen endpoint returns) Qwen, run each task at
    k = 1, 2, 3, 4, 6 with fixed policy; record misses (re-reads of freed pages) and completion.
    Prediction: completion jumps to ~100% exactly where misses reach zero; that k is k*. We already
    have T22 (k=2 ok on both), T31 (Codestral k*=4), T21 (k* ≥ 4 for Codestral).
C2. Chooser live: `C7_full` and `C7_undo_only` on T21, T31, T22, NQ-20, n=3. Predictions P1–P6 from
    ADAPTIVE_PLAN.md, plus: **the chooser's k_obs converges to k* from C1 without being told.**
C3. Competitive ratio in the wild: ratio of each live trajectory's cost to its Belady optimum. Prediction:
    ratio ≤ k_obs+1 on every finished run (the theorem), and much smaller than the fixed-k policies'
    ratio on the tasks where they looped.
C4. The probe (the practical payoff): a 20-call test that estimates a model's k* without running any
    task — feed the model a certified note for a page, ask it to act, and measure how often it re-reads.
    Prediction: probe-estimated k* matches C1 within ±1 for both families. If this holds, a practitioner
    can size the window for a new model in one minute. That is the headline demo.
Falsifiable at every step; any failure is reported with its trajectory.

## 4. Phase D — Beating the field on its own ground (only after A–C, budget permitting)

D1. Official ACON nq_multi_8 with the chooser (prose route + undo). Today C4 is 0.281 vs C0 0.406.
    Target: match C0 EM at lower total. Honest expectation: partial recovery. If it does not beat ACON's
    number, we say so; Phases A–C stand on their own.
D2. AppWorld or another public agent benchmark if a free endpoint with tools appears. Not required.

## 5. What "breakthrough" would look like when written

Title-level claim: *Compaction is paging: a certified, self-correcting context policy with a competitive
guarantee and a one-minute probe for the safe window.* Evidence: theorem + two model families + measured
competitive ratios + the probe predicting k*. That is a claim that changes how people design these
systems, which is the only kind of breakthrough that survives review.

## 6. What could still sink it, said now
- A2 may need assumptions (certificate correctness, independence of requests from the compaction) that
  hold in our harness but not in general. We state them; they are exactly our safety rules.
- Codestral's stop-early on T20 is not a paging failure (the page was present). The framing does not
  explain every failure; the paper says which ones it explains and which it does not.
- The probe (C4) is the riskiest prediction. If it fails, the paper loses the demo, not the theorem.
- Compute: two families is what we can afford. A third family would make C1 much stronger; it depends
  on a free endpoint appearing or on credit.

## 7. Order of work, starting now
1. Phase A1–A3 (theory note). 2. B2 (Belady replay on the trajectories we already have — this alone
produces the first competitive-ratio numbers from existing artifacts, $0). 3. B1+B3. 4. C1 on Codestral.
5. C2–C4. 6. D if budget remains. Each step ends with a file in analysis/ and a SESSION_LOG entry.

## Status 2026-09-15 06:40Z
- Phase A: PAGING_THEORY.md drafted (model, A1-A3, Propositions 1-4, Theorem with proof sketch).
- Phase B: B1 built (C7Chooser: fetch-on-miss window, safe-narrow, loop notice, router rows M2/M4), B2 done
  (paging_replay.py; competitive ratios measured), B3 regression byte-identical with knobs off.
- Phase C: C2 partial (T21 3/3 with controller; T31 loop not ended by any window, broken by notice without
  correctness); C3 done (ratio 2.7-3.0 vs bound 6); C1 partial (T31: k=2 2/3, k=4 3/3); C4 probe not started;
  P3 prose test running. Budget used on the plan ~$2.2 of $2.50.
- Phase D: not started.
- 06:45Z: P3 met (C7 EM = C0 EM at -59% peak, n=8, Codestral weak on prose in all conditions); C4 probe
  falsified (k*_probe = 0: wrong decision point). Live budget for the plan exhausted. Remaining: write-up.
- 07:30Z literature check: the framing in §0 is prior art (Neural Paging 2603.02228, Demand Paging 2603.09023,
  MemGPT). The program's surviving contributions are the certificate (A1), the measured ratio on real agent
  traces, the divergence probe, and the negative result on miss-triggered widening. Title and claims narrowed;
  see paper/NOVELTY_STATEMENT.md and DRAFT_related.md.
