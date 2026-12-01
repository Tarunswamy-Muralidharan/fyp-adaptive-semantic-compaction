# Procedural slots: a measured improvement over the shipped policy

Model column: InferX `Qwen3.6-35B-A3B-FP8`, thinking suppressed
(`chat_template_kwargs.enable_thinking=false`). Named arm `A8_kraw0_visited`
(`k_raw=0, visited_set=true`); `configs/default.yaml` unchanged.

## The chain of reasoning

1. Oracle said dropping the recency window (`k_raw=0`) cut peak 44-58% for free.
2. Live said otherwise: peak **−64%** but total **+262%** and steps **9.5×**
   (`knob_sweep_20260831T090626Z.json`). 225 `read_file` calls for 8 questions.
3. Diagnosis: protected slots carry **declarative facts**; they do not carry the agent's
   own **progress**. `k_raw` was silently doing that second job. The agent had the facts
   and still re-read, because it could not tell it had already read.
4. Fix: record a signature per completed observation — `read_file:q01.md@1` — and render
   it as one `ALREADY_DONE` line. Store the *fact that it happened*, not its content.
5. Pre-registered falsifier: **if steps stay near 237, the diagnosis is wrong.**

## Result (T30 live, one model, one seed)

| arm | success | peak | total | steps | `read_file` calls |
|---|---|---:|---:|---:|---:|
| `k_raw=2` — shipped C4 | yes | 7,895 | 34,394 | 25 | 24 |
| `k_raw=0` | yes | 2,849 | 124,475 | 237 | **225** |
| **`k_raw=0` + visited set** | **yes** | **2,638** | **13,309** | **20** | **10** |

**vs the shipped policy: peak −66.6%, total −61.3%, steps −20%.** Better on all three.
The falsifier did not fire: steps went to 20, not ~237.

Cost of the mechanism: **73 tokens** (oracle peak 4,280 → 4,353), and it is inert under
the oracle by construction — the fixed tool script does not choose actions, so
`A2` and `A8` are identical there. This effect exists **only** live, which is itself the
point: it is invisible to the isolation harness.

## Two bugs found before the result, worth recording

The first two live attempts died on transport errors. Checking the instrument before
spending more revealed the feature was **a no-op**: `visited` populated but the
`ALREADY_DONE` line never reached `render()`, and `as_dict()` did not serialise it. Both
"failed" runs were therefore testing plain `k_raw=0`, not the fix. Fixed at
`harness/slots.py` render + `as_dict`; verified by direct assertion before re-running.

Lesson worth keeping in the write-up: **verify the instrument before spending the
budget.** A transport failure that hides a no-op looks exactly like a negative result.

## What this does and does not show

Shows: procedural state is a *distinct* protected category from declarative facts, and a
73-token summary of it recovers a 9.5× step blow-up. Slots as previously defined were
incomplete.

Does not show: generalisation. **n = 1 task, 1 model, 1 seed.** T31 and T20 pending.
Nothing here bears on official ACON NQ or AppWorld.

Status: named arm only. Promotion to default requires T31 + T20 + a second seed.

---

## GENERALISATION TEST: FAILS ON T31 (2026-09-01)

`knob_sweep_20260901T095513Z.json` (clean run, **not** a transport failure).

| T31 live | success | peak | total | steps |
|---|---|---:|---:|---:|
| `k_raw=2` — shipped C4 | **yes** | 6,755 | 19,632 | 29 |
| `k_raw=0` + visited set | **NO — `max_steps`** | 2,358 | **215,165** | **497** |

497 calls, **all `read_file`**, no `answers.json` written. The result does **not**
generalise. T30 win, T31 loss.

### What actually went wrong (partial diagnosis — not fully resolved)

- `facts` held **only** the 8 hop pointers (`Q1.next:evidence/e01.md` …). **No answers
  were harvested**, despite `evidence/e01.md` containing `ANSWER=Mary Shelley` at line
  100, and despite `_harvest_qa_answers` having a path rule (`[qce](\d{2})\.md`) that
  should map `e01.md → Q1`.
- `visited` held only **9** unique signatures — `questions.md` and the clue files. **No
  `e*.md` entry appears**, so on this run the agent seems never to have successfully read
  an evidence file, while issuing 497 reads.
- Compare T30, which worked: `facts` there held the answers themselves
  (`Q1:Mary Shelley`, `Q2:1969`, …).

So the agent had the pointers, never landed the payload, and with `k_raw=0` retained
nothing from each read. The `ALREADY_DONE` line was rendered and did not stop it —
plausibly because re-reading was the only move available once nothing persisted.

**I have not established why the evidence reads are absent from `visited`.** Options:
the reads failed; the args carry a different path key; or the agent never issued them
despite holding the pointer. The trace does not record tool args, so this cannot be
settled from the existing artifact. **Do not write a mechanism into the paper until it
is.**

### Revised claim

The T30 result stands as measured, and is now explicitly **task-dependent**:

> On a task where the harvester captures the answer payload (T30), replacing the raw
> recency window with a 73-token procedural summary beat the shipped policy on peak
> (−66.6%), total (−61.3%) and steps (−20%). On a two-hop task where the payload was not
> captured (T31), the same configuration failed at the step cap.

The dependency is the same one P1 identified: **everything is bounded by harvest recall.**
Removing the recency window is safe exactly when the harvester captures what the task
needs, and catastrophic when it does not.

**Not promoted.** `configs/default.yaml` keeps `k_raw: 2`, `visited_set` defaults false.

---

## T31: THREE FIXES, THREE FAILURES — and the reason is not memory (2026-09-02)

| T31 live attempt | result | steps | evidence reads | answers harvested |
|---|---|---:|---:|---:|
| `k_raw=2` shipped C4 | **PASS** | 29 | — | — |
| `k_raw=0` + visited set | fail `max_steps` | 497 | **0** | 0 |
| + `LAST_ACTION` receipt | (transport fail at 65) | 65 | **0** | 0 |
| + newest-step extract (400 chars) | fail `max_steps` | 633 | **0** | 0 |

Artifacts: `knob_sweep_20260901T095513Z.json`, `…20260902T001544Z.json`,
`…20260902T003536Z.json`.

In every attempt the agent read `clues/c01..c08` and then **looped those same eight files
79 times**, never once issuing a read against `evidence/e*.md`. All calls exited 0.

### The agent was not missing information

At the point of looping it held, in context:

- `FACTS: Q1.next:evidence/e01.md … Q8.next:evidence/e08.md` — **all eight pointers**
- `ALREADY_DONE: read_file:c01.md … c08.md` — it knew it had read them
- `LAST_ACTION: read_file:c08.md -> Q8.next:evidence/e08.md` — it knew the last read worked
- the newest observation's extract, containing `NEXT=evidence/e08.md` verbatim

It had every fact required to take the next step, was told it had already done the thing
it kept redoing, and still did not follow a single pointer. Adding memory did not help
because **memory was not what was missing.**

### A fourth failure mode: planning collapse

The existing taxonomy is RESOURCE (hit a budget), INFORMATION (the fact was dropped),
CHANNEL (the fact was held but not rendered). This is none of them. Every required fact
was both held **and** rendered.

Proposed fourth mode — **PLANNING COLLAPSE**: below some context floor the agent stops
being able to *act on* information it demonstrably possesses. Compaction can preserve
every task-relevant fact and still destroy competence.

The control rules this out as a task property: the same model, same task, same tools
passes in 29 steps when `k_raw=2`. The only difference is how much raw history it can see.

### Honest limits on this claim

- **n = 1 model, 1 task, 3 configurations.** Could be specific to
  `Qwen3.6-35B-A3B-FP8`, or to how T31's prompt frames the two-hop instruction.
- Not tested: whether a prompt explicitly saying "follow the `.next` pointer in FACTS"
  rescues it. If it does, this is a prompt-sensitivity result, not a context-floor result
  — a much weaker claim. **That test must be run before this mode is written up.**
- T30 vs T31 differ in more than hop count (file layout, harvest coverage), so "two-hop"
  is not established as the trigger.

### Where this leaves the design

`k_raw=0 + visited_set` is a **task-dependent** improvement, not a general one:
beats the shipped policy on all three axes on T30, fails outright on T31.

Nothing promoted. `configs/default.yaml` unchanged: `k_raw: 2`, `visited_set` false,
`last_extract_chars` 0. All three mechanisms remain opt-in named arms.

---

## RETRACTION: "planning collapse" is NOT supported (2026-09-09)

The pre-registered falsifier was: *"if a prompt explicitly saying 'follow the .next
pointer' rescues it, this is prompt sensitivity, not a context floor — a much weaker
claim."*

**It fired.** Arm `A10_hint` adds one sentence to the harness rules slot (not the task
prompt, which stays frozen): *"If FACTS contains an entry like X.next:PATH, your next
action must be to read PATH. Never re-read a file listed in ALREADY_DONE."*

| T31, `k_raw=0` + visited + extract | evidence reads | steps | result |
|---|---:|---:|---|
| without hint (`A9`) | **0** | 633 | fail `max_steps` |
| with hint (`A10`) | **41** | 436 | fail `max_steps` |

Artifact `knob_sweep_20260908T150950Z.json`.

Zero to 41 evidence reads from one sentence of instruction. The agent **can** follow the
pointers under the same tiny context; it simply does not do so by default.

**Therefore the proposed fourth failure mode is withdrawn.** There is no context floor
below which the agent becomes unable to act. Do not write "planning collapse" anywhere.

### The weaker claim that survives

Raw recent history carries **implicit procedural guidance** — seeing the shape of the
last observation tells the agent what kind of move comes next. Protected slots carry the
facts but not that guidance, so under aggressive compaction the behaviour must be made
**explicit** in the prompt. Compaction shifts a burden from context to instruction.

That is a mundane, useful engineering observation. It is not a new failure mode, and it
is one model on one task.

### Still unexplained

Even with the hint the run fails: 436 steps, clues still re-read 70-76 times each despite
`ALREADY_DONE` naming them and the rules forbidding it. Partial compliance only. Not
diagnosed; do not speculate in the write-up.

### Design status unchanged

`k_raw=0 + visited_set` remains **task-dependent**: beats the shipped policy on all three
axes on T30, fails on T31 with or without the hint. Nothing promoted.
`configs/default.yaml` untouched. `pointer_hint` is an opt-in arm, default false.
