# Where the shredder goes from here (2026-09-10)

## What five identical failures actually proved

Every attempt to run the agent on compact context fails the same way: it re-reads the same
files dozens of times and never writes. Across five configurations we progressively ruled
out each information-based explanation:

| attempt | hypothesis | ruled out by |
|---|---|---|
| k_raw=0 | agent lost the facts | facts were in slots; answers correct when it did finish |
| + visited set | agent forgot what it read | ALREADY_DONE listed every file; still re-read |
| + LAST_ACTION receipt | agent couldn't see its last result | receipt present; still re-read |
| + newest-step extract | agent needed content, not just a receipt | extract present; still re-read |
| + **anchored** extract | extract was dropping the answer line | **answer line present; still re-read** |

Final state of the context when it loops: all 8 facts in slots, all 8 files in
ALREADY_DONE, a receipt of the last action, and the answer line in front of it.
**Nothing is missing. It re-reads anyway.**

## The reframe

**The cost floor is a model-behaviour floor, not an information floor.**

The model was trained on full-context traces. Shown a compact context it does not
recognise as "complete", it falls back to a read-everything habit regardless of what the
context contains. That is why every information-side fix failed: they were treating a
behaviour problem as a memory problem.

This is consistent with the one configuration that works: `window.k >= 1` with a **full
raw** observation — the only format the model has been trained to treat as "I have read
this file."

## Three directions, and which one to take

### A. Move the floor: test a stronger model (DO THIS FIRST)
Everything so far is one model, `Qwen3.6-35B-A3B-FP8`. If the floor is behavioural, a
stronger model may not exhibit it. Free options exist on OpenRouter with tool support:
`nvidia/nemotron-3-ultra-550b-a55b:free` (1M ctx), `thinkingmachines/inkling:free`.
- **One run**: graded+anchored window on T30 with a stronger model.
- **If it finishes in ~25 steps**: the floor is model-dependent, the shredder's headroom is
  real (~2.5x on top of the existing 85%), and it is gated on model capability — a strong,
  honest headline.
- **If it thrashes too**: the floor is fundamental for current models; stop fighting it.
Cheap, decisive, and the only experiment that can tell us whether to keep pushing.

### B. Presentation: make compact context look "complete"
The extract renders as `<extractive keep exit=0 kept=12/166 src_chars=27711>` — a header
that literally announces truncation. Hypothesis: that header triggers the re-read. Test:
render the extract with no truncation signal and see if the loop breaks. One run. Cheap.
Lower prior than A, but it costs almost nothing and would be a striking result.

### C. Lean into where it already wins
C4 is strong on structured tool output (coding, terminal): 85% peak cut, beats the
best no-compaction alternative by 26%. It is harmful on prose, and three recognisers could
not fix that. The method's home is the structured domain. Build **C4-schema** — harvest
facts from tool-protocol schemas (paths, test IDs, error strings, diff hunks) instead of
planted markers — and evaluate on coding traces. That converts the planted-marker
weakness into the method's actual design, and it is where a defensible win lives.

## Recommendation

**A, then B if A fails, then C regardless.** A and B are one run each. C is the paper's
real home and does not depend on winning the floor fight.

Stop running new configurations on Qwen-35B. Five identical failures is the answer.

---

## Direction A — RESOLVED 2026-09-10: a stronger model does not lift the floor

Tested the graded+anchored window on four model families (see SESSION_LOG for artifacts):

| model | size | outcome |
|---|---|---|
| Qwen3.6-35B | 35B | thrash, 265 steps |
| DeepSeek-V4-Flash | — | thrash, 347+ steps |
| Devstral-2 | 123B | thrash, 80 steps, one file read 67 times — **worse than Qwen** |
| Nemotron-3-Ultra | 550B MoE | loop onset visible (q01 x3) at step 11; upstream 502'd on all 5 attempts |

Size does not help. The 550B shows *later* onset, not immunity, and never completed.
**The floor is general across current models. Stop trying to shred below one full raw
observation.** Direction B (presentation) was falsified earlier the same day.

## Direction C — the only open path, and its first test was a null on the wrong task

Structural code-symbol harvest works (binds defs/constants/test names from real source
with zero planted markers) but changed T21's peak by exactly 0, because T21's dumps are
edit-target-pinned and the gate never gets to free them. Direction C needs a task where
many read-only files are consulted before a small edit — dumps that are neither the
newest observation nor an edit target. That task does not exist in the suite yet.

## Direction C — 2026-09-10: it works, and it answers the central attack

On T22 (eight read-only Python modules, one authoritative constant each among decoys,
then one edit), structural harvest of ordinary `CONSTANT = value` lines gives
**−83.1% peak with success held, oracle** — matching T20's magnitude with no planted
markers. The shipped regex policy is ≈ C0 there because it binds nothing on code.

Two mechanism findings came with it: (1) **the channel bound recurred** — 8/8 constants
held, one dropped by the render cap, finalizer wrote a zero; same failure as the N=15
packet cliff, different task, different recogniser; (2) **precision beats recall** —
also binding helper defs dropped the gain to −33% by overflowing the render channel.

Live test launched. Until it lands this is an oracle result with the same transfer risk
that killed the graded window — mitigated by the fact that this arm keeps the recency
window intact.

**Live, 2026-09-10 (Qwen-35B):** consts-only harvest **−47.5% peak / −32% total, correct,
9 steps** vs C0's 8. It transferred — the first arm today that did — because it keeps
the recency window. Live headroom is below the oracle's −83% because the model grepped
instead of reading the bulk; the comparison is matched, the base is just smaller.

**Valid live test, 2026-09-10 (grep off, shell = pytest only, Qwen-35B):** C0 passes in
32 steps; **both compaction arms fail** (82, 89 steps). Consts-only read all eight refs and
held all nine facts before locking into 68 consecutive blocked-shell calls. Nothing was
sketched; the k=8 window is the only truncation. **The marker-free mechanism did not
transfer live on this model.** The oracle −83% stands as a mechanism result only.

New failure mode, trace-backed: **feedback lock-in** — the recency window that is
necessary (k≥1) also hides accumulated negative feedback, so a compacted agent cannot
escape a failing action the full-history agent abandons in four tries. Discriminating
run (k=32) launched.

**Correction, 2026-09-10 (later):** the "first live pass of a compaction arm" at k=32 is
**withdrawn**. `tests/test_target.py` contained the literal gold list; every live arm
read it at step 2, so every live T22 result to that point was tainted. The trace proves
it: that run read only `refs/r01.py` (twelve times) and still wrote the exact answer.
Test made opaque (sha256); oracle −83.1% re-confirmed byte-identical, so it never
depended on the test file. Clean live batch relaunched. Hypotheses (a)/(b) on lock-in
were tested on tainted runs and are reset to open.

**First valid live batch, 2026-09-10 (leak closed, grep off, shell = pytest only):**
the mechanism transferred at the compaction layer — 13 facts harvested live, refs freed,
**peak −79.8% vs shipped C4** on the same reads — and the task then **failed**: zero
`edit_file` calls, 68 consecutive blocked shell attempts.

**Why (trace-backed, not inferred):** only **2 of 8** authoritative constants were held.
The model's reads stopped short of line 177; the harvester bound the decoy constants
that precede it (`_DEBUG` at line 5, `_LEGACY` at 91); the gate certified each dump on
"contributed a fact" and freed six files before their real fact was ever in context.
**Premature free on partial read.** The poison-audit shape with no adversary — ordinary
co-located constants licensed the frees. The oracle escaped only because its scripted
reads reached line 400.

**What this establishes:** "contributed a fact" is too weak a certificate. The gate
needs read-completeness or task-relevance (the schema direction). The −79.8% is real
and *unsafe* — it freed evidence the task still needed. That is the paper's central
sentence — *the field measures what it freed, never whether it corrupted the heap* —
demonstrated on our own method, live, on an untainted run.

**Hypothesis (b) HOLDS — 2026-09-10, untainted:** with the task framing (README, target
placeholder; no answer values) kept in the window, consts-only **passes live: peak −67%,
total −73% vs shipped C4**, same reads, same 14 steps, 8/8 facts held, zero blocked
calls. Framing displacement caused both the shallow reads behind the premature frees and
the lock-in. This is the marker-free mechanism transferring live under a valid
environment. n=1, one model; DeepSeek replicate running.

**Confound resolved, 2026-09-10:** with `read_file` limits logged, both arms read every
ref at 200 lines. The gap is sketch-attributable. **n=2 on Qwen: −67.3%, −63.9% peak,**
consts-only peak stable to 3 tokens across runs. DeepSeek: three transport deaths, then the InferX tenant hit quota (free models blocked too). Second family not obtained today.

## 2026-09-10 (late) — Direction C, step 2: make the certificate honest under partial reads
The DeepSeek trace showed the gate's hole: a 15-line page that contains only decoys gets
"covered" and freed, and the authoritative constant is never seen. Built the fix as an
opt-in gate: bind nothing from a page until the union of pages read for that file covers
1..N, then certify through dump_supports_fact. Oracle: passes where shipped C4 fails
under paging (22,789 vs FAIL at 24,525), +11% over consts-only. See
analysis/FULL_READ_GATE.md. Next when compute returns: (1) T22 consts-only on a second
family; (2) C3_consts_fullread live on Qwen with the same constraints (prediction: Qwen
reads exactly 200 of 922 lines, so the gate frees NOTHING live and peak ≈ shipped; the
gate only pays off for agents that read files to the end — that is the honest trade).

## 2026-09-15 — Model switched to Codestral (user direction); second family established; a harness defect found
- Live model is now codestral-latest (Mistral free plan). Qwen tables stay as recorded; no more Qwen runs.
- T22 on Codestral: consts-only + visited cuts peak 66-67% vs full history, 8/8 pass across prompt v2 and
  its ablation v2a, matching the Qwen gain. The second family exists. (analysis/T22_RESULTS.md, Codestral section)
- Mechanism found on the way: the shared system prompt carried literal examples from other tasks; once
  compaction removed the raw dumps, Codestral parroted them as fake tool output (2/7 completions). Removing
  the examples alone restored 3/3 (v2a). Framing: compaction exposes the model to whatever else is in the
  prompt; prompt hygiene is part of the compaction contract. This is the "framing displacement" mode with
  a concrete, artifact-backed cause and fix.
- Next: rebuild the core table (T20/T21/T30/T31, C0 vs shipped C4) on Codestral under v2 so the paper is
  one model end to end, then the N* horizon sweep on Codestral if budget allows.

## 2026-09-15 (close) — Codestral column complete enough to write; exploration paused for budget
- What holds on Codestral (analysis/CODESTRAL_TABLE.md, all artifact-backed): T22 consts+visited −67% (6/6);
  T30 shipped −84% (3/3); T31 shipped −92% at k_raw=2 (2/3) and −80% at k_raw=4 (3/3); T21 shipped 1/3 at
  k_raw=2, 2/3 at k_raw=4 vs C0 3/3. T20 closed as a model limit.
- The mechanism story for the paper, now on two families: compaction is lossless in the channel (facts held
  every time) but the model's control loop depends on raw observations; the raw window it needs is
  model-specific (Qwen 2, Codestral 4); prompt hygiene and tool-protocol robustness are part of the
  compaction contract because compaction removes the raw text that used to mask those defects.
- Spend: ~$4.5 of the $10 Mistral credit. Remaining budget is reserved for (a) one clean k_raw=4 replicate set
  on T22 if the write-up needs a single operating point across tasks, (b) nothing else until the draft exists.
