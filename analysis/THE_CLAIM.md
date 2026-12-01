# The claim worth making (2026-08-30)

## The observation that changes everything

Three independent groups published in 2026, each finding ONE symptom:

| Paper | What they found dies during compaction |
|---|---|
| Governance Decay [2606.22528](https://arxiv.org/abs/2606.22528) | **safety constraints** (0% → 30%, 59% worst) |
| VISTA [2606.30005](https://arxiv.org/abs/2606.30005) | **evidence bytes** — proves recovery is *necessary* (Fano) |
| Slipstream [2605.08580](https://arxiv.org/pdf/2605.08580) | **plan executability** — validates it post-hoc |
| Our T20/T30/T31 + poison audit | **task identifiers**, and the *recogniser itself* is capturable |

Four groups. Four different things destroyed. **Nobody has named the disease.**

Every one of these papers, and every compaction paper before them, reports the same
kind of number: **how much was freed.** ACON −54.5%. AgentDiet −40–60%. VISTA
22.7→50.7. Not one reports **whether the heap was corrupted, or at what depth.**

That is the gap. It is not a compression gap. It is a **verification** gap.

## The claim

> Context compaction is an unsound collector. Every deployed policy frees objects that
> are still reachable; the field measures only how much it freed. We define a decidable
> soundness precondition on each free, give the first instrument that measures where
> each policy family violates it (the critical horizon \(N^*\)), separate the three ways
> soundness fails, and show the soundness decider is itself an attack surface.

## Why this is not another compression paper

We are not competing with VISTA/ACON on ratio. We are supplying what none of them has:
**a property, an instrument, and a threat model.**

- **Property.** A free is *sound* iff every fact the remaining task requires is, after
  the free, either (a) still rendered in context, or (b) recoverable through a handle
  that resolves, or (c) re-derivable by replaying a deterministic tool call against an
  unchanged workspace. Checked **before** the free.
  - VISTA proves recovery must *exist* (Fano). It does not check, per free, that it does.
  - Slipstream validates **after**, behaviourally, using the agent's planned trajectory.
  - Ours is a **precondition**, decidable from the store. Strictly different. *(Novelty
    NOT yet adversarially verified — see LOSSLESS_LANDSCAPE.md §"low confidence".)*
- **Instrument.** \(N^*\), the depth of first unsound free. Nobody reports it. Our
  measured values: C5 = 6; C1/C2/C3/C6 = 9; C0 = 24 (resource, at a 2e6 cap we chose);
  C4 > 36. Slope 6788.565 vs 24.4085 tok/hop (`horizon_slopes_20260816T172755Z.json`).
- **Threat model.** The decider can be captured. Under 95:1 decoy-to-signal with
  syntactically identical markers, a small-model recogniser bound **32 decoys and 0 real
  seals**; the keyed-join recogniser bound **240 real seals and 0 decoys**
  (`poison_audit_20260830T042046Z.json`). Compaction then converts content injection
  into evidence deletion.

## Why the crowded field HELPS us

Governance Decay is not competition. It is **corroboration from an independent group at
a different layer**: they lose policy, we lose identifiers, VISTA loses bytes, Slipstream
loses plans. Four symptoms, one mechanism. We are the paper that says so and measures it.

Cite them as evidence for the thesis, not as rivals to out-score.

## The three attacks, and the honest answers

1. **"Soundness is Slipstream renamed."** Nearest real threat. Answer: Slipstream is a
   post-hoc behavioural check against a planned trajectory; ours is a per-free
   precondition decidable from the store without running the agent. Must be written
   carefully, and must cite them prominently.
2. **"You never ran ACON/VISTA/Governance Decay."** True, and unfixable. We measure
   *reimplemented policy families* (last-k, threshold-summary, delay-prune, retrieval,
   coverage-gating), not those systems. State it in the abstract, not the appendix.
3. **"Your recogniser only works on planted markers."** Partly true, and it is now a
   *feature of the argument*: C4's recogniser is a k=1 keyed join
   (`harness/slots.py:129-141`), and the poison audit is the measurement of what happens
   when the recogniser is weaker. The paper's own negative result is the evidence.

## What this is, honestly

A strong empirical + framework contribution: **first breaking-depth instrument, first
soundness precondition, first demonstrated capture of a compaction decider.**

It is **not** a win over ACON on AppWorld, and no amount of work in the remaining time
makes it one. Anyone who needs that headline should stop reading here.

## Load-bearing next steps, in order

1. Read VISTA, Governance Decay, Slipstream properly. Rewrite §2. **Nothing else matters
   until this is done** — §2 is currently stale enough to fail on its own.
2. Reposition §3 as the soundness property; demote the mechanism.
3. Promote \(N^*\) to the centrepiece (§6 becomes §5).
4. Poison audit becomes the threat-model section, with its unverified-novelty caveat.
5. Get the security novelty search actually run.
