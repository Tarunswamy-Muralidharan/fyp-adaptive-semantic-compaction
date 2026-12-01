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

Start the interactive demo with `python demo/server.py`. Open <http://localhost:8800> and choose scripted mode to run without API calls.

Live runs require your own provider key and can incur charges. The [model configuration notes](configs/README_models.md) describe the Codestral setup used for the journal comparison. Provide credentials through your local environment or `.env`.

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
