# A modest lemma for the critical horizon \(N^*\)

This is a proved-style statement under explicit assumptions, not a theorem
about arbitrary agents or about AppWorld / official NQ. The intended object
is the constructed packet-chain family (T20) and an oracle that answers only
from the compacted context.

## Setting

A **packet-chain** of length \(N\) is a sequence of observations
\(o_1,\dots,o_N\) in which hop-fact \(f_i\) (the authentic seal of packet
\(i\)) occurs in \(o_i\) and is required for success. Success means
reconstructing the ordered tuple \((f_1,\dots,f_N)\) from the **compacted**
message list that policy \(C\) presents at the end of the episode.

The oracle does not consult hidden gold. If \(f_i\) is not a substring of
that compacted list (including any protected-slot rendering), reconstruction
fails.

**Definition.** \(N^*(C)\) is the smallest chain length in a declared
sweep at which this reconstruction fails under \(C\). We write
\(N^*(C)=+\infty\) on the family when no such finite length exists
(ignoring a separate episode token cap).

Write \(k\) for the last-\(k\) window in *steps* (config `window.k`,
default 8). The T20 script has a constant non-packet prefix and occasional
decoy reads, so one step is not always one hop.

## Assumptions

**A1 (unique hops).** Each authentic \(f_i\) occurs in the chain
observation \(o_i\). Decoy dumps do not contain authentic \(f_i\).

**A2 (tail capacity).** A last-\(k\) view contains at most \(k\)
observations and therefore at most \(k\) hop-facts, unless some tail dump
repeats an earlier \(f_i\).

**A3 (lossy summary).** A threshold / every-\(N\) policy retires a prefix
into a summary \(F\). We call \(F\) *identifier-lossy* when there exist
hop-facts that occur in the retired text but not as a substring of \(F\).
The oracle extractive fallback (first 8 + last 12 non-empty lines, then
2500 characters) is identifier-lossy for T20 packets: the authentic seal
sits in the middle of a bulky file.

**A4 (coverage gate).** C4 may replace a dump by a sketch only if the dump
is covered (it contributed a harvested fact, or a later harvest links it
via `dump_supports_fact`) **and** `invertibility_ok` holds on
sketch + slots. Uncovered dumps stay raw. Retroactive cover does not treat
a cross-question rumour as support.

**A5 (copy-through slots).** A harvested fact is available at finalize if
and only if it appears in the *rendered* protected-slot block or in a
message that is still in the window. A renderer that truncates the fact
list is not fully copy-through.

## Lemma (three bounds)

Let \(C_{\mathrm{k}}\) be last-\(k\) with no summary and no slots.
Let \(C_{\mathrm{F}}\) be threshold or every-\(N\) summary with
identifier-lossy \(F\) and a tail of at most \(k\) steps.
Let \(C_{\mathrm{cov}}\) be coverage-gated sketching with invertibility
and rendered slots (C4).

**1. Last-\(k\).** Under A1–A2,
\[
  N^*(C_{\mathrm{k}}) \;\le\; k + r,
\]
where \(r\) is the number of earlier hop-facts that still happen to occur
inside the final \(k\)-step tail. If no tail dump repeats an earlier seal,
\(N^*(C_{\mathrm{k}})\le k\). In packet units the bound is often strictly
smaller than \(k\), because the tail may contain decoy or listing steps
that hold no hop-fact.

*Proof.* At finalize the compacted context is exactly the last \(k\)
steps. The recoverable hop-set is a subset of the hop-facts that appear
as substrings of those \(k\) outputs. If \(N\) exceeds the size of that
set, some \(f_i\) is missing and reconstruction fails. \(\square\)

**2. Threshold-summary.** Under A1 and A3, \(N^*(C_{\mathrm{F}})\) is
bounded by summary fidelity, not by \(N\). Let \(N_0\) be the smallest
horizon at which (i) at least one hop-observation is retired, (ii) \(F\)
does not contain that hop-fact, and (iii) the fact is no longer in the
tail. Then \(N^*(C_{\mathrm{F}})\le N_0\). Mid-file identifiers (T20
seals) are the typical loss: \(F\) keeps headers and a tail, not the
harbor-matched `{{SEAL}}` line. A lossless \(F\) would push the bound
out; the extractive fallback used here is not lossless.

*Proof.* After the first retire of an \(o_j\) whose \(f_j\) is absent
from both \(F\) and the tail, \(f_j\) is absent from the compacted
context, so reconstruction fails at that horizon. \(\square\)

**3. Coverage-gating.** Under A1, A4, A5:

- *(Sufficiency.)* If every hop-fact is harvested, the slot renderer
  emits every harvested hop-fact, and invertibility refuses any sketch
  that would drop a listed fact token, then every \(f_i\) is a substring
  of (rendered slots \(\cup\) remaining raw tail) at finalize.
  Hence reconstruction succeeds for every \(N\), i.e.
  \(N^*(C_{\mathrm{cov}})=+\infty\) on this family, up to the episode
  token cap (a different failure mode).

- *(Necessity of harvest + invertibility for unbounded \(N^*\) at
  non-growing peak.)* Suppose some \(f_j\) is never harvestable.
  Then either \(o_j\) stays raw (coverage gate), so peak tokens grow
  with \(N\) and a finite episode cap is eventually hit, or a policy
  that sketched \(o_j\) anyway would drop \(f_j\) (invertibility does
  not protect a fact that was never listed) and \(N^*\) is finite.
  C0 shows the converse IFF is false if peak may grow: full history
  also has unbounded \(N^*\) until the token cap, without harvest.

Therefore, on this family:

> \(N^*\) is unbounded **and** peak need not grow with \(N\)
> if and only if every chain fact is harvestable, invertibility is
> checked before delete, and slots are fully copy-through.

If the renderer truncates the fact list (A5 fails), \(N^*\) becomes
finite and is bounded by (facts still printed) + (hop-facts still in
the tail window). That is the same shape as the last-\(k\) bound, with
the printed slot list playing the role of an extra tail.

## What this is not

- Not a claim about live LLM following, official `nq_multi_8`, AppWorld,
  or ACON-UT/CO.
- Not a claim that C4 “beats ACON.”
- The IFF is only for the constructed chain under A1–A5. Schema-free
  harvest (no planted `{{SEAL}}` / `ANSWER=`) is a different assumption
  and is allowed to make \(N^*(C_{\mathrm{cov}})\) finite.

## Empirical check

Source: `analysis/horizon_oracle.json` (stamped
`analysis/horizon_oracle_20260816T162316Z.json`; seed 0 from
`analysis/horizon_oracle_20260816T162004Z.json`, seed 1 from
`analysis/horizon_oracle_20260816T162225Z.json`). Tables:
`analysis/horizon_peak_vs_n.md`. Oracle only. Both seeds.

| C | \(N^*\) | fail reason | last success |
| --- | --- | --- | --- |
| C5 delay-stub | 6 | verify_failed | none in sweep |
| C1 last-k | 9 | verify_failed | 6 |
| C2 every-N extractive summary | 9 | verify_failed | 6 |
| C3 threshold extractive summary | 9 | verify_failed | 6 |
| C6 externalise + disk reminder | 9 | verify_failed | 6 |
| C4 coverage-gated sketches | **15** | verify_failed | 12 |
| C0 full history | 24 | **cap_exceeded** | 18 |

C4 **did break**. It is not unbounded on the current implementation.

Seed 0, N=15, C4 (`horizon_oracle.json`): all 15 hop-facts were
harvested into `slots.facts` (including `p13.md:ACEK`, `p14.md:BHR4`,
`p15.md:CN4M`), but the written ticket was
`7K2Q9R4M3H8PL6VN2WQX8TDM4YCBP9KF5JHR1ZNA6UQEM3GSCN4M`
(first 12 seals + last raw packet). Missing p13 and p14. That matches
lemma 3 when **A5 fails**: `slots.render()` prints `facts[:24]`;
next-packet pointers occupy half of that budget, so only twelve
`pNN.md:SEAL` lines appear; sketched dumps are not in the last-\(k\)
raw tail. Harvest and invertibility held; the renderer did not
copy every slotted hop-fact.

Seed 1, N=15, C4: same shape, different extra seals
(`…M3GSBHR4CN4MDTF6` gold; ticket `…M3GSDTF6`). Extra seals after
the frozen 12 vary with seed; \(N^*\) does not.

C0 at N=24/30 failed the 2e6 episode cap (`total_tokens` 2672391 and
3990754), not identifier loss. C4 peak stayed almost flat (13147 at
N=6 → 13745 at N=30) while failing from N=15. Flat peak without
unbounded \(N^*\) is exactly the A5-failure case of the lemma.

C6 is last-\(k\) plus a “re-read the disk” reminder. The oracle
finalizer does not issue extra `read_file` calls, so this oracle \(N^*\)
does **not** measure live retrieval. Do not read it as “C6 loses to C4
on AppWorld.”

This is a constructed identifier chain, not official NQ / AppWorld.

## Overnight addendum (2026-08-16/17)

The three bounds above stay. They are restated here so this addendum can
be cited without rewriting the lemma.

1. **Last-\(k\).** Under A1–A2, \(N^*(C_{\mathrm{k}})\le k+r\). If the
   tail holds no earlier seal, \(N^*(C_{\mathrm{k}})\le k\).
2. **Threshold-summary.** Under A1 and A3, \(N^*(C_{\mathrm{F}})\le N_0\),
   where \(N_0\) is the first horizon at which a hop is retired, \(F\)
   drops that hop-fact, and the fact is no longer in the tail.
3. **Coverage-gating IFF.** Under A1, A4, A5: \(N^*\) is unbounded **and**
   peak need not grow with \(N\) if and only if every chain fact is
   harvestable, invertibility is checked before delete, and slots are
   fully copy-through (harvest + render + invertibility). If A5 fails,
   \(N^*\) is finite and has the last-\(k\) shape, with the printed slot
   list playing the role of an extra tail.

### A5 chronology — post-hoc diagnosis, not a prediction

A5 was **not** shown to exist before the N=15 fail. Call it a **post-hoc
diagnosis**.

Evidence that this is diagnosis, not prediction:

- The pre-fail lemma sketch in `NEXT_SESSION_PROMPT.md` (P3) stated only
  “coverage-gating has unbounded \(N^*\) iff every fact on the chain is
  harvestable.” It did **not** name renderability.
- No earlier on-disk draft of this note states A5 without already citing
  the N=15 ticket. The A5 sentence names the exact failure the ticket
  exhibited: a renderer that truncates the fact list.
- `analysis/horizon_READ_ME.md` already calls A5 a diagnosis. The
  overnight prompt (T4) asked whether A5 was written before the fail; it
  was not.

What *was* predicted: harvest + invertibility. What was added after
seeing N=15: copy-through *render* (A5). The IFF in lemma 3 is still the
right statement; A5 is the missing conjunct discovered from the fail,
not a conjunct we committed to and then confirmed.

### Pre-fix vs post-fix C4 (do not collapse)

These are two artifacts. Do not write one \(N^*\) for both.

**Pre-fix (channel bound).** Cite
`analysis/horizon_oracle_20260816T162316Z.json` (merged; seeds 0 and 1)
and `analysis/horizon_READ_ME.md`. C4 **\(N^*=15\)**, `verify_failed`,
last success 12. All 15 hop-facts were in `slots.facts`;
`slots.render()` printed `facts[:24]`; `.next` pointers occupied half
that budget; the ticket was first-12 + last raw packet (seed 0:
`…M3GSCN4M`, missing p13/p14). Harvest and invertibility held. This is
a **channel** failure (could not render what it had), not a coverage-gate
failure and not a resource cap.

**Post-fix (pass through 30, seed 0).** Cite
`analysis/horizon_oracle_20260816T162358Z.json` only (8 rows, C0/C4,
seed 0). After rendering every `pNN.md:SEAL` and emitting
`FACTS_CONCAT`:

| N | C0 | C4 |
| --- | --- | --- |
| 15 | pass, peak 102923 | **pass, peak 13503** |
| 18 | pass, peak 123754 | **pass, peak 13587** |
| 24 | **fail** `cap_exceeded`, peak 165417, total 2672391 | **pass, peak 13771** |
| 30 | **fail** `cap_exceeded`, peak 204352, total 3990754 | **pass, peak 13910** |

Post-fix C4 has **no fail in this sweep through N=30**. That is **not**
a proof that \(N^*(C_4)=+\infty\). It is “no finite \(N^*\) observed on
this seed, this family, this cap.” Peak grew 13503 → 13910 from N=15 to
N=30 (shallow, not “flat”). C0’s fail at 24 is a **resource** bound
relative to `max_tokens_episode=2e6`, a knob we chose.

**Baselines stay on the pre-fix sweep** (C1/C2/C3/C5/C6 were not
re-run in 162358): C5 \(N^*=6\), C1/C2/C3/C6 \(N^*=9\)
(`verify_failed`) — **information** bounds.

### What this addendum does not claim

- Not “C4 is unbounded.”
- Not “we beat ACON” on AppWorld, official `nq_multi_8`, or anywhere
  else. This family is a constructed identifier chain.
- Not that A5 was a pre-registered assumption. It is a post-hoc
  diagnosis of a renderer bug.
