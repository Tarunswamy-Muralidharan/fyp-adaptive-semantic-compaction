# Adaptive Semantic Context Compaction for Long-Horizon LLM Agents

This final-year research project studies the trade-off between peak prompt size, total token use, and task completion in long-running LLM agents. The compaction policy records recognised facts in persistent notes and frees eligible tool-output pages. The evaluation holds the agent model fixed across policies. The [journal draft](paper/journal/main.pdf) describes the method, results, and limits.

## Get started

Run these commands from the repository root. Python 3.14 matches the research environment.

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python -m eval.matrix --backend oracle --tasks T02 --conditions C0,C4
```

The tests and scripted oracle run without an API key. The matrix writes fresh results under `trajectories/` and a summary under `analysis/`.

Start the demo with `python demo/server.py` and open <http://localhost:8800>. Upload a ZIP, a folder, or individual files. The chat can read UTF-8 text, code, CSV, JSON, PDF, DOCX, PPTX, and XLSX. Install `python -m pip install -r requirements-ocr.txt` to enable text recognition for PNG, JPG, WebP, and scanned PDF pages. The page displays source excerpts, token counts, and C4 compaction events. Follow-ups share the last few turns. The server holds uploads temporarily for read-only analysis.

Codebase chat needs a live model API key. The website uses NVIDIA Nemotron 3.5 Super VL and reads `NVIDIA_API_KEY` from your shell or the repo's `.env`. Set `ASCC_CODEBASE_CONFIG` to the path of another model YAML to change providers. Questions and selected source excerpts are sent to that provider. Each upload supports up to 32 MiB and 2,500 entries, with a 1 MiB limit per text or code file and 8 MiB per supported document or image. The uploader skips common credential files, dependency directories, and unsupported file formats.

The [sample codebases](examples/README.md) include upload-ready ZIPs, runnable source, and questions with expected answers. The [review walkthrough](examples/questions/live-review.md) gives a short sequence you can use during a demonstration.

To export the review PDF, slides, diagrams, guide and examples, install ReportLab and choose a new output folder. The exported files are presentation materials. The live server still runs from the project folder.

    python -m pip install reportlab
    python paper/build_review_pack.py "ASCC Final Review"

You can select ZIPs alongside other files. A ZIP in a mixed selection gets its own folder. Nested ZIPs are skipped. Check the file list and extraction receipt before asking questions. A failed replacement leaves the earlier selection active and displays a warning. The service reads source text without executing uploaded programs. Use files you are allowed to send to the model providers. Small uploads can be sent in full.

The [review packet](examples/uploads/review-documents.zip) includes a PDF, Word document, slide deck, spreadsheet, CSV, image, and scanned PDF. See the [review questions](examples/questions/review-documents.md). Text extraction reads up to 250 PDF pages or slides and 20,000 rows by 256 columns per sheet. OCR is limited to eight images or scanned pages per upload. The upload receipt lists unreadable files and extraction limits. The app can explain uploaded code and trace calculations from its source.

Open the [benchmark demo](http://localhost:8800/chat) for the packaged tasks. Scripted benchmark mode runs without API calls.

Live runs require your own provider key and can incur charges. The [model configuration notes](configs/README_models.md) describe the Codestral setup used for the journal comparison. Provide credentials through your local environment or `.env`.

## How Jev works in Codebase Chat

Set an OpenRouter key as `OPENROUTER_API_KEY` and enable **Use Jev for quick facts** after uploading a codebase. The checkbox applies to the first successful question after an upload. Leave the second checkbox on for draft review, or turn it off to let regular chat handle questions that need reasoning. Follow-ups use the regular answering model, with bounded source reads for small uploads and C4 tools for larger investigations.

1. **Find a value.** Ask “What is the maximum number of open loans specified in the rules module?” with the library loans ZIP. The site finds candidate declarations, Jev picks the line that answers the question, and the site displays **3** with its source citation. This uses zero NVIDIA agent calls.
2. **Check a harder answer.** If the question needs more code, the answering model drafts a response. Small uploads and explicitly requested line ranges can be read together. On larger exploratory questions, the C4 agent reads through file tools. The server checks the cited lines and recalculates supported equations, then Jev checks the draft against the source. The model can revise once. The site withholds the answer if verification still fails.

You can ask up to three independent lookup questions together. For example, ask “What is the maximum number of open loans? What is the maximum late fee?” Jev checks that every clause can be answered from its own declaration and selects every source in one call. An unresolved clause sends the whole request to the answering agent.

OpenRouter receives the question, source used by the lookup or review, and any draft being checked. For small uploads, the review can use the full upload.

## Website results

The [current comparison](analysis/website_matched_summary_20261219.json) uses the same nine tasks, model configuration and upload hashes across six workflows. The table shows the third complete development run. It includes failed and withheld attempts. Calls count base model requests. Tokens include Jev requests.

| Workflow | Passed | Behaviour checks | Withheld | Calls | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full history | 7/9 | 1/3 | 0 | 39 | 52,615 |
| Last eight steps | 7/9 | 1/3 | 0 | 38 | 51,569 |
| ASCC | 6/9 | 2/3 | 0 | 51 | 108,313 |
| ACON history port | 6/9 | 0/3 | 0 | 42 | 55,081 |
| Regular website | 8/9 | 2/3 | 0 | 13 | 29,738 |
| Website with Jev review | 8/9 | 2/3 | 1 | 6 | 39,170 |

In a [separate two-mode repeat](analysis/website_guards_20261219.jsonl), Jev cut the four direct lookups from 10,718 to 2,927 tokens and from seven to zero base model calls. Across all nine tasks the extra review calls raised usage from 28,893 to 37,775 tokens. Both modes passed eight after an audit of the explanations. Regular chat gave contradictory advice at a fee threshold, while Jev withheld its answer. An [isolated retest](analysis/website_boundary_20261219.jsonl) after a consistency fix returned the correct ordinary answer. Jev still withheld it. The summary regrades all raw records with the same scoring code.

The [upload checks](analysis/review_guards_20261219.jsonl) passed 15/15 and the [CPython source checks](analysis/stdlib_verified_20261219.jsonl) passed 8/8. These are small, repeatable checks on selected files. Accuracy on arbitrary uploads remains unknown.

To repeat the live checks, start the server and run these commands from the repository root with fresh output filenames. The provider requests use your configured keys. The standard library check expects the source line positions in CPython 3.14.6.

    python -m eval.review_readiness --out analysis/new_uploads.jsonl
    python -m eval.stdlib_review --out analysis/new_library.jsonl
    python -m eval.codebase_benchmark --live-comparison --output analysis/new_comparison.jsonl
    python -m eval.codebase_benchmark --website-only --output analysis/new_website.jsonl

For an offline summary of saved outputs, run `python -m eval.codebase_benchmark --summarize analysis/website_release_20261219.jsonl`.

## Earlier experiments

| Matched live test | Regular C4 | Jev workflow |
| --- | --- | --- |
| Three direct lookups | 3 passed, 19,178 tokens | 3 passed, 1,611 tokens |
| Four reasoning and source-reading cases | 1 passed, 63,136 tokens | 3 passed, 1 withheld, 28,470 tokens |

The harder-question totals include unsuccessful attempts. In the broader live test, three questions were withheld. The [baseline runs](analysis/jev_head_to_head_live.jsonl), [verified workflow runs](analysis/jev_verified_final.jsonl), and [late-fee recheck](analysis/jev_fee_recheck.jsonl) include the per-question results.

Run `python -m eval.jev_codebase` for the [routing comparison](eval/jev_codebase.py). The tightened lookup rules answered 27 of 50 questions correctly and deferred 23. Run `python -m eval.jev_quality --help` for the [live and offline answer checks](eval/jev_quality.py).

The [compound lookup benchmark](analysis/jev_batch_live_20261218.json) answered eight of eight eligible requests and deferred all eight controls. Across the eligible questions, the previous workflow used 66,989 tokens and the compound workflow used 8,406. On the three questions that both workflows passed, the totals were 12,300 and 3,153 tokens. The [journal manuscript](paper/journal/main.pdf) and [architecture diagrams](paper/architecture/ASCC_Architecture.pdf) describe the implementation and experiment.

The [matched benchmark](analysis/codebase_matched_summary_20261218.json) compares five workflows on the same nine questions. ASCC with Jev and regular ASCC each passed six, using 39,160 and 121,892 tokens respectively. Full history and the ACON history port each passed eight. The [raw records](analysis/codebase_matched_20261218.jsonl) include source read receipts, outputs, and fixture hashes. The [runner](eval/codebase_benchmark.py) also supports an offline summary of the saved results.

## Project map

| Path | Contents |
| --- | --- |
| [harness](harness) and [compactor](compactor) | Agent loop, tools, notes, and compaction policies |
| [tasks](tasks), [bench](bench), and [eval](eval) | Benchmark tasks, scoring, and scripted and live runners |
| [tests](tests) | Unit and regression tests |
| [demo](demo) | Interactive and recorded demonstrations |
| [analysis](analysis) and [paper/journal](paper/journal) | Experiment summaries, research notes, manuscript, and provenance |

The [research protocol](PROTOCOL.md), [literature map](notes/related-work.md), and [journal build notes](paper/journal/README.md) give context for the evaluation and recorded evidence.

The ACON port, vendored prompts, and real-code task fixtures use Microsoft's MIT-licensed ACON code. See the [third-party license](refs/ACON-LICENSE.txt).

## Contributing

Work on a branch and open a pull request into `main`. Run the tests before requesting review. For experiment changes, record the task, policy, model, seed, and configuration. Keep historical measurements tied to their original runs. Git ignores fresh run workspaces, local credentials, and machine-specific caches.
