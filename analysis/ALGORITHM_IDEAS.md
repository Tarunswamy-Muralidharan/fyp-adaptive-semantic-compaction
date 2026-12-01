# Build memo — which borrowed algorithm to actually implement

Written 2026-08-31. Every number marked **MEASURED TONIGHT** was produced in this session
against this repo with the oracle backend and the frozen tool scripts. **Zero model calls.**
Numbers marked *claimed* are self-reported by a design proposal and are **not** independently
confirmed; several are contradicted below.

Prototype scripts used tonight live in the scratchpad, not the repo:
`C:/Users/tmswa/AppData/Local/Temp/claude/C--Users-tmswa-Downloads/1fc522c9-f996-45a5-9cee-930e19098377/scratchpad/`
(`g3_probe.py`, `g3_poison.py`, `toolshape.py`, `guard.py`, `resid_check.py`).
They monkeypatch `compactor/policies.py`; **no repo file was edited.**

---

## 1. BUILD THIS FIRST

**Give the coverage gate a third rung: when `_sketch_eligible` returns False for a bulky
dump, do not leave it raw — replace it with its Drain-style shape residual, and ship it with
`k_raw: 0`. MEASURED TONIGHT: T20 peak 13668 → 1138 (12.0x), success unchanged, on five
tasks, zero model calls.**

Full 2×2, all rows `success=True, reason=verified`, oracle backend, identical fixed tool
script per task:

| task | C4 as shipped | +G3 residual (`k_raw=2`) | `k_raw=0` alone | **+G3 and `k_raw=0`** |
|---|---:|---:|---:|---:|
| T20 packet chain | 13668 | 10715 | 7656 | **1138** |
| T30 eight-obj QA | 10292 | 10234 | 4280 | **852** |
| T31 two-hop QA | 10125 | 9439 | 4420 | **1042** |
| T21 pipeline blast | 7347 | 7347 | 2597 | **2597** |
| T02 log needle | 16139 | 12356 | 16156 | **1978** |

Totals fall harder than peaks: T20 181951 → 18884, T02 150950 → 24045.

Read the T02 row before anything else. `k_raw=0` **alone makes T02 slightly worse**
(16139 → 16156). The entire T02 win is G3. That is the cleanest evidence in this memo that
the two effects are not interchangeable and that **G3, not `k_raw`, is the one that
generalises.**

Why this is the right target, and why the brief's premise needs correcting:
`_sketch_eligible` (`compactor/policies.py:446-452`) returns False for any uncovered
non-region path, so a bulky dump that never yields a fact can never be compacted, and
`build_messages` (`policies.py:650-668`) keeps every *uncompacted* step in its last-k window.
Such dumps are **pinned raw for the whole episode.** Measured through the real
`harness/tools.py` dispatch path:

- T20 `grep` over `decoy/` (step 5) = **3982 tok**, uncovered, pinned
- T20 `read_file decoy/aa_flood.txt` = **2707 tok**, uncovered, pinned
- sum **6689 tok = 87.4% of the `k_raw=0` peak of 7656**, and **49% of C4's shipped 13668**

The remaining 6007 is one raw packet held by `k_raw`, plus ~970 of system/task/slots.
So C4's peak is roughly half `k_raw` and half pinned-uncovered — **not** "dominated by the
two raw dumps" as the brief states. Both halves have to go, which is why R3 (1138) is far
better than either R1 (10715) or R2 (7656) alone.

---

## 2. SURVIVORS

Be blunt about the scoreboard: **three designs were put through adversarial attack and all
three were killed** (`survives: false`). What follows are the *salvages* the attacks left
standing, plus what I measured tonight. Nothing here is a design that survived intact.

### 2.1 C4+G3 — a third rung for the coverage gate

**Borrowed:** Drain fixed-depth log parsing with pre-keying variable masking, He, Zhu, Zheng
& Lyu, ICWS 2017 — https://jiemingzhu.github.io/pub/pjhe_icws2017.pdf ; production fork
https://github.com/logpai/Drain3 . Trailing-run RLE is bzip2 stage 1 —
https://en.wikipedia.org/wiki/Burrows%E2%80%93Wheeler_transform

**Provenance:** this is the `tightestVersion` salvage the adversarial reviewer left after
killing "C8-Residual Ladder". The MDL/Kolmogorov framing was killed with it. Do not
reinstate it (§4).

**The implementable rule.** For a bulky dump that fails `_sketch_eligible`:

1. Strip the `NNN|` prefix `harness/tools.py:201` adds; keep the number as a column.
2. RLE-collapse any run of ≥8 identical characters (catches `make_packets.py:_pad`'s
   `notes=` + `z`*k).
3. Shape-key each body line: `{{[A-Z0-9]{4}}}` → `{{T}}`, then `\b[A-Z][a-z]+` → `W`,
   then `\d+` → `#`, then `[a-z]{2,}` → `a`. **Digit-masking before keying is Drain's stated
   requirement, not an optional detail.**
4. Class count == 1 → emit the line **verbatim, with its original line number.**
   Class count > 1 → emit one exemplar prefixed `[xN same-shape, 1 shown]`.
5. **Emit the observation header (`packets/p07.md lines 1-191 of 191`) unchanged** —
   `eval/oracle_agent.py:231-235` keys its packet re-derivation on exactly that string.
6. Guard: if `estimate_tokens(residual) >= 0.9 * estimate_tokens(raw)`, keep raw.
7. Set `step.residualised = True` and **do NOT set `step.compacted`** — `compacted` is what
   `build_messages` filters on, so leaving it False is precisely what keeps the residual in
   the prompt.

**Predicted effect:** none needed, it is measured (table in §1). Per-dump ratios, MEASURED
TONIGHT through real tool dispatch:

| dump | raw tok | residual tok | ratio |
|---|---:|---:|---:|
| `packets/p01.md` (limit 200) | 6007 | 206 | 29.2x |
| `packets/p07.md` | 6007 | 206 | 29.2x |
| `decoy/aa_flood.txt` (limit 60) | 2707 | 61 | 44.4x |
| `grep {{...}} decoy/` (cap 80) | 3982 | 110 | 36.2x |
| `logs/service.log` (limit 200) | 6007 | 228 | 26.3x |

The evidence survives verbatim. p01's residual contains
`104|Northpoint night clerk pressed {{7K2Q}} into the wet wax on the crate lid.`
and p07's contains `{{4YCB}}`. Stronger check, MEASURED TONIGHT: feeding the residuals of
all 12 packets — **with no slot block at all** — to `_seals_from_context` recovers 12/12
packets and reconstructs the 48-char ticket, **exact match to `gold.txt`**, at 2472 tokens.

**How to falsify.**
- Guard-fire frequency per task must be reported, not hidden. MEASURED TONIGHT over each
  script's bulky dumps: T20 16 ok / 0 fired; T02 4 ok / 0 fired; **T21 4 ok / 2 fired**
  (the two are Python source files — unstructured text is exactly where this degrades to a
  no-op). If any task shows guard fires above ~50%, the rung is not earning its place there.
- The precondition is *"every gold-evidence line is a shape-hapax within its own dump."*
  Write `eval/hapax_audit.py` to check it per task and publish PASS/FAIL. It is checkable
  offline and it is a better contribution than the ratio.
- Kill shot for the whole idea: build a packet whose authentic line uses a decoy wording
  (one-line edit to `make_packets.py:_authentic_line`, generated into a throwaway tree so
  frozen gold is untouched). The seal joins a 46-member class, is collapsed to an exemplar,
  and the run must FAIL. That is the honest failure mode and it belongs in limitations.
- The `0.9` guard must be shown to actually fire. It did on T21. Good.

**Build steps against this repo.**
1. New `compactor/residual.py`, ~35 lines, no deps: `_rle`, `_shape`, `residualise(raw)`.
2. `compactor/policies.py`: add `residualised: bool = False` to the `Step` dataclass
   (next to `compacted` / `covered` / `raw_backup`, around line 106-109).
3. Add `C4Adaptive._apply_residual(self, step, state)`: bail on
   `_is_protected_edit_path`, on `step.compacted`, on `len(tool_output) <= self.theta`;
   set `raw_backup ||= tool_output`; compute the residual; run
   `invertibility_ok(residual + "\n" + state.slots.render(), step.fact_keys or [])`;
   assign and set `residualised`. **Order the protected-path guard first** — that is what
   keeps T21 safe, and my measurement (T21 7347 → 7347, 2597 → 2597, no change, still PASS)
   confirms the guard holds.
4. In `_mask_observations` (`policies.py:583-602`), replace the bare
   `if not self._sketch_eligible(step, state): continue` with
   `if not self._sketch_eligible(step, state): self._apply_residual(step, state); continue`.
   That single line is the whole behavioural change. Covered dumps keep C4's existing
   free-and-drop path, untouched.
5. Gate behind config: add `residual_uncovered: false` to the `adaptive:` block of
   `configs/default.yaml`, read at `policies.py:156` next to `k_raw`, register as a new
   named arm (`C4R`) in `make_policy` (`policies.py:762`). **Freeze rule: new named arm,
   do not edit C4's shipped defaults.**
6. Extend `eval/knob_sweep.py` with arms R0/R1/R2/R3 exactly as in §1. **R2 (`k_raw=0`
   alone) is non-negotiable** — without that control every number is confounded, which is
   the defect that killed the submitted design.

**Effect on poisoning vulnerability: ZERO. Measured, not argued.** I patched
`SlotStore._harvest_packet_seals` to bind the first brace token in each dump (always a
decoy — this reproduces the recorded 32-decoys/0-seals failure) and re-ran:

| arm | poisoned peak | poisoned result |
|---|---:|---|
| C4 as shipped | 6926 | **FAIL** |
| C4+G3, `k_raw=0` | 914 | **FAIL** |

Retaining readable evidence buys nothing here, and I traced why:
`eval/oracle_agent.py:220-230` reads `FACTS_CONCAT` and `pNN.md:SEAL` out of
`PROTECTED_SLOTS` **first**, using `found.setdefault`. A poisoned slot value therefore wins
over correct retained evidence. **`PROTECTED_SLOTS` is a poisoning amplifier under the
current finalizer.** Ship G3 as a cost result, never as a safety result.

### 2.2 `k_raw: 0` — already measured, already caveated

Not a borrowed algorithm; a knob. `analysis/KNOB_SWEEP.md` and my table agree exactly
(T20 7656, T30 4280, T31 4420). Two things to keep saying out loud:

- `k_raw=1` gives 13676 vs 13668 — **noise**. This is not a continuous knob, because
  `build_messages` windows on *uncompacted* steps; only `0` vs `>0` matters. Any design
  that treats `k_raw` as a dial to sweep is wrong about the code.
- **Oracle only.** Under a fixed script the agent does not need to see what just happened.
  Under a live model the newest observation is what it reads to choose the next tool call.
  The live provider is out of quota, so the defensible claim is *"under matched-tool-script
  isolation"* and nothing broader.

### 2.3 The `.next` over-linking bug — land it separately, tonight

`compactor/extractive.py:157`:

```python
if key.lower().endswith(".next"):
    return val in blob or val in path
```

A bare substring test. `_retroactive_cover` (`policies.py:458-485`) therefore links **every**
dump containing the string `p03.md` to the fact `p02.md.next:p03.md`, and
`_collapse_redundant_cover` (`policies.py:553`) then replaces those dumps with a header-less
`<redundant cover of ...>` stub that `_seals_from_context` cannot parse. Under a poisoned
recogniser the `.next` facts are the *only* survivors, so this fires hard and destroys half
the evidence.

Fix: require the dump's path to be one of the two packets, or the blob to contain
`next_packet=<val>`. One commit, one test in `tests/`, independent of everything above.
Do not bundle it with a policy change.

### 2.4 Salvage: "protected facts must be citable" — UNMEASURED, and honest about it

The adversarial reviewer's salvage (B) after killing the rarity-witness filter. Rule: a fact
may be **rendered** in `PROTECTED_SLOTS` only if the verbatim line that produced it is also
retained, and it is rendered as *value + witness line + source path* —
`p01.md:ADMF <- "Relay from Redhook logged spare mark {{ADMF}}..."`. No rarity prior, no
normalizer dependence, fails safe: if you cannot keep the line, drop the **claim**, not the
evidence. Cost is bounded and reportable: ~1 line of ~176 chars per fact, ≈45 tok × ~23
facts ≈ 1k tokens.

Requires a real change first: `harness/slots.py:129-141` already finds the winning line and
throws the index away. Record it (`step.fact_origin: dict[str,int]`).

**Do not claim this as a poisoning defence.** Under the current regex finalizer it is
provably worthless — the finalizer never reads the witness. Its only possible value is to a
live LLM reader that can notice the harbor mismatch, and we cannot test that. Claim it as
*"protected facts must be citable"*, a hygiene property.

---

## 3. UNTESTED — **UNVERIFIED**, not recommendations

Six of the nine designs were never adversarially attacked. Their reported numbers are
self-reported. Where I could check them tonight I say so. **None of these should be built
before §1 ships.**

- **C7-Rederive (GreedyDual-Size cost classes).** GDS, Cao & Irani USITS 1997 —
  https://www.usenix.org/legacy/publications/library/proceedings/usits97/full_papers/cao/cao_html/node8.html
  ; FaasCache cold-start cost — https://afuerst.github.io/assets/FaasCache.pdf .
  UNVERIFIED. Its *decomposition* is right and I confirmed it independently (the two pinned
  uncovered dumps really are 6689 tok). But it proposes to **evict** those 6689 tokens where
  G3 **residualises** them to 171 and keeps them readable — strictly worse and strictly less
  safe, targeting the identical bytes. Its own claimed poisoned result is FAIL. Superseded;
  do not build.
- **Atypicality budget B replacing `k_raw`.** Host-Madsen/Sabeti/Walton, Entropy 2019 —
  https://pmc.ncbi.nlm.nih.gov/articles/PMC7514700/ ; Khuller-Moss-Naor budgeted max
  coverage, IPL 1999 — https://dl.acm.org/doi/10.1016/S0020-0190(99)00031-9 . UNVERIFIED.
  The one genuinely interesting untested claim in the set is its critical budget B* ≈ 100
  tok/dump below which a poisoned slot can no longer be overruled. **My measurement makes
  that claim doubtful**: retained evidence never overrules the slot block at all under the
  regex finalizer, so a B* should not exist. Anyone building this must first show the
  finalizer consulting retained evidence.
- **Byte-exact template codec (CLP + FOR/DELTA columns).** CLP —
  https://www.uber.com/kw/en/blog/reducing-logging-cost-by-two-orders-of-magnitude-using-clp/
  , https://github.com/y-scope/clp ; FOR/DELTA —
  https://lemire.me/blog/2012/02/08/effective-compression-using-frame-of-reference-and-delta-coding/
  . UNVERIFIED. Honest ratio ~3.2x on tool output (the 15.5x in the mined notes was measured
  on the bare file with padding folded away — **do not publish 15.5x**). At 3.2x it is ~9x
  worse than G3's measured 29x on the same dumps. Its only real selling point is a provable
  round-trip. Worth ~1 day *only* as a lossless rung in a written ladder, after §1 ships.
- **Verifying + constructive traces (Build Systems à la Carte / RDD lineage).**
  https://www.microsoft.com/en-us/research/wp-content/uploads/2018/03/build-systems-final.pdf
  ; https://people.csail.mit.edu/matei/papers/2012/nsdi_spark.pdf . UNVERIFIED, and the
  design's own author reports the hash half as a **negative result** (zero change on all
  three tasks, because the only repeated observations are same-`(path, offset)` reads that
  `_delta_same_path` already catches). Genuinely true and worth one paragraph:
  `Step.raw_backup` is assigned at `policies.py:504, 522-523, 541-542, 728-729` and
  **nothing in the repo ever reads it.** Half the lineage design is already built and dead.
- **Exponential-histogram fidelity ladder (DGIM l-canonical invariant, SODA 2002).**
  UNVERIFIED. Its scaling argument (peak growing ~log N instead of linearly) is the most
  interesting untested prediction here, and it is the *only* one that addresses what happens
  at N=60+ packets. Its own author reports it is **worse under poisoning** than the flat
  ladder. Build only if a horizon sweep to N=72 becomes a paper section.
- **Live-variable dead-fact elimination + witness refcounts.** Classical backward dataflow;
  Weiser — https://www.cse.msu.edu/~cse870/Public/Homework/SS2003/HW5/p439-weiser.pdf .
  UNVERIFIED, and the design concedes the peak effect is <1% (`PROTECTED_SLOTS` is ~393 tok
  of 13668). Half A (replace the boolean `Step.covered` with a refcount over open
  obligations) is the structurally correct fix for §2.3's failure mode and is worth ~half a
  day *after* the one-line `.next` fix. Falsifier the author supplies and you should honour:
  log every step where `covered==True` but the refcount gate refuses; if that count is zero
  across all seven tasks, the mechanism has no referent and should be cut.

---

## 4. BROKEN ANALOGIES — state the failed precondition, stop re-proposing

### Killed designs

**Kolmogorov structure function / algorithmic minimal sufficient statistic** (the MDL framing
of the residual idea). Vereshchagin & Vitanyi —
https://homepages.cwi.nl/~paulv/papers/structure.pdf
*Failed precondition:* in the two-part code the MODEL carries the meaningful information and
the RESIDUAL is **by definition** the incompressible, meaningless part. The design relabels
hapax lines as "residual" and keeps them *because* they matter — the exact inversion of the
theory. The structure function gives zero reason to prefer the real seal over a decoy; both
are uniform draws from the same 32-symbol alphabet. Also fails sufficiency: emitting one
exemplar and discarding 45 parameter tuples is not a sufficient statistic and carries no loss
bound. **Delete the Kolmogorov citation from the paper.** An examiner who knows the field
reads "the residual carries the answer" as a category error. The technique still works; the
justification does not.

**Drain, as a *discarding* transform.** *Failed precondition (D2):* Drain's output is
`(template_id, parameter_list)` per line — it **separates** template from parameters, it does
not delete them. G3 keeps the template and drops the parameter table. Cite Drain for the
masking-before-keying discipline and the fixed-depth clustering, and say plainly that we
discard what Drain retains. For any task whose answer is a parameter inside a *repeated*
template, this is fatal — which is exactly what the hapax-precondition audit is for.

**Sequitur rule utility as a salience criterion.** Nevill-Manning & Witten, JAIR 1997 —
https://jair.org/index.php/jair/article/view/10192
*Failed preconditions:* (a) Sequitur is **lossless**; (b) rule utility is a **codelength**
criterion — a once-seen sequence is not worth reifying as a rule — and says nothing about
importance. The design inverts the semantics (rare → important) and drops the guarantee.
Nothing operative is borrowed but the word "utility".

**Why-provenance / provenance semirings as a trust signal.** Green, Karvounarakis & Tannen,
PODS 2007 — https://www.cis.upenn.edu/~plclub/propr/greg-slides.pdf
*Failed preconditions:* (a) queries must be **monotone**; the rarity predicate is non-monotone
over source statistics. (b) A witness is a **sufficiency certificate** — provenance answers
"why is this tuple here", it explicitly does **not** establish that the tuple is **true**.
(c) The repo never computes a witness at all: `dump_supports_fact`
(`compactor/extractive.py:122`) is a **containment test**, so a fact is linked to any dump
whose blob contains its value. A design that cites witness sets and then tests the wrong dump
is not doing provenance.

**Rarity as a trust signal — the security polarity is backwards.** In the agent-memory
literature, structural outliers are the **attack** signature (MemAudit structural anomaly
detection, https://arxiv.org/html/2605.23723 ; "From Untrusted Input to Trusted Memory",
https://arxiv.org/pdf/2606.04329 ). An injected instruction inside a templated dump is by
construction a unique-shaped line, so "singleton ⇒ admissible" is a **promotion mechanism for
the attacker's payload.** Closest prior art inverts it: "When Not to Write Memory: Governing
False Promotion from Correlated Agent Traces", https://arxiv.org/pdf/2607.02579 . Also note
the slot is occupied: write-path admission gating already exists (ConsistencyGate
https://arxiv.org/html/2607.22962v1 ; SAGE https://arxiv.org/pdf/2605.30711 ), and
Drain-templates-plus-verbatim-rare-lines for LLM context windows is **shipped software** —
https://github.com/logpare/logpare . G3 is engineering, not novelty; write it up that way.

**The normalizer is the whole result, and it contains task vocabulary.** MEASURED TONIGHT on
`packets/p01.md`: with `{{[A-Z0-9]{4}}}` masking → 9 classes, 6 singletons, ratio 36.4x, and
the only brace-token singleton is the true seal. **Without** that masking (naive digit-mask
key) → 71 classes, **39 singletons**, ratio collapses to 2.6x, and decoy `Relay from Cobalt
... {{P8W6}}` lines become singletons. The discriminating power lives entirely in a masker
that erases the answer's own token shape. **"No task vocabulary" is false** — the task
knowledge moved from `harness/slots.py` into the normalizer. Report the normalizer as a
first-class, ablated parameter or the claim is dishonest.

**ORBS / Belady as an "achievable floor".** Binkley, Gold & Harman FSE 2014 —
http://www.cs.loyola.edu/~binkley/papers/fse14.pdf ; ancestor is ddmin, Zeller &
Hildebrandt 2002. *Failed precondition (P1):* ORBS's only operator is **delete source lines**;
its search space is sub-multisets of the original. C4 does not select, it **rewrites**.
MEASURED TONIGHT: `FACTS_CONCAT (12 seals): <gold>` is 73 chars / **19 est-tokens** and passes
`_seals_from_context` with an exact ticket match; the per-key form `pNN.md:SEAL ...` is 143
chars / 36 tokens and also matches. Both are strings that appear in **no** tool output. A
"floor" that a shipped policy undercuts by ~36x is not a floor, and `peak / ORBS_min` is a
ratio against the optimum of a different game — it can go below 1.0. See §5 for what to
report instead. *Also failed (P2):* the observer is a regex, not an agent — `FINALIZERS["T31"]`
is `_act_t30` and needs only `QUESTION_ID` + `ANSWER=`, both of which live in `evidence/`, so
ddmin deletes the entire first hop of the two-hop task. *Also failed (P3):* one statement per
line — 57% of every load-bearing T20 line is `notes=zzz` padding that line-granularity
deletion cannot touch, so the "floor" moves ~2.7x on an arbitrary granularity knob.
*Belady specifically:* MIN assumes uniform size and uniform cost; ours are 160:1 and
0-to-∞. Nothing in the proposal computes anything Belady-like.

### Standing dead ends — do not re-propose

- **LRU / LRU-K / 2Q / ARC / LIRS / CLOCK-Pro / TinyLFU.** *Failed precondition:* they key on
  a **request stream with re-references**. The whole history is re-sent every step, so the
  model reads 100% of resident content on 100% of turns. LRU-K's backward K-distance is
  identically 1 for everything; ARC's ghost-list adaptation never fires because nothing is
  ever re-requested. They degenerate to FIFO-by-insertion — which is exactly `k_raw`.
- **Competitive ratios (Landlord, Sleator-Tarjan).** k is **cache capacity in size units**,
  so at a ~13k-token budget the guarantee is ~13000-competitive, i.e. vacuous. Worse,
  competitive analysis charges a finite cost per miss; our dominant miss is task failure
  under a frozen `verify.py`, an unbounded ratio. Cite for provenance of the update rule;
  never as a result.
- **Facility-location / exemplar submodular summarisation.** Would **delete the answer**:
  once any decoy is chosen as an exemplar, the seal's marginal gain collapses to ~0.
  Diminishing returns is precisely the property that kills you on a 95:1 near-duplicate
  corpus.
- **Maximum coverage as the top-level objective.** `verify.py` is an **AND** over required
  facts, so you must sit at coverage = 1; a 1−1/e guarantee on a quantity that is worthless
  at 0.63 is not a guarantee. Also: on T20 the per-dump fact sets are pairwise **disjoint**
  (each packet is read once), so the coverage function is modular, curvature is 0, greedy is
  exact, and `unique_cover_indices` returns every index — **the hitting-set dedupe is inert
  on the flagship task.** Quote H_d with d measured (d=2, H_2=1.5), never ln n.
- **Count-Min / Space-Saving as a fact store.** Cannot enumerate — you need the key to query
  a frequency — and both preserve **heavy hitters**, which here are the 95 decoy lines while
  the signal is a frequency-1 singleton. They would preserve exactly the adversary's decoys.
- **Surprisal / perplexity / NCD pruning as the recogniser.** Decoys are drawn from the same
  distribution as the seal, so `C(seal|prefix) == C(decoy|prefix)` to within noise. This is
  not a tuning failure, it is how the corpus was built, and it is why C3 (45761 FAIL) and C6
  (45187 FAIL) burn 3x C4's tokens and still miss.
- **ε-approximations / ε-nets.** The seal occupies 1 line of 191, density 0.0052; any
  ε > 0.0052 may drop it and still satisfy the guarantee. The right object is an ε-net with
  ε < 1/n, whose size bound degenerates to Ω(n). **The geometric sampling theory yields no
  sublinear guarantee for needle retrieval.**
- **INDEX lower bound.** One-way communication complexity says any policy that compresses
  *before* seeing the query and must answer an arbitrary lookup needs Ω(n) bits. Every
  sublinear policy that works here is exploiting advance knowledge of the query key (C4's
  keyed join reads `harbor=` from the header first) or corpus redundancy (G3). State this;
  it converts "C4 might be overfitted" from an accusation into a theorem about what any
  policy must do.
- **Wyner-Ziv against the model's weights; Slepian-Wolf syndrome coding; fountain/Raptor
  codes; BWT/PPM/arithmetic coding; FM-index / wavelet trees.** All fail hard constraint 5:
  the output is not text the model can read, or the decoder needs logprobs we cannot buy.
  Base64 of high-entropy bytes also tokenises *worse* than the plaintext it replaced.
- **IFDS/IDE, Weiser's control-dependence layer, sparse evaluation graphs.** The oracle runs
  a **fixed straight-line script**: every node has one successor, `ND(b)` is empty everywhere,
  the outer fixpoint collapses to plain reaching definitions. No procedures, no call/return
  edges, nothing to summarise.
- **Streaming submodular maximisation (SieveStreaming).** `Step.raw_backup` retains every
  observation in process memory; the binding constraint is **prompt** tokens, not algorithm
  memory. The shredder is a sequence of *offline* instances re-solvable each turn in
  microseconds. Adopting a sieve would voluntarily accept a ½ ceiling for nothing.
- **Critical slicing / leave-one-dump-out ablation.** Two dumps may each be individually
  removable while their joint removal loses the fact. Any one-at-a-time ablation is
  confounded.
- **Union of per-question minimal contexts for T30's 8 objectives.** Hall: a slice correct on
  a set of inputs is **not** the union of per-input slices. Use one simultaneous criterion
  over all 8 golds, never 8 runs.

---

## 5. THE OFFLINE OPTIMUM — report the gap, not a ratio

The ORBS proposal was killed as a floor (§4) but a real, cheap, publishable quantity survives
inside it, and **nobody in the agent-compaction literature reports it.**

**What to compute.** Two numbers per task, both offline, both zero API calls:

- **R_sel** — the deletion-minimal observer-preserving residue. ddmin over the flattened C0
  answering-turn context (reverse pass, moving window δ=3, outer rounds to fixpoint, then a
  δ=5 confirmation pass). Call it **1-minimal, never minimal.** Honest name: *an upper bound
  on the selection-optimal context.* **It is not a bound on any generation policy.**
- **R_gen** — the token count of the answer-bearing fields of `SlotStore.render()`.
  **MEASURED TONIGHT for T20: 19 est-tokens** (`FACTS_CONCAT (12 seals): <gold>`, 73 chars),
  and I verified `_seals_from_context` returns an exact ticket match on that string alone.

**The number worth reporting is the SELECTION/GENERATION GAP, `R_sel / R_gen`.** Using the
proposal's own ORBS figure (T20 R_sel = 36 lines / ~681-699 tok, *claimed*, unverified) against
my measured R_gen = 19, the T20 gap is ≈ **36x**. The sentence the dissertation wants is:

> On this corpus, keyed rewriting beats the best possible *keeping* by ~36x. `k_raw` is
> therefore not a compression knob; it is a recogniser-insurance premium.

That is an in-repo instantiation of the Selection-vs-Generation separation in
"Context Compaction Theory", https://arxiv.org/html/2608.01326v1 (Theorem 3). Cite Zeller &
Hildebrandt 2002 for ddmin; cite ORBS
(https://dl.acm.org/doi/10.1145/2635868.2635893) as the line-granularity instance, not as
the source algorithm.

**Do not add a `peak / R_sel` column to the matrix artifact.** If it exists someone will
quote it, and it is a ratio against the optimum of a different game.

**Two things this instrument buys that nothing else does.**
1. Run the minimisation **twice** — once with an omniscient observer, once restricted to
   bindings the k=1 keyed join at `harness/slots.py:129-141` could actually have produced.
   **That delta is the recogniser-reliability bound as a number**, which converts the
   project's headline caveat from an anecdote into a measured quantity.
2. Report `R_sel(T31) == R_sel(T30)` as a **negative finding about the finalizer**, not as a
   bound: `FINALIZERS["T31"] = _act_t30` needs only `QUESTION_ID` + `ANSWER=`, and no
   `clues/cNN.md` file contains `ANSWER=`, so the observer is **blind to hop 1** and cannot
   distinguish a two-hop task from a one-hop one.

Deliverable: `eval/residue_bound.py` (~70 lines) + `eval/generation_floor.py` (~25 lines),
one table, two sentences, half a day. Refactor `_act_t30` into a pure `extract_t30(blob)`
first — if you re-implement the extractor instead, the bound silently stops measuring the
path that is actually scored. Budget **minutes**, not the *claimed* 15.5 s: the `.*?` +
lookahead in `_seals_from_context` gets re-scanned ~10⁴ times over a 340KB blob.

---

## 6. HONEST CEILING

**None of this beats ACON on official `nq_multi_8` or on AppWorld.** Everything in §1 is
measured on five synthetic, hand-authored tasks under **oracle isolation with a fixed tool
script**, scored by a **regex finalizer**, on a corpus whose generator writes the answer on a
syntactically unique line (`make_packets.py:_authentic_line` draws from a 12-wording list;
`make_corpus.py` writes one *unpadded* `ANSWER=` line; `make_log.py` writes one hand-written
`ERROR/POST/status=500` line). G3 is, mechanically, a detector for **which branch of the
generator wrote this line.** It is not a semantic criterion, and it is not evidence about
`nq_multi_8`. Our own `analysis/acon_nq_*.json` runs are the reference point for that claim,
not these peaks.

**The live caveat is not a footnote.** Under the oracle the agent does not choose its next
action, so it never needs to see the most recent observation. `k_raw=0` removes exactly that,
and half the §1 win comes from it. The live provider is out of quota; we cannot test it. The
honest claim is *"under matched-tool-script isolation"*, and any step-count regression in a
future live run is a real cost the oracle cannot see.

**Aggressive shredding increases recogniser-capture risk, and I measured the price.** Under a
poisoned recogniser (first-brace-token binding, 0 real seals — reproducing the recorded
32-decoys failure) C4 as shipped **FAILS** at 6926 and C4+G3 at `k_raw=0` **FAILS** at 914.
The failure is not incidental: `eval/oracle_agent.py:220-230` reads `FACTS_CONCAT` and
`pNN.md:SEAL` out of `PROTECTED_SLOTS` first via `found.setdefault`, so **a poisoned slot
beats correct retained evidence every time.** Retention is not insurance under this finalizer.
The only structural answers are (a) filtering what enters the slot block — and the rarity
filter proposed for that job has its **security polarity backwards** (§4) — or (b) a refcount
gate so a decoy bind cannot zero the count on the right dump (§3, untested).

So the defensible dissertation claim is narrow, and should be stated narrowly:

> C4's coverage gate is binary — raw or freed — and has no move for a bulky dump that never
> yields a fact. On T20/T30/T31/T02 those dumps are 79–87% of the compacted peak. Adding a
> third rung cuts peak 3–12x with success unchanged under matched-tool-script isolation. It
> holds only where every gold-evidence line is a shape-hapax within its own dump, a
> precondition we check offline and report per task, and it provides **no** defence against a
> captured recogniser.
