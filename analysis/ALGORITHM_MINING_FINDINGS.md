# Algorithm mining: 0 survivors, 3 real findings (2026-08-31)

Workflow `w7w129oxd`: 7 unrelated algorithm territories mined, 9 designs, **3 attacked,
0 survived**. Two attackers died on API transport errors, so two designs
(GreedyDual-Size re-derive; atypicality budget) are **UNTESTED, not cleared**.

The reviewers ran code against this repo. Their by-products are worth more than the
designs they killed. Everything below I re-verified myself.

---

## 1. TASK VALIDITY THREAT (verified — this is the serious one)

Claim: our answers are findable **with no task vocabulary at all**, because the
generators write them from a different code branch.

Verified on `packets/p01.md` (191 lines):

| normaliser | classes | singleton lines | brace-lines that are singletons | gold `7K2Q` singleton? |
|---|---:|---:|---:|---|
| mask digits only | 104 | 101 (52.9%) | **96 of 96** | yes |
| mask `{{TOKEN}}` + collapse `z`-padding | **29** | 6 (3.1%) | **1 of 96** | **yes — and it is the gold seal** |

Under the second normaliser the authentic seal is the **only** structurally unique
brace-line in the file. No `{{SEAL}}`, no `harbor=`, no `ANSWER=` needed.

Cause is in the generators: `make_packets.py` writes 45+90+50 lines in loops and **one**
line via `_authentic_line()` from a 12-wording list. `make_corpus.py` (T30) writes padded
loop lines and one **unpadded** `ANSWER=` line. `make_log.py` (T02) writes 3500 loop
lines and one hand-written ERROR line.

**This is a sharper version of the planted-marker attack.** It is not "you grepped your
own label" — it is "your generator marks the answer *structurally*, so any outlier
detector wins." It must be disclosed in Limitations, and it partly explains why C4 looks
strong here and collapses on official NQ, where nothing marks the answer.

## 2. A LOSSLESS WIN, BUILT AND VERIFIED (`eval/template_codec.py`)

Borrowed from grammar-based compression (Sequitur/Re-Pair) and log parsing (Drain):
templated tool output is a small template set plus a parameter table. Round-trip is
**verified byte-identical, not asserted** — 28/28 files.

| corpus | real tokens (cl100k) | encoded | saving |
|---|---:|---:|---:|
| T20 packets (12) | 147,410 | 119,024 | **19.3%** |
| T30 corpus (8) | 47,187 | 14,005 | **70.3%** |
| T31 evidence (8) | 36,565 | 8,807 | **75.9%** |
| **all 28** | **231,162** | **141,836** | **38.6%** |

This is **orthogonal** to the coverage gate: the gate decides what to *drop*, this
reduces the cost of what we *keep*. Nothing is discarded, so it cannot lose a fact.

Caveats: (a) it works because the corpus is templated — real logs are too (that is why
Drain exists) but source code and prose are not; (b) **untested whether an LLM can read
the encoded form** — no live compute. Do not deploy it in a live arm until that is shown.

## 3. THE REPO MEASURES TOKENS AS `chars // 4` (`harness/tokens.py:estimate_tokens`)

Measured against a real tokenizer (tiktoken cl100k_base):

| format | tokens/char | chars/4 error |
|---|---:|---:|
| raw packet (what C0 keeps) | 0.368 | **−32.1%** |
| FACTS slot block (what C4 keeps) | 0.534 | **−52.9%** |
| sketch tag (what C4 substitutes) | 0.365 | −31.5% |
| plain English prose | 0.222 | +12.4% |

Two consequences, one bad and one reassuring:

- **Absolute figures are understated ~30%.** `peak=13668` is an *estimate*, not tokens.
  Label every absolute number "estimated tokens (chars/4)".
- **Ratio claims survive.** Raw packets and sketch tags have nearly identical tok/char
  (0.368 vs 0.365), so the bias cancels in a C0-vs-C4 comparison: 99.7% estimated vs
  **99.6% real** on a matched 12-packet comparison. The −84% / −91% headlines hold.
- **Exception: the template codec.** chars/4 said 63.2%; real is **38.6%**. Any
  transformation that changes character composition must be measured with a real
  tokenizer.

## 4. Security polarity, from the reviewer (worth heeding)

In the agent-memory-poisoning literature, **structural outliers are the attack
signature**. Any design that treats "the odd line out" as the trustworthy one is a
promotion mechanism for an injected payload. Our T20 poisoning result survives only
because that particular decoy sat on a high-support line. Do not build rarity-as-trust,
and do not overstate the poison audit as a general defence result.

## 5. Killed, with the failing precondition (do not re-propose)

- **Rarity/min-support admission filter** — discriminative power lives entirely in an
  unstated normaliser that must erase the exact lexical shape of the protected token.
  "No task vocabulary" is false; the task knowledge just moves into the masker.
- **ORBS-style offline optimum** — ORBS's only operator is *delete lines*, so its search
  space is sub-multisets of the input. C4 does not select, it **rewrites**
  (`FACTS_CONCAT` is a string appearing in no tool output). A deletion-only optimum
  cannot bound a rewriting policy.

## Status

`eval/template_codec.py` is new and standalone; it is **not** wired into any policy and
`configs/default.yaml` is untouched. No task, gold, or verify.py was modified.

---

## 6. THE CODEC FAILS THE ONLY TEST THAT MATTERS (measured 2026-08-31)

`eval/decode_probe.py`, artifact `analysis/decode_probe_20260831T084240Z.json`.
Model `nvidia/nemotron-3.5-lightning:free` via OpenRouter, temperature 0, matched
question-for-question on the T30 corpus.

| arm | correct | mean prompt tokens |
|---|---:|---:|
| raw document | **2/3** | 6,209 |
| template-encoded (+ format explainer) | **0/3** | **2,310 (−63%)** |

The saving is real. The comprehension is not.

Failure mode is diagnostic, not marginal. The model emits the template holes verbatim
(`Q<>`, ``T7: `Distractor mention of Q<>` ``, ``T20: Empty template `=` ``) and
cross-contaminates between questions — on `q01` (gold *Mary Shelley*) it answered
*Alexander Fleming*, which is `q04`'s gold. It is not decoding; it is pattern-matching
over the template table.

**Conclusion: lossless on disk is not lossless in context.** A byte-exact round trip
proves the encoding is reversible *by a decoder that runs the algorithm*. The LLM is not
that decoder. Do not present the 38.6% token saving as usable compression.

n = 3 per arm (free-tier request budget). Raw itself scored 2/3, so the raw arm is not a
clean ceiling either. But the qualitative failure — unfilled `<>` holes appearing in the
answer — does not need a large n to interpret.

### Where the codec might still belong

Not in the prompt. In the **archive**. VISTA-style systems ([2606.30005](https://arxiv.org/abs/2606.30005))
keep bulky blocks out of context behind a handle and recover exact bytes on demand. A
lossless codec is well suited to that store — it shrinks what is parked, and the model
never has to read the encoded form, only the expanded one. That is a storage-cost claim,
not a context-cost claim, and it is much weaker. Say so if we use it at all.
