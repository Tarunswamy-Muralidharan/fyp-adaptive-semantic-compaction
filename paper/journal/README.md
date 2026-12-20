# Journal manuscript

*Adaptive Semantic Context Compaction for Long-Horizon LLM Agents* includes the certificate
policy experiments and a Codebase Chat case study with Jev. The manuscript uses the generic
`article` class for supervisor review and can be adapted to a selected venue.
Formal guarantee section (§4.5: definitions, three propositions with proofs, one corollary) and an
explicit list of non-guarantees (§4.6) added 2026-10-21; see the correction in `analysis/SESSION_LOG.md`.

## How it is built

From this directory, run the table generator and compile the manuscript. The repository contains
the recorded results and tool traces needed to regenerate these tables. Full run workspaces and
prompt logs are kept separately.

```
python build_tables.py     # reads the run artifacts, writes tables/*.tex, tables/numbers.tex, PROVENANCE.md
python build_jev_tables.py # reads the archived live chat results and writes tables/jev_numbers.tex
python build_benchmark_tables.py # builds the matched comparison, ablation, budget screen, and website checks
tectonic main.tex          # writes main.pdf
```

Reported metrics in the manuscript come from generated macros. `build_tables.py` reads the
compaction archives described in `PROVENANCE.md`. `build_jev_tables.py` reads the archived demo
comparison and compound lookup files listed in the manuscript's reproducibility appendix.
Configuration constants come from the implementation or the experiment config.

The website acceptance table uses the responses in
`analysis/review_guards_20261219.jsonl`. The Super VL comparison and retest use
the three six-workflow runs and the two-workflow rerun listed in
`analysis/website_matched_summary_20261219.json`. The generator validates the manifest,
fixture hashes, token accounting and source checks, then applies the current scoring rules
to every workflow. See the root README for live commands and the separate single-case recheck.
To run another acceptance check, start the local website with the core and OCR requirements
installed and run `python -m eval.review_readiness --out analysis/review_readiness_new.jsonl` from the
repository root. The command uses live provider requests.

The head-to-head run list is read from `demo/compare.py` (`RUNS`, `RETRIES`), so the paper and the
comparison page cannot disagree about which episodes count.

## What was verified while writing it

Every quotation from a published paper was checked against the full text held in `refs/papers/`.
Every claim about our own runs that is not a generated number was checked against the run files:
the decoy origin of every one of ACON's wrong answers, the number of compressions per ACON episode,
the files the live agent opened on T24, the constants the last-8 window lost on T24, the ACON summary
text quoted from its prompt record, the 20 fidelity tests, the page lengths, and the decoy-rejection
unit test. Corrections found on the way are in `analysis/SESSION_LOG.md` (2026-10-21).

The guarantee section's measured claims come from `guarantee_audit()` in `build_tables.py`, which
re-reads our six head-to-head episodes (notes size, every value the notes held or could have held
against each task's corpus generator, which tools the agent used, which sweep made every sketch).
It **asserts** the conditions the text argues from, so the build fails instead of printing a sentence
that a changed run set has made false.

## What this draft supersedes

`paper/NOVELTY_STATEMENT.md` and `analysis/HEADTOHEAD_20260921.md` §1 say "ACON was not run". That was
true on 2026-09-21; the port was built and run on 2026-09-22. The older drafts in `paper/`
(`DRAFT_*.md`, `OUTLINE_v2.md`) predate the ACON comparison, the real-code task and the 2026-09-24
mechanism corrections (pages freed every step, sketches never shown to the model, uncovered pages
ageing out unchecked). Use this manuscript for those points.

## Before submission — must do

1. Choose the venue and apply its paper template.
2. Confirm the corresponding author, contact details, acknowledgements, and any required declarations with the team.
3. Confirm the T24 scoring protocol for submission. The manuscript labels the original recorded verdicts.
   A later checker revision accepts the eight saved values in the keep-everything run after a fix to string
   quote handling. The certificate and ACON runs still fail under the revised checker.

## What a reviewer will challenge, and what would answer it

| Objection | Where the draft stands | What would answer it |
|---|---|---|
| One agent model | stated in Scope and Threats | the same 18-episode head-to-head on a second model family |
| Two tasks, chosen after seeing results | disclosed in the abstract, §6.1 and Threats | new tasks, registered before any run, including a held-out real-code corpus |
| Seeds are near-deterministic replicates | stated; no intervals computed | independent samples at temperature above zero, more of them |
| Five failed episodes in all | stated | more episodes; the failure-mode contrast needs a larger count to be a rate |
| ACON port runs Codestral as compressor | stated in Threats | the port with a stronger compressor model |
| The recogniser covers few code forms | measured (§6.5); **held-out test done 2026-10-21**: the statement parser bound 609 of 612 constants of the Python standard library whole, 0 wrong (registered H1 met) | run the policy with the parser as its recogniser on registered tasks, scripted then live |
| The implemented check cannot refuse a page with ≤16 facts | stated (§4.5, Prop. 3); **fixed as opt-in `certify_notes_only`**; exact replay of our 6 episodes (143 prompts) and 10 scripted pairs: identical decisions | decide whether to make it the default |
| Is the attribution doing the work, or the task format? | **tested 2026-10-21 by replay** (§6.4): on T31C attribution kept up to 7 decoys out of the notes; on T30C the format did | what the agent would answer with decoy notes needs the model (paid) |

The three 2026-10-21 checks were registered in `analysis/PREREG_FREECHECKS_20261021.md` before they
ran; the scripts are `eval/replay_recorded.py`, `eval/extractor_heldout.py` and the `N1`/`N2` arms in
`eval/knob_sweep.py`.

The cost of the last item is zero. On Codestral the head-to-head cost roughly $0.02–0.09 per episode
(ledgers `analysis/batch_ledger_20260921T110149Z.json`, `...20260922T042622Z.json`); a second model's
cost depends on its price and has not been estimated.

## Material deliberately left out of this draft

Each has allowed sentences in `analysis/paper_claim_sheet.md` and could be added if the venue allows
the length: the deterministic failure labeller over every recorded run; the window-selects-the-plan
divergence probe; the paging replay and its competitive ratio (reported there as an instrument
demonstration, because it reproduces the cyclic-scan identity); the earlier marker-free T22 results;
and the eight-item open-domain prose slice. Frozen results from earlier models are not included, and
may not be placed beside a Codestral number.
