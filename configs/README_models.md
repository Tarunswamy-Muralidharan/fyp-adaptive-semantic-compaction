# Per-model config files and `ASCC_CONFIG`

Written 2026-09-18 as the Week-1 "configs/model_<id>.yaml with per-model overrides and
ASCC_CONFIG" item of `analysis/FOUR_TRACK_PROGRAM_20260918.md`. `configs/default.yaml` is
unchanged and stays the byte-identical default for every existing code path.

## Files

| file | family | host | key (from `.env`) | tier | status (2026-09-18) |
|---|---|---|---|---|---|
| `model_codestral.yaml` | `codestral-latest` | `https://api.mistral.ai/v1` | `MISTRAL_API_KEY` | floor / minimum / full | recorded family (~130 prompt-v2 episodes) |
| `model_gpt-4.1-mini.yaml` | `openai/gpt-4.1-mini` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | minimum | not yet smoked |
| `model_deepseek-v3.2.yaml` | `deepseek/deepseek-v3.2` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | minimum | not yet smoked |
| `model_claude-haiku-4.5.yaml` | `anthropic/claude-haiku-4.5` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | minimum | not yet smoked |
| `model_gemini-2.5-flash.yaml` | `google/gemini-2.5-flash` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | full, probe-gated | kept only if the PONG probe shows 0 reasoning tokens |

Not written here (owned by other Week-1/W4 items): `model_qwen3-coder.yaml` (full tier,
Track A'), `model_gpt41.yaml` (Track B', `openai/gpt-4.1`, written in Track B' Week 4).

Every file is a copy of `configs/default.yaml` in which ONLY the `model:` block differs,
plus one informational `model_notes:` block that no code path reads. Every other block
(`run`, `caps`, `logging`, `window`, `schedule`, `threshold`, `adaptive`, `protected_slots`,
`optional`, `compressor`) is identical to `default.yaml`; `tests/test_model_configs.py`
asserts this, so a knob change in `default.yaml` must be mirrored deliberately.

## The model block

```yaml
model:
  provider: openrouter | mistral
  snapshot: <provider model id>
  base_url: https://openrouter.ai/api/v1   # or https://api.mistral.ai/v1
  temperature: 0.0
  max_tokens: 1024                         # 4096 only for a model that is re-classified as reasoning
  extra_body: {...}                        # usage: {include: true}; reasoning: {...}
```

Rules that apply to every family, identically to every arm (Track A' correction 8 and
"Families, tasks, arms"; Track D' correction 3):

- `temperature: 0.0` in every grid cell. The only non-zero temperature in the programme is the
  Track C'/D' probe (`ASCC_PROBE_TEMPERATURE=0.7` today; `ASCC_TEMPERATURE` once added, default 0.0).
- `ASCC_PROMPT=v2` and `ASCC_TOOL_SHIM=1` are REQUIRED with every one of these files. There are no
  per-family prompt edits; a family that fails the smoke with v2 + shim is dropped, not patched.
- `max_tokens` and `extra_body` are the only per-model overrides. They are fixed once per family in
  Week 1 and written into every artifact (`result.json` must carry the config path, its SHA-256,
  the resolved `model` block and the upstream model id from the response).
- The price block is a PLACEHOLDER (`null`) until `analysis/price_ledger.json` exists. Never fill it
  from memory; the ledger is fetched from the provider dashboard and dated.

## `ASCC_CONFIG`

The usage-logging build adds `ASCC_CONFIG` to `harness/env.py::load_config`. Assumed contract
(this README describes the intended usage; the builder's code is authoritative):

- `ASCC_CONFIG` names a YAML file, relative to the repo root or absolute. When set and no explicit
  `path` is passed to `load_config`, that file is loaded instead of `configs/default.yaml`.
- When unset, `load_config()` behaves exactly as today (default.yaml, then the `ASCC_MODEL` /
  `ASCC_BASE_URL` overrides). The default code path is byte-identical.
- `ASCC_MODEL` / `ASCC_BASE_URL` still override the `snapshot` / `base_url` of whatever file was
  loaded (today's behaviour). For a grid run they must be UNSET so that the config file alone
  determines the model; the batch runner should refuse to start when both are set.
- `model.extra_body` from the file is merged into the request body by `LLMClient.from_config`
  (today it is ignored, so the files are inert until that build lands; the host-based defaults in
  `harness/llm.py` — `reasoning: {exclude: true}` for openrouter.ai — still apply).

PowerShell, one family per process (the batch runner starts one process per family x arm):

```powershell
cd C:/Users/tmswa/Projects/fyp-adaptive-semantic-compaction
$env:ASCC_CONFIG='configs/model_gpt-4.1-mini.yaml'
$env:ASCC_PROMPT='v2'; $env:ASCC_TOOL_SHIM='1'; $env:ASCC_DUMP_PROMPTS='1'
$env:ASCC_WATCHDOG_TOKENS='300000'          # compacted arms; C0 cap = max(300k, 4 x oracle C0 total) per task
Remove-Item Env:ASCC_MODEL -ErrorAction SilentlyContinue
Remove-Item Env:ASCC_BASE_URL -ErrorAction SilentlyContinue
python -m eval.pong_probe --config $env:ASCC_CONFIG          # 1-token ping: prompt/completion/reasoning/cached tokens + cost
python -m eval.matrix --tasks T31C --conditions C0 --backend llm --seed 0   # Week-1 gate cell
```

Bash equivalent: `export ASCC_CONFIG=configs/model_codestral.yaml; unset ASCC_MODEL ASCC_BASE_URL`.

## Week-1 gate per family (before any grid call)

1. `eval/pong_probe.py` against the file: `usage.prompt_tokens` present, `reasoning_tokens` 0 or
   absent (gemini: must be 0 with `reasoning.max_tokens 0`, else the family is dropped),
   `cached_tokens` field present where the provider supports it, `usage.cost` present on OpenRouter.
2. One `T31C C0` episode with parsed tool calls (shim-parsed tool-call rate >= 90%, temperature
   honoured, no tool call truncated at `max_tokens`).
3. Ledger within 10% of the provider dashboard including cached tokens.
4. `model_notes.status` updated (`recorded-family` / `smoked-<date>` / `dropped-<reason>`) and the
   price block filled from the ledger. That status edit is the only edit these files should ever get;
   a change to `max_tokens` or `extra_body` after a grid call is a NEW family name, never an edit.

## Adding a family

Copy `default.yaml`, change only the `model:` block, add `model_notes:` with `prompt: v2`,
`tool_shim: required`, quirks and the null price block, run `python -m pytest -q tests/test_model_configs.py`,
then the Week-1 gate above. Do not edit `default.yaml`.
