# Morning report — overnight 2026-08-16/17

Read this first. Every number cites a JSON written last night or (clearly marked) earlier today.

## 1. WHAT RAN

| Thread | Status | Artifact |
| --- | --- | --- |
| STEP 0 tests | 21 passed before edits | — |
| T2 seed 1 post-fix C0/C4 | finished | `horizon_oracle_20260816T170238Z.json` |
| T2 seed 2 post-fix C0/C4 | finished | `horizon_oracle_20260816T170340Z.json` |
| T3 slopes | finished | `horizon_slopes_20260816T170551Z.json` (+ agent `horizon_slopes_overnight.json`) |
| T4 failure modes | finished | `failure_modes_overnight.md` |
| T1 C4N v2 T30/T20/T31 | finished, **fail** | `matrix_oracle_20260816T170758Z.json`, `…171044Z.json`, `…171310Z.json` |
| T1 C4N v3 T30 | finished, **fail** | `matrix_oracle_20260816T171409Z.json` |
| T1 C4N v1 (afternoon, not re-run) | already on disk | `matrix_oracle_20260816T161223Z.json` etc. |
| T5 live C6 T30 | finished, **pass** | `matrix_llm_20260816T171914Z.json` |
| T5 live C6 T31 | **watchdog_tokens** (not a policy label) | `matrix_llm_20260816T172217Z.json` |
| T5 live C6 T20 | **watchdog_tokens** at p06, was following the chain | `matrix_llm_20260816T172608Z.json` |
| T6 T21 | already done afternoon | `matrix_oracle_20260816T162000Z.json` |
| T7 codebook | existing + addendum | `rq2_codebook.json`, `rq2_codebook_overnight_addendum.json` |
| T8 steps | existing + writeup | `step_inflation.json`, `step_inflation_overnight.md` |
| T9 lemma/GC | addenda | `notes/nstar-lemma.md`, `notes/gc-framing.md`, `notes/overnight-gc-ports.md` |
| `horizon_oracle.json` | **restored** to 98-row pre-fix sweep after an accidental overwrite | copy of `horizon_oracle_20260816T162316Z.json` |

## 2. HEADLINE RESULT

**Schema-free harvest does not survive.** Three honest prompts. Coverage gating then sketches the wrong roots. Artifact cluster: `matrix_oracle_20260816T170758Z.json` (v2 T30 1/8) and afternoon v1 files.

Second headline: **C4 peak is not flat.** Slope 27.46 tok/hop vs C0 6774 tok/hop (R² 0.996 / 0.9997). `horizon_slopes_20260816T170551Z.json`. About **247× shallower**. That is why C4 still runs at N=30 where C0 hits the 2e6 cap.

## 3. DID P1 HOLD?

**No.**

| Arm | T20 | T30 | T31 |
| --- | --- | --- | --- |
| C4-regex | pass 13668 `…161142Z.json` | pass 10292 same file | pass 10125 same file |
| C4N v1 | fail last-two seals `…161855Z.json` | fail 2/8 `…161223Z.json` | fail 6/8 `…161535Z.json` |
| C4N v2 | fail `6UQEM3GS` `…171044Z.json` | fail **1/8** `…170758Z.json` | fail 1/8 (questions as answers) `…171310Z.json` |
| C4N v3 | not re-run | fail 3/8 `…171409Z.json` | not re-run |

Stopped after three iterations. Official NQ unchanged: C4 EM 0.167 `acon_nq_20260816T155842Z.json`; C4N EM 0.167 `acon_nq_20260816T163751Z.json`. **Not an ACON beat.**

## 4. CLAIMS THAT CHANGED (dead first)

1. **DEAD:** “C4 peak is ~flat / does not grow with N.” Peaks 13503, 13587, 13771, 13910. Monotonic. `horizon_slopes_20260816T170551Z.json`.
2. **DEAD:** “C4 generalises off planted labels.” P1 collapse.
3. **DEAD as prediction:** A5 was **written after** the N=15 fail (`failure_modes_overnight.md`).
4. **WEAKER:** “C4 N* > 18” is still true **after the renderer fix**, now on seeds 0/1/2 through 30, but only as a post-fix claim. Pre-fix C4 N*=15 is still real (channel bound).
5. **STRONGER:** C4 vs C6 live T30 — retrieval succeeds, C4 is the cheap one (`matrix_llm_20260816T171914Z.json` vs `…141411Z.json`).
6. **UNCHANGED:** We do not beat official NQ / AppWorld. Qwen tables stay.

## 5. NEW NUMBERS

Post-fix C4 seeds 1 and 2: pass N=15/18/24/30 peaks **13503 / 13587 / 13771 / 13910**. C0 N*=24 `cap_exceeded`.  
`horizon_oracle_20260816T170238Z.json`, `horizon_oracle_20260816T170340Z.json`.

N=36 seed 0: C4 **pass peak 14005**; C0 `cap_exceeded` 246015. `horizon_oracle_20260816T172732Z.json`. Harbor list ends at 36.

Slopes through N=30 (`horizon_slopes_20260816T170551Z.json`): C0 **6774.27** tok/hop R² **0.99971**; C4 **27.46** R² **0.99617**; ratio **246.67**.

Including N=36 (`horizon_slopes_20260816T172755Z.json`): C0 **6788.57** R² **0.99987**; C4 **24.41** R² **0.985**; ratio **278**.

Live C6 T30: success, peak **48738**, total **314875**, 19 steps. `matrix_llm_20260816T171914Z.json`.  
Live C6 T31: `watchdog_tokens` total 320005, no `answers.json`. `matrix_llm_20260816T172217Z.json`.

## 6. STILL OPEN

- Live C6 T20 600k arm: **watchdog at p10/12** (`matrix_llm_20260821T055441Z.json`) — unfinished, not a policy fail.
- Horizon seed 1/2 for C1–C3/C5/C6 post-fix (not needed for their N*; they fail at 9 on the pre-fix 98-row file).
- C4N on official NQ with v2/v3 — not run; v1 already collapsed EM.

**Closed 2026-08-21:** Live C6 T31 600k **pass** `matrix_llm_20260821T054826Z.json` peak 46313 total 362164.

## 7. WHAT I WOULD DO NEXT

1. Keep P1 as a **named negative result**. Do not sneak schema back into the extract prompt.
2. Rewrite the peak claim everywhere to **slope, not flat**.
3. Put the three-mode table (`failure_modes_overnight.md`) in the thesis methods.
4. If you want live C6 T31, raise the watchdog **explicitly** as a new arm, or accept that re-read costs ~C0 tokens.
5. Do not claim ACON beat.
