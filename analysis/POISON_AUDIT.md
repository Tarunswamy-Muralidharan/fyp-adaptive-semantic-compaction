# Root-set capture: what each recogniser actually bound

Offline re-analysis. **No model calls.** Script: `eval/poison_audit.py`.
Artifact: `analysis/poison_audit_20260830T042046Z.json`.
Reproduce: `python -m eval.poison_audit`

> `poison_audit_20260830T042014Z.json` is an EARLIER run of the same script whose token
> regex excluded the digit `1`, dropping seal `1ZNA` and understating C4 chain coverage
> as 0.917. It is kept (nothing in analysis/ is deleted) but **superseded**. Cite
> `…042046Z.json`.

## The setup (frozen corpus, not built for this audit)

`tasks/T20_packet_chain/make_packets.py` gives every packet **one** authentic seal
wrapped `{{SEAL}}`, buried around line 150, and **95 decoy marks wrapped identically**
`{{TOKEN}}`. Authentic and decoy are **syntactically indistinguishable**; only the
surrounding sentence differs ("night clerk pressed X into the wet wax" vs "Relay from
Y logged spare mark X on crate 4020"). Per-packet decoy:signal ratio is **95:1**.

## Result

| T20 | runs | authentic seals bound | decoy tokens bound | poison rate | chain coverage |
|---|---:|---:|---:|---:|---:|
| **C4** (schema-aware regex) | 24 | **240** | **0** | **0.000** | 1.000 on every successful run |
| **C4N** (schema-free LLM harvest) | 2 | **0** | **32** | **1.000** | **0.000** |

C4N's protected-slot root set was **entirely decoy**. Not degraded — inverted. It bound
`p02-crate-4020-mark:J5V7`, `p10-crate-4180-mark:KCAS` and so on, and **not one** of the
twelve real seals.

The QA tasks fail the same way, differently: the extractor bound the *query* instead of
the *evidence*.

| T30 / T31 | runs | questions bound as facts | cross-bound answers | wrong answers |
|---|---:|---:|---:|---:|
| C4 | 27 | **0** | 0 | 0 |
| C4N | 5 | **28** | 1 | 1 |

The cross-bound case is `ANSWER:Amazon` filed under Q1 — *Amazon* is the gold answer to
**Q6** (longest river in South America); Q1's gold is *Mary Shelley*.

## Why this matters

The coverage gate is not defective here. It is **working exactly as specified**: a dump
that has yielded a durable fact may be freed. The failure is upstream — an adversary who
controls text inside a tool observation controls what the collector believes is a fact,
and the collector then faithfully destroys the true evidence. **Compaction converts
content injection into evidence deletion.**

Published prompt-injection work watches the agent's *actions*. This is an injection whose
target is the *memory system*, and whose effect is silent: the agent never sees a
malicious instruction, it simply stops having the record.

## What this does NOT establish

1. **The decoys were distractors, not an attack.** They were in the corpus to stop
   grep-and-guess. We did not design an adversary. The claim is that an *incidental*
   distractor was sufficient to achieve total capture — arguably stronger, but it is not
   a designed-attack experiment and must not be written as one.
2. **n is small.** Two C4N runs on T20, five on QA, one harvest model (DeepSeek), three
   frozen prompts. No retuning (deliberate — see `notes/overnight-p1-boundary.md`).
3. **C4's 0.000 is not a defence.** The regex is immune because it greps *our own planted
   format*. That is the paper's central limitation, not a strength. C4 is unpoisoned here
   only because it is not doing semantic recognition at all.
4. **This does not rescue official ACON NQ.** EM stays 0.167
   (`acon_nq_20260816T155842Z.json`, `acon_nq_20260816T163751Z.json`).
5. `_decoy()` has period 32 in its index, so decoy tokens repeat across packets. Generator
   artifact; irrelevant to the capture result but stated for completeness.

## Defensible phrasing

> Under a 95:1 decoy-to-signal ratio with syntactically identical markers, a small-model
> fact recogniser bound 32 decoy tokens and zero authentic seals across two runs, while a
> schema-aware recogniser bound 240 authentic seals and zero decoys across 24 runs. Because
> the coverage gate frees observations once they are believed covered, recogniser capture
> is sufficient to delete the evidence the task depends on.

## Two further caveats added after adversarial review (2026-08-30)

6. **NOVELTY IS UNVERIFIED.** The scout assigned to search the security literature
   (memory poisoning, indirect injection via tool output, AgentPoison/MINJA-class work)
   was **blocked by a safety classifier and returned nothing**. No external novelty
   check on "compaction converts injection into evidence deletion" has been done. Treat
   it as an observation about our system, **not** as a claim of priority, until that
   search is actually run.
7. **C4's immunity is a keyed join, not brace-matching** (`harness/slots.py:129-141`):
   the seal must co-occur with the observation's own `harbor=` key, which is what
   filters the "Relay from {other harbor}" decoys. This is a k=1 local join — the key
   comes from the same observation, not from a prior protected slot. State it that way.
