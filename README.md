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

Start the demo with `python demo/server.py` and open <http://localhost:8800>. Use **Codebase chat** to upload a ZIP, a folder, or individual source files and ask a question. The page displays what the agent read, source excerpts, token counts, and C4 compaction events. Follow-up questions share the last few turns for the current upload. Uploads are read-only and held temporarily on the server.

Codebase chat needs a live model API key. With the default NVIDIA model, set `NVIDIA_API_KEY` in your shell or the repo's `.env`. Set `ASCC_CODEBASE_CONFIG` to the path of another model YAML to change providers. Questions and selected source excerpts are sent to that provider. Each upload supports up to 32 MiB and 2,500 entries, with a 1 MiB limit per UTF-8 or UTF-16 text file. The uploader skips common credential files, dependency directories, and binary files.

The [sample codebases](examples/README.md) include upload-ready ZIPs, runnable source, and questions with expected answers.

Open the [benchmark demo](http://localhost:8800/chat) for the packaged tasks. Scripted benchmark mode runs without API calls.

Live runs require your own provider key and can incur charges. The [model configuration notes](configs/README_models.md) describe the Codestral setup used for the journal comparison. Provide credentials through your local environment or `.env`.

## How Jev works in Codebase Chat

Set an OpenRouter key as `OPENROUTER_API_KEY` and enable **Use Jev for quick facts and answer checks** after uploading a codebase. The checkbox applies to the first successful question after an upload. Follow-up questions use regular C4 chat.

1. **Find a value.** Ask “What is the maximum number of open loans specified in the rules module?” with the library loans ZIP. The site finds candidate declarations, Jev picks the line that answers the question, and the site displays **3** with its source citation. This uses zero NVIDIA agent calls.
2. **Check a harder answer.** If the question needs more code, the answering model drafts a response. Small uploads and explicitly requested line ranges can be read together. On larger exploratory questions, the C4 agent reads through file tools. The server checks the cited lines and recalculates supported equations, then Jev checks the draft against the source. The model can revise once. The site withholds the answer if verification still fails.

OpenRouter receives the question, source used by the lookup or review, and any draft being checked. For small uploads, the review can use the full upload.

| Matched live test | Regular C4 | Jev workflow |
| --- | --- | --- |
| Three direct lookups | 3 passed, 19,178 tokens | 3 passed, 1,611 tokens |
| Four reasoning and source-reading cases | 1 passed, 63,136 tokens | 3 passed, 1 withheld, 28,470 tokens |

The harder-question totals include unsuccessful attempts. In the broader live test, three questions were withheld. The [baseline runs](analysis/jev_head_to_head_live.jsonl), [verified workflow runs](analysis/jev_verified_final.jsonl), and [late-fee recheck](analysis/jev_fee_recheck.jsonl) include the per-question results.

Run `python -m eval.jev_codebase` for the [routing comparison](eval/jev_codebase.py). The tightened lookup rules answered 27 of 50 questions correctly and deferred 23. Run `python -m eval.jev_quality --help` for the [live and offline answer checks](eval/jev_quality.py).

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
