# Three failure modes (overnight)

These are three different phenomena. Do not collapse them into one \(N^*\) column.

Oracle T20 packet-chain only. No live LLM. Do not edit `tasks/`, `verify.py`, gold, or `configs/default.yaml`.

## Taxonomy

| Mode | What actually dies | First fail | Why it is that mode | Artifact |
| --- | --- | --- | --- | --- |
| **RESOURCE bound** | Episode token budget. Identifiers were harvested. | C0 \(N^*=24\), `reason=cap_exceeded` | `total_tokens=2672391` exceeds `caps.max_tokens_episode=2000000` (`configs/default.yaml`). N=30 is the same reason (`total_tokens=3990754`). Peak at N=24 is 165417 — the kill is **cumulative** tokens, not peak. A knob we chose. | `horizon_oracle_20260816T162358Z.json` seed 0; same numbers in `horizon_oracle_20260816T162316Z.json` seeds 0 and 1; remesure `horizon_oracle_20260816T170238Z.json` seed 1 and `horizon_oracle_20260816T170340Z.json` seed 2 |
| **INFORMATION bound** | Hop-facts leave the compacted context. Nothing left to reconstruct from. | C5 \(N^*=6\); C1/C2/C3/C6 \(N^*=9\); all `verify_failed` | Last-\(k\) / delay-stub / lossy extractive \(F\) drop seals that are no longer in the tail. Tickets are a **suffix** of gold (or a single tail seal). Not a cap. Not a renderer miss of a stored fact. | `horizon_oracle_20260816T162316Z.json` (cite this for C1/C2/C3/C5/C6 \(N^*\); they were not re-run in 162358 / 170238 / 170340) |
| **CHANNEL bound** | Facts were harvested into `slots.facts` but the **renderer** did not emit them. | Pre-fix C4 \(N^*=15\), `verify_failed`, last success 12 | All 15 seals are in `slots.facts` (including `p13.md:ACEK`, `p14.md:BHR4`, `p15.md:CN4M`). `slots.render()` printed `facts[:24]`; `.next` pointers took half that budget; sketched dumps are not in the last-\(k\) tail. Ticket = first 12 seals + last raw packet. Lemma A5. | `horizon_oracle_20260816T162316Z.json` + `notes/nstar-lemma.md` |

Post-fix C4 (`162358Z` seed 0; `170238Z` seed 1; `170340Z` seed 2) **does not** show the channel bound through N=30. Do not write “C4 is unbounded” from that. Do not hide the pre-fix fail.

## RESOURCE — C0 N=24 vs 2e6

`configs/default.yaml`:

```
caps.max_tokens_episode: 2000000   # agent + compressor; hard kill
```

| source | seed | N | success | reason | peak_tokens | total_tokens |
| --- | --- | --- | --- | --- | --- | --- |
| `horizon_oracle_20260816T162358Z.json` | 0 | 24 | false | `cap_exceeded` | 165417 | **2672391** |
| `horizon_oracle_20260816T162358Z.json` | 0 | 30 | false | `cap_exceeded` | 204352 | **3990754** |
| `horizon_oracle_20260816T162316Z.json` | 0, 1 | 24 | false | `cap_exceeded` | 165417 | 2672391 |
| `horizon_oracle_20260816T170238Z.json` | 1 | 24 | false | `cap_exceeded` | 165417 | 2672391 |
| `horizon_oracle_20260816T170340Z.json` | 2 | 24 | false | `cap_exceeded` | 165417 | 2672391 |

C0 last success is N=18 (`verified`, peak 123754, total 1487164) in every one of those files. Raising the cap would move this \(N^*\). That is why it is a **resource** bound, not an information bound.

## INFORMATION — C1 / C2 / C3 / C5 / C6 (`162316Z`)

\(N^*\) = first N in the sweep with `success=false`. Both seeds 0 and 1.

| C | \(N^*\) | reason | last success | seed-0 ticket at \(N^*\) (from `verify_stdout`) |
| --- | --- | --- | --- | --- |
| C5 delay-stub | **6** | `verify_failed` | none in sweep | `'2WQX8TDM'` vs gold 6-seal chain |
| C1 last-k | **9** | `verify_failed` | 6 | `'L6VN2WQX8TDM4YCBP9KF5JHR'` (last 6 of 9) |
| C2 every-N extractive | **9** | `verify_failed` | 6 | same last-6 suffix |
| C3 threshold extractive | **9** | `verify_failed` | 6 | same last-6 suffix |
| C6 externalise + disk reminder | **9** | `verify_failed` | 6 | same last-6 suffix |

C6 on this oracle is last-\(k\) plus a “re-read the disk” line. The finalizer does not issue extra `read_file` calls (`notes/nstar-lemma.md`). This \(N^*\) is **not** a live-retrieval result.

These tickets are missing early seals because those seals are gone from the compacted context. That is identifier **loss**, not a budget kill and not a render-truncation of a stored fact.

## CHANNEL — pre-fix C4 N=15 (`162316Z` + A5)

Seed 0, N=15, C4 in `horizon_oracle_20260816T162316Z.json`:

- `success=false`, `reason=verify_failed`, `peak_tokens=13490`
- `slots.facts` contains all 15 hop-facts, including `p13.md:ACEK`, `p14.md:BHR4`, `p15.md:CN4M`
- `verify_stdout`: ticket `7K2Q9R4M3H8PL6VN2WQX8TDM4YCBP9KF5JHR1ZNA6UQEM3GSCN4M` vs gold `…M3GSACEKBHR4CN4M` (missing p13/p14; last raw packet `CN4M` survived)

Seed 1, N=15, C4, same file: ticket `…M3GSDTF6` vs gold `…M3GSBHR4CN4MDTF6`. Extra seals after the frozen 12 vary with seed; \(N^*=15\) does not.

`notes/nstar-lemma.md` A5: a harvested fact is available at finalize iff it appears in the **rendered** slot block or in a message still in the window. A renderer that truncates `facts[:24]` is not copy-through. Harvest and invertibility held; the channel did not.

After the renderer fix (`162358Z` / `170238Z` / `170340Z`) C4 **passes** N=15,18,24,30. That remesure is a different artifact. Cite `horizon_READ_ME.md`. Do not write “C4 never failed.”

## A5 chronology verdict

**DIAGNOSIS AFTER THE FAIL.**

There is no git history in this repo (no `.git`). I cannot prove A5 was written before the N=15 fail. The brief says: if you cannot prove it was written first, say DIAGNOSIS AFTER THE FAIL.

Evidence it is a diagnosis, not a pre-registered prediction:

1. `NEXT_SESSION_PROMPT.md` P3 (the pre-sweep lemma sketch) says only: “coverage-gating has unbounded \(N^*\) iff every fact on the chain is **harvestable**.” It does **not** name renderability or `facts[:24]`.
2. The A5 sentence in `notes/nstar-lemma.md` names the exact bug the ticket exhibited: “A renderer that truncates the fact list is not fully copy-through.”
3. The lemma’s empirical section cites `horizon_oracle_20260816T162316Z.json` and the seed-0 ticket, then says that matches lemma 3 when **A5 fails**.
4. `analysis/horizon_READ_ME.md` already calls A5 a diagnosis. `analysis/SESSION_LOG.md` records the N=15 ticket and `facts[:24]` in the same P3 block as the lemma file.
5. The overnight addendum in `notes/nstar-lemma.md` itself labels A5 “post-hoc diagnosis, not a prediction.”

What *was* on disk before the fail: slots are “copy-through, never summarised” as a **design slogan** (`HANDOFF_FOR_CLAUDE.md`, `harness/slots.py` docstring). That is not A5 as written (harvested ⇔ rendered). A5 the conjunct was added after seeing N=15.

This is a constructed identifier chain, not AppWorld / official NQ. Not an ACON beat.
