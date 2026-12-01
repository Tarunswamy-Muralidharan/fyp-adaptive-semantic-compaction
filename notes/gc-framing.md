# Context compaction as garbage collection

**Use:** thesis framing (Ch. 2 / discussion), not a new experiment.  
**Sources on disk only:** `HANDOFF_FOR_CLAUDE.md`, `PROTOCOL.md`, `notes/related-work.md`, `analysis/COMPARE_PUBLISHED.md`. Numbers below are copied from those files (or from JSONs they name). Do not invent more.

**Thesis sentence**

> Current context compaction is an unsafe collector. It frees objects that are still reachable, and the field measures only how much it freed, never whether it corrupted the heap.

We do **not** claim to invent compaction, and we do **not** claim to beat ACON on AppWorld or official `nq_multi_8`.

---

## 1. Why the GC analogy is load-bearing

A ReAct agent’s context is a heap: every thought, action, and tool observation is an allocated object. The language model is the mutator. The compaction policy `C` is the collector. The next model call is a stop-the-world pause in which the collector may rewrite or drop objects before the mutator resumes.

Classic collectors are judged on **two** invariants, not one:

1. **Space:** how much heap was reclaimed (peak / total tokens).
2. **Safety:** nothing still reachable was freed (the program still computes the same answers).

Published agent compactors report (1) almost exclusively. ACON’s headline is **−26% to −54% peak tokens** with success ≈ no-compression (Kang et al.; AppWorld / OfficeBench / multi-obj QA). AgentDiet reports **−40% to −60% input tokens**, Pass% held (Xiao et al.; SWE-bench). ReSum reports **+~4.5 pp** accuracy vs ReAct, not a peak cut (Wu et al.; GAIA / BrowseComp). Those papers *do* check that success did not collapse on *their* benches. What they do not publish is a reachability story: which objects were live, which roots they hung from, and whether the collector was allowed to free them. The field’s default metric is “how much we freed.”

Our protocol is the other half of the invariant. Success is `verify.py` only. RQ2 labels *which* live object was collected when a compressor fails (goal, error, identifier, plan, completed work, hallucination, collapse). `PROTOCOL.md` pre-registers the full C0–C4 table even if C4 loses. That is the GC stance: a collector that reclaims 62.5% of the heap and then returns the wrong ticket is not a win. It is a use-after-free that the mutator cannot see.

---

## 2. Dictionary: our conditions and control laws as collector operations

| Harness object | GC object |
| --- | --- |
| Tool dump / turn (`Step`) | Allocated heap object |
| Fact token inside a dump (`Qn:value`, seal, path) | Pointer / payload the mutator may still load |
| Protected slots (`SlotStore`) | GC roots |
| Harvest into FACTS | Copy a pointer into a root (or allocate a root-held copy) |
| Sketch / extractive keep / redundant stub | Compact or evacuate the object; leave a forwarding address |
| Last `k` / `k_raw` turns | Nursery / mutator region (do not collect the stack frame in use) |
| Episode success (`verify.py`) | Program still computes the specified result |
| Peak / total tokens | Bytes reclaimed (and collector pause cost, if compressor tokens are counted) |
| RQ2 codebook | Post-mortem of a corrupted heap |

### 2.1 last-k = FIFO eviction

**C1** (`k=8`): keep only the newest frames; drop the rest. No mark phase, no roots, no summary.

This is FIFO cache eviction, not tracing GC. The implicit liveness axiom is “only the last *k* objects are live.” That axiom is false on any task whose answer is the *concatenation* or *set* of identifiers harvested early (T20 seals, T30/T31 eight answers). Oracle isolation after retroactive cover (`HANDOFF_FOR_CLAUDE.md` §8.1; `COMPARE_PUBLISHED.md`):

| Task | C0 peak | C1 | C4 peak | C4 vs C0 | C4 success | C1 |
| --- | --- | --- | --- | --- | --- | --- |
| T20 | 85023 | fail ~45k | **13599** | **−84%** | yes | fail (lost early seals) |
| T30 | 52244 | fail | **10292** | **−80%** | yes | fail |
| T31 | 92065 | fail | **10125** | **−89.0%** | yes | fail |

Critical horizon \(N^*\) (oracle packet-chain sweep, 2026-08-14; `COMPARE_PUBLISHED.md`, `eval/horizon.py`): C1 first fails at **\(N^*=9\)**. C0 and C4 do not fail through **18**. FIFO freed objects that were still reachable from the ticket.

### 2.2 every-N / threshold = lossy compression with no reachability check

**C2** (every `N=6` turns) and **C3** (`T_hist=4096`) run an LLM (or extractive) summary when a clock or a size tripwire fires. C3 is ACON’s **gate**, not ACON-UT/CO. ReSum’s published trigger is window-full. Anthropic’s production note is summarise-and-restart near the window.

This is heap *compression* without a mark phase: when the nursery is full, rewrite old pages into a smaller blob and call the old pages free. There is no test that every live identifier still has a path from a root. ACE (Zhang et al.) already named the diseases — **brevity bias** and **context collapse**. CWL (Semenov & Dorofeev) listed four summary failures (unpredictable loss, destroyed causality, blocking compressor cost, compression hallucination); those four sit in our RQ2 codebook.

On the same oracle isolation, C3 **fails** T20/T30/T31 (lost early seals / answers). \(N^*\) for C3 is **9**, same as last-k. Live C3 can still “succeed” by re-reading everything after the summary wiped memory (T20 seed 1: 2.0M tokens + `late_verify`; T31 live Qwen C3 total **872283**). That is not a cheap, safe collection. It is a mutator that repaired a corrupted heap by reallocating the same objects from disk, and the token meter records the repair.

The field’s headline percentages (ACON **−26% to −54%**, Table 2b **−54.5%** on 8-obj QA) measure reclaimed bytes *on benches where success held*. They do not show that the collector *could not* have freed a reachable object. Our C3 is the ablation that asks that question on a constructed identifier chain, and it fails.

### 2.3 coverage gate = do not collect until dereferenced into a live root

C4 may sketch a bulky `read_file` / `grep` / `list_dir` only if that dump **added a FACT** (or is later linked; §2.5). Unharvested evidence stays raw. `notes/novel-ideas.md`: film is not shredded before a negative exists.

In GC terms: an object is **ineligible for collection** until a pointer to its payload has been copied into a root. Harvest is that copy. The dump is then a *duplicate* of root-held state, not the only copy. This is the opposite of C2/C3, which compress because the heap is *large*, not because the object is *dead*.

Same-path delta is a special case of the same rule: a later `read_file` of the same path+offset supersedes an earlier *uncovered* read. The old object is unreachable from any root that the new read does not also satisfy.

### 2.4 invertibility = do not free still-reachable memory

Before replacing a dump with a sketch or a `<redundant cover>` stub, C4 checks `invertibility_ok`: every fact token still appears in `sketch + slots.render()`. If a token would vanish, the replace is refused (`compactor/extractive.py`, `compactor/policies.py`).

This is the collector’s safety check: **do not free an object that is still reachable**. The “object” here is the *token*, not the dump. The dump may go away only if the token remains reachable from a root (the slot text) or from the forwarding address (the sketch). It is a local, syntactic check — not a dry-run of `verify.py`. `notes/novel-ideas.md` lists full verifier rollback as **future**. Official NQ (no `ANSWER=` field) is exactly the case where this local check is not enough: peak can fall while EM dies (§5).

### 2.5 retroactive cover = late binding / weak references

Wiki pages and T31 clue files often have no `ANSWER=` line at read time. They become safe to sketch only after a later harvest puts `Qn=…` in slots (or slots a `CLUE_FOR` / `NEXT` pointer), **and** `dump_supports_fact` says the old dump is *about* that fact (QUESTION_ID / ANSWER= / CLUE_FOR / packet path). Cross-question rumours do not count. HANDOFF trap: T31 `e01.md` contains `Q2=1969`; a naive substring test **destroys T31**.

Two GC readings, both useful:

- **Late binding.** Coverage is not assigned at allocation. It is bound when a root appears. The dump stays blacklisted-from-collection (white / unmapped) until that bind.
- **Weak vs strong refs.** The slot is a **strong** reference to the fact. The raw dump is a **weak** reference to the same value. Once the strong ref exists, the weak ref may be cleared (sketched). If only the weak ref exists, clearing it is a use-after-free. Rumours are **false pointers** and must not create coverage.

Oracle T31 is the measurement of this law. Pre-retroactive C4: peak **43168**, success yes. After retroactive cover + clue pointers: peak **10125** (**−89.0%** vs C0 **92065**; **43168 → 10125**). T20/T30 peaks unchanged (13599 / 10292): those dumps were already covered at harvest. Isolation: the extra cut is from sketching pointer/evidence dumps *after* the fact is copy-through, not from C1-style recency.

### 2.6 protected slots = GC roots

Copy-through, never summarised: goal, acceptance, rules, ERROR-only IDs, sticky `last_error`, FACTS (`PROTOCOL.md`; harvest rules in HANDOFF §4). Summariser output, when present, is concatenated *after* slots; the slot wins a contradiction.

Roots are the only objects the collector is forbidden to rewrite. Everything else is collectible *only if* it is not the last path to a value the roots name.

Slots-off ablation (oracle, 2026-08-16; `analysis/ablation_slots_off.json`, `analysis/RESULTS.md`): C4 peak almost unchanged; **success dies**.

| Task | C4 slots on | C4 slots off | C0 | C1 |
| --- | --- | --- | --- | --- |
| T20 | pass, peak 13599 | **fail**, peak 13402 | pass 85023 | fail |
| T30 | pass, peak 10292 | **fail**, peak 10151 | pass 52244 | fail |

Recency and masking without roots is still an unsafe collector. The cheap peak is not the contribution; the rooted FACTS are.

---

## 3. Classic GC ideas that could port

Citations are the standard handbook ones (Wilson 1992 survey; Jones, Hosking & Moss, *The Garbage Collection Handbook*; Dijkstra et al. 1978 tri-color; Ungar 1984 generation scavenging; Boehm & Weiser 1988 conservative GC). We are not claiming a new GC theorem. We are asking which *already-solved* collector mechanisms the agent stack is still missing.

### 3.1 Tri-color marking — **partially shipped**

**Classic.** White = not yet visited. Grey = visited, children not scanned. Black = visited, children scanned. The collector never frees a white object that is still pointed to by grey or black. Incremental collectors keep the invariant with a barrier.

**Agent analogue.**

| Color | Context object |
| --- | --- |
| White | Unharvested dump. Must stay raw. |
| Grey | Dump just harvested, or a dump whose `CLUE_FOR` / `NEXT` / `next_packet` pointers have not been followed. Facts are in a worklist; the dump may still be the only copy of a child. |
| Black | Covered **and** sketched (or stubbed). Payload live in slots / remaining unique cover. |

Harvest is mark. Sketch is sweep. Hitting-set (`unique_cover_indices`) is a second mark over *keys*: keep a set of dumps whose fact-sets cover the union; stub the rest. Oracle T20/T30 peak **unchanged** (13599 / 10292) because those scripts harvest disjoint keys; the stub fires when two dumps cover the same FACTS (unit test + live T31 `redundant_cover`).

**Shipped?** A two-color flag (`covered`) plus a per-dump `fact_keys` list. Not a grey worklist that walks an object graph. We do not treat “pointers inside a dump” as first-class edges except for the slotted `CLUE_FOR` / `NEXT` / `p01.md.next` harvest. CWL’s typed, dependency-linked episodes are the published neighbour; we did not ship their graph.

### 3.2 Write barriers — **partially shipped (read/write harvest, not incremental remake)**

**Classic.** The mutator tells the collector about pointer stores (`*old = new`) so incremental / generational collectors stay correct without a full heap scan.

**Agent analogue.** Any write that creates or moves a fact — `write_file` of `Qn=value` notes, a `PROGRESS:` line, a slotted `CLUE_FOR` / `NEXT` — is a pointer store. The barrier should (a) copy the value into a root and (b) record which old dumps now have a strong ref and may be collected.

**Shipped?** Slot harvest on tool output and on notes is a barrier-shaped hook. Retroactive cover then walks existing dumps. **Not shipped:** a barrier that, on every slot mutation, incrementally remakes coverage or recomputes dependent facts. `notes/novel-ideas.md` lists “recompute dependent facts when one slot changes” as future. The agent’s *thoughts* are unbarriered stores: if the model writes a fact only in a chain-of-thought and never in a harvestable slot or file, we do not see the pointer.

### 3.3 Remembered sets — **not shipped as an index; approximated by a full walk**

**Classic.** Generational collectors keep a remembered set (or card table) of old→young pointers so a minor collection need not scan the old generation.

**Agent analogue.** A map `fact → [dumps that support it]`. When `Qn` is slotted, only those dumps become collectible. `dump_supports_fact` is the *filter*; a remembered set would be the *index*.

**Shipped?** Retroactive cover scans every `read_file` / `grep` step on every `after_step`. After linking, `fact_keys` remember the bind, and the hitting-set uses those sets. There is no persistent fact→dump remembered set that avoids the walk, and no card table over “which region of history was dirtied.” Cheap to add; not in the current harness.

### 3.4 Weak vs strong references — **shipped as the coverage / invertibility pair**

**Classic.** A strong ref keeps the referent alive. A weak ref does not; it is cleared when no strong ref remains (Java `WeakReference`, ephemerons for caches keyed by the referent).

**Agent analogue.** Slots / FACTS = strong. Raw dumps = weak. Sketch = clearing the weak ref after the strong ref exists. Soft refs ≈ “clear under `B_strong` pressure only” (second pass: if still over budget, sketch remaining covered dumps except last `k_raw`). Phantom / finalizer refs would be “run `verify.py` before the dump is dropped” — not shipped.

**Shipped?** Yes, as policy: coverage gate + invertibility + retroactive `dump_supports_fact`. Not shipped as a language-level ref type. False pointers (decoy `{{SEAL}}`, `p01=XXXX`, `Frankenstein`, T31 cross-question rumours) are treated as non-edges, which is the weak-ref analogue of “do not resurrect from a rumour.”

### 3.5 Generational collection — **partially shipped (nursery by recency, promotion by coverage not by age)**

**Classic.** Most objects die young (Ungar). Collect the nursery often; promote survivors; collect the old generation rarely.

**Agent analogue.**

| Generation | Context |
| --- | --- |
| Nursery | Last `k_raw` turns (C4 default `k_raw=2`) and AgentDiet’s delay `a=2`: do not mutate the newest steps. |
| Young / covered | Dumps that have been harvested but not yet sketched. |
| Old | Sketched / stubbed dumps. Payload lives in slots. |
| Permanent | Protected slots (immortal roots). |

C1 is a broken generational collector: it drops the old generation *without promotion*. C5 (AgentDiet *timing* stub, `a=2`) is nursery protection plus delayed prune, not their reflection LLM. \(N^*\): C5 first fails at **6** (drops fat dumps that still held unique seals). C4 peak is almost flat (~12.5k–12.8k, ~12.7k in `RESULTS.md`) from \(N=6..18\) while C0 grows **43k → 124k**; at \(N=18\), C4 vs C0 peak **−89.7%**, still succeeding (`COMPARE_PUBLISHED.md`). That is what a collector with promotion to roots is supposed to look like: live data size ≈ number of distinct facts, not ≈ horizon.

**Shipped?** Nursery hold (`k_raw`, C5 `a`) and promotion-by-coverage (harvest / retroactive). **Not shipped:** promotion-by-survival-count, a true old-gen mark of sketches, or a separate major-collection policy beyond “second pass if over `B_strong`.” Coding regression on T21 is the generational failure mode we hit: aggressive masking promoted (sketched) *source the mutator still needed to edit*. Old C4-v1 T21 is the better coding number. Do not harvest code constants just to sketch them.

### 3.6 Conservative GC — **shipped as a refuse-if-unsure policy; official NQ shows the two failure sides**

**Classic.** Boehm–Demers–Weiser: if a word *might* be a pointer, treat it as one; never collect if unsure. Leaks are allowed; use-after-free is not.

**Agent analogue.** If harvest cannot prove a dump’s payload is rooted — no `ANSWER=`, decoy seal, placeholder `XXXX`, title-like junk — **leave the dump**. `dump_supports_fact` is a conservative pointer test: rumours are not pointers. Gentle C4 (`k_raw=8`) is more conservative about *how much* nursery to keep.

**Shipped?** Yes as intent: coverage gate + reject-placeholder harvest + rumour filter. Official ACON `nq_multi_8` (cloned `microsoft/acon` test.jsonl; local Wikipedia extracts; **no** wiki-18 BM25) is the honesty check.

| Setting | C0 EM | C4 EM | Peak cut | JSON |
| --- | --- | --- | --- | --- |
| Qwen aggressive (`k_raw=2`) | 0.208 | **0.000** | −62.5% | `analysis/acon_nq_20260814T125724Z.json` |
| Qwen gentle (`k_raw=8`) | 0.292 | 0.250 | **−8%** | `analysis/acon_nq_20260814T130458Z.json` |
| DeepSeek-V4-Flash + retroactive, 3 items (2026-08-16) | **0.667** | **0.167** | **−22.5%** (12018 → 9318); total **up** 90616 → 168345 | `analysis/acon_nq_20260816T155842Z.json` |

Item 3056 under DeepSeek: C0 **8/8**, C4 **0/8**. Peak cut **22.5% < 54.5%**, and **EM collapsed**. Their published 8-obj QA: **−54.5% peak**, success held, gpt-4.1 + wiki-18, EM ~0.366–0.376. **We have not beaten ACON.** Aggressive peak-without-success is the unsafe collector. Gentle success-without-cut is the conservative leak. Neither is their claim.

NQ-shaped constructed isolation (`eval/nq_shape.py`; `ANSWER=` stripped, gold buried in prose): C0 peak **48778** yes; C1/C3 no ~24k; C4 **6515 (−86.6%)** yes. That is the ACON *shape*, still **not** their `nq_multi_8` + wiki-18 + gpt-4.1 run.

---

## 4. What the literature already compacted, in this vocabulary

| Published rule | Collector reading | Our condition |
| --- | --- | --- |
| Recency / last-k / ReSum “Recent History” | FIFO; no mark | C1 |
| Every-N / window-full / token threshold (ACON, ReSum, Anthropic) | Lossy compress; no reachability | C2, C3 |
| ACON-UT/CO guideline optimizer | Learned *how* to compress, still threshold-gated | **not implemented**; do not claim |
| AgentDiet delay `a=2` | Nursery hold, then prune | C5 timing stub only |
| AgentDiet reflection LLM / waste taxonomy | Classifier for dead objects | **not implemented** |
| Observation masking (SWE-agent / Lindenbauer–JetBrains 2025) | Replace fat objects with a smaller image; masking beat LLM summaries | C4-v2; we do not invent masking |
| SelfCompact / Focus / SWE-MeM compact *tool* | Mutator-invoked collection | Rival; not our IV |
| MemGPT paging | OS swap, not in-window GC | Neighbour; we do not build Letta |
| CWL dependency eviction | Typed graph + deterministic free | Neighbour; not shipped |
| ACE playbook rewrite | Unbounded mutator of roots | Risk paper; slots exist to resist collapse |
| LLMLingua-2 | Token-level lossy compress | Optional C6; ACON and AgentDiet found it weak on traces |

**Delta we may state:** a training-free harness collector that (1) treats protected slots as roots, (2) will not collect a dump until its payload is rooted (coverage + invertibility + retroactive support), (3) chooses when/how hard from remaining budget and progress events, (4) is evaluated under matched episode budgets with a failure taxonomy and an \(N^*\) curve.

**Delta we may not state:** first agent compressor; better than ACON on AppWorld / official NQ; a new GC algorithm; a product memory OS.

---

## 5. What the paper is allowed to claim

One page. If a sentence is not in this list, it does not go in the abstract.

**The claim (from `PROTOCOL.md`, use verbatim in spirit).** A training-free harness policy that **never rewrites protected semantic slots** and chooses **when** and **how hard** to compact from remaining token budget and task-progress events can improve the success–cost trade-off of long-horizon tool agents versus full history, last-k, and fixed-schedule / token-threshold summarisation, **on the student suite we actually ran**, and can be shown to fail in labelled ways when it does fail. We do **not** claim to invent compaction.

**Novelty paragraph (use in every writeup).** Prior work compresses agent context with token-threshold summaries (ACON, ReSum, Anthropic), waste pruning (AgentDiet), or model-invoked compact tools (SelfCompact, Focus, SWE-MeM). We study a **training-free harness policy** that (1) never rewrites protected semantic slots and (2) chooses **when** and **how hard** to compact from remaining budget and task-progress events, evaluated under **matched episode budgets** with a **compaction-failure taxonomy**.

**Framing claim allowed by this note.** Current production-like compactors (last-k, every-N, token-threshold summary) are **unsafe collectors**: they free objects that are still reachable from the task. The field’s headline metric is bytes reclaimed. Our protocol measures heap integrity (`verify.py`, RQ2 labels, \(N^*\)) as well as bytes. That is a *positioning* claim about metrics and control laws, not a claim that we beat Kang et al. on their benches.

**Shipped control laws we may name** (HANDOFF §9; not in ACON as specified): coverage-gated masking; invertibility check on fact tokens before delete; retroactive evidence linking with `dump_supports_fact`; clue / next-packet pointers slotted so bulky pointers can be sketched; unique-cover hitting-set; \(N^*\) curve. Not new: threshold+summary, delay-prune, observation masking.

**Numbers we may cite, with the bench attached.**

- **Oracle isolation** (same script; answer from compacted context only; after retroactive cover): T20 C4 peak **13599** vs C0 **85023 (−84%)**, success yes, C1/C3 fail; T30 **10292** vs **52244 (−80%)**; T31 **10125** vs **92065 (−89.0%)**, was **43168** before retroactive/pointers.
- **\(N^*\)** (`eval/horizon.py`, 2026-08-14): C5 **6**, C1 **9**, C3 **9**, C4 **> 18**, C0 **> 18**. C4 peak ~flat **12.7k**; C0 **43k → 124k**; at \(N=18\), C4 vs C0 **−89.7%**, still succeeding. Thesis sentence for this table: last-k / threshold-summary / delay-prune lose the ticket at 6–9 hops; C4’s peak does not grow with \(N\) and still solves it. **Not:** we beat ACON on AppWorld. The 89.7% is larger than ACON’s **26–54%** range and is on a **constructed identifier chain**.
- **Slots-off** (`analysis/ablation_slots_off.json`): T20 fail peak **13402** vs slots-on pass **13599**; T30 fail **10151** vs pass **10292**. Peak is not the contribution.
- **Constructed 8-obj family vs ACON Table 2b’s −54.5%.** We may say “larger peak cut than their reported 54.5%, on the **same task family**, with matched success,” and we must immediately say **not** their wiki-18 / gpt-4.1 / `nq_multi_8` / AppWorld run. Examples already on disk: older oracle T30 slots+mask **−75.8%** (12656 vs 52262); live Qwen T30 **−72.5%** peak / **−62%** total (13629 vs 49618, two seeds 8/8); sketch-pack T30 **−84% / −77%** (7878 / 47349 vs 49618 / 201802); live Qwen T31 extractive **−86.5% / −84.5%** (12000 / 45709 vs 88909 / 294468); live DeepSeek T30 **−85% / −86%** (7488 / 32218 vs 49241 / 231830); live DeepSeek T31 **−92.5% / −91.9%** (6618 / 43021 vs 88753 / 532508, 8/8). DeepSeek is a **second column**. Do not overwrite Qwen tables.
- **NQ-shape oracle:** C4 **6515 (−86.6%)** vs C0 **48778**, C1/C3 fail. Still constructed.

**Numbers we must cite as failures (pre-registered honesty).**

- Official `nq_multi_8`, 3 items, their `exact_match` / `f1_max`, local wiki extracts, no Search-R1 / wiki-18: Qwen aggressive EM **0.208 → 0.000**, peak **−62.5%** (`analysis/acon_nq_20260814T125724Z.json`); Qwen gentle EM **0.292 → 0.250**, peak **−8%** (`analysis/acon_nq_20260814T130458Z.json`); DeepSeek retroactive mean EM **0.667 → 0.167**, peak **12018 → 9318 (−22.5%)**, total **90616 → 168345** (`analysis/acon_nq_20260816T155842Z.json`). **We did not beat ACON.**
- DeepSeek T20 C4 failed twice (loops `p01.md`/`p02.md`, 3 seals). Model-following, **not** a C4 peak claim. Qwen T20 C4 is the live T20 column.
- T21 live coding **regressed** under aggressive masking. Old C4-v1 T21 is the better coding number.
- T02 live is **not** a compaction result (model greps ERROR in 3 steps). T01/T07 too short for the cost claim.
- T31 sketch-pack live Qwen 8/8 only via `late_verify`; peak **43516**, total **1.38M** (write-loop). `verified_on_write` later killed that loop; that harness stop is **not** a C4 claim.
- C3 live “success” by re-read after wipe (T20 2.0M + `late_verify`; T31 872k) is not a cheap win.

**Baselines we must describe accurately.** C3 = ACON’s **gate**, not ACON-UT/CO. C5 = AgentDiet’s **delay**, not their reflection model. Do not write “we reimplemented ACON-UTCO” or “we beat ACON on AppWorld.” We have **not** run AppWorld, OfficeBench, SWE-bench, GAIA, or BrowseComp.

**Accounting we must keep.** One model snapshot per column; compressor tokens always counted; success = `verify.py`; Qwen tables stay as the locked-snapshot results; InferX `Qwen3.6-35B-A3B-fp8-no-thinking` 404’d on 2026-08-16 and must not be silently replaced by `deepseek-v4-flash`.

**GC ideas we may claim we shipped, and no more.** Roots (slots). Refuse-to-collect until rooted (coverage gate). Do-not-free-if-token-would-vanish (invertibility). Late bind / weak-ref clear (retroactive cover + `dump_supports_fact`). Nursery hold (`k_raw`). Two-color mark + hitting-set on fact keys. **We may not claim** a correct tri-color incremental collector, write-barrier completeness, remembered-set indexing, true generational promotion-by-age, or conservative safety on official NQ.

**Sentence that must not appear.** “We beat ACON.”

## Overnight addendum (2026-08-16/17)

Thesis sentence unchanged:

> Current context compaction is an unsafe collector. It frees objects that are still reachable, and the field measures only how much it freed, never whether it corrupted the heap.

Five classic mechanisms, as agent-context analogues, and what we actually shipped. Handbook citations stay those already named in §3 (Dijkstra et al. 1978; Ungar 1984; Boehm & Weiser 1988; Wilson 1992; Jones, Hosking & Moss). We did not invent a collector.

| Mechanism | Agent-context analogue | Shipped? |
| --- | --- | --- |
| **Tri-color marking** | White = unharvested dump (must stay raw). Grey = just harvested / child pointers (`CLUE_FOR`, `NEXT`, `next_packet`) not yet followed. Black = covered **and** sketched or stubbed; payload live in slots. Harvest is mark; sketch is sweep. | **Partial.** Two-color `covered` flag plus `fact_keys` hitting-set. No grey worklist that walks an object graph. Pointers inside a dump are not first-class edges except the slotted clue / next-packet lines. |
| **Write barrier** | A store that creates or moves a fact (`write_file` of `Qn=value`, `PROGRESS:`, slotted `CLUE_FOR` / `NEXT`) must (a) copy the value into a root and (b) record which old dumps now have a strong ref. | **Partial.** Harvest on tool output and notes is a barrier-shaped hook; retroactive cover then walks existing dumps. **Not** a barrier that incrementally remakes coverage on every slot mutation. Thoughts are unbarriered stores. |
| **Remembered sets** | A map `fact → [dumps that support it]`. When `Qn` is slotted, only those dumps become collectible. `dump_supports_fact` is the filter; a remembered set would be the index. | **Not shipped as an index.** Retroactive cover scans every `read_file` / `grep` on every `after_step`. After linking, `fact_keys` remember the bind. No card table over dirtied history. |
| **Generational collection** | Nursery = last `k_raw` (C4 default 2) and C5 delay `a=2`. Young/covered = harvested but not yet sketched. Old = sketched / stubbed. Permanent = protected slots. | **Partial.** Nursery hold and promotion-**by-coverage**, not by age or survival count. No true old-gen mark of sketches, no separate major-collection policy beyond “second pass if over `B_strong`.” C1 is a broken generational collector: it drops the old generation without promotion. |
| **Conservative GC** | If harvest cannot prove a dump is rooted — no `ANSWER=`, decoy seal, `XXXX`, title-like junk — leave it. Rumours are not pointers. Leaks allowed; use-after-free is not. | **Shipped as refuse-if-unsure.** Official `nq_multi_8` shows both failure sides: aggressive C4 is the unsafe collector (peak −62.5%, EM 0.208 → 0.000); gentle C4 is the conservative leak (EM 0.292 → 0.250, peak −8%). Neither is ACON’s claim. |

**We may name as shipped:** roots (slots); refuse-to-collect until rooted (coverage gate); do-not-free-if-token-would-vanish (invertibility); late bind / weak-ref clear (retroactive cover + `dump_supports_fact`); nursery hold (`k_raw`); two-color mark + hitting-set on fact keys.

**We may not name as shipped:** a correct incremental tri-color collector; write-barrier completeness; remembered-set / card-table indexing; true generational promotion-by-age; conservative safety on official NQ.

Mechanisms still unported (incremental mark-sweep, card tables, SATB barriers, evacuating forwarding, incremental old-gen) are listed in `notes/overnight-gc-ports.md`.

Not a claim that we beat ACON. The thesis sentence is about *safety of the collector and what the field measures*, not about AppWorld or official `nq_multi_8`.
