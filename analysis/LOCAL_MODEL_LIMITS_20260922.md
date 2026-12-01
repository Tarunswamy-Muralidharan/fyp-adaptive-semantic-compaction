# Do our peak numbers matter on a local model? (2026-09-22)

Checked because the peak claim is only useful if real models actually refuse the larger message.
Every limit below was read from the model's own card or config today, not from memory. Our peaks
come from `analysis/HEADTOHEAD_20260921.md` (three seeds per arm, `codestral-latest`).

## Our measured peaks

| task | summariser peak (median of 3) | our peak (median of 3) |
|---|---:|---:|
| T30C, eight-question lookup | 49,533 | 7,999 |
| T31C, eight two-hop questions | 46,272 | 7,925 |
| T32C, twelve two-hop questions (neither arm finished) | 46,530 | 8,856 |

## Verified single-message limits

| model | limit (tokens) | source read 2026-09-22 | summariser at ~46-50k | ours at ~8-9k |
|---|---:|---|---|---|
| Gemma 2 9B | 8,192 | huggingface.co/blog/gemma2 and arXiv 2408.00118 (sliding window 4,096 on alternating layers, global attention 8,192) | **cannot run** | fits, with 193 tokens spare on T30C |
| DeepSeek-Coder 6.7B Instruct | 16,384 | huggingface.co/deepseek-ai/deepseek-coder-6.7b-instruct, card states a 16K training window | **cannot run** | fits |
| Qwen2.5-Coder 7B | 32,768 | huggingface.co/Qwen/Qwen2.5-Coder-7B, `config.json`; YaRN extends beyond | **cannot run** | fits |
| Mistral 7B Instruct v0.3 | 32,768 | huggingface.co/mistralai/Mistral-7B-Instruct-v0.3 `config.json`: `max_position_embeddings: 32768`, `sliding_window: null` | **cannot run** | fits |
| Llama 3.1 8B Instruct | 131,072 | huggingface.co/blog/llama31 and ai.meta.com/blog/meta-llama-3-1 | fits | fits |

## Reading

On four of the five, a single message of 46,000 to 50,000 tokens exceeds the model's limit and the
episode cannot run at all, while our 8,000 fits. That is the practical content of the peak claim:
not a saving, but the difference between an episode that runs and one that is refused.

**The honest caveat, and it is a real one.** On Gemma 2 our own margin is 193 tokens out of 8,192.
A slightly larger task, a longer system prompt or one more raw page in the window and our arm does
not fit either. The claim is "ours fits these tasks on these models", never "ours always fits".
On the twelve-question task our peak is already 8,856, which is above Gemma 2's limit.

**A second limit that the advertised number hides.** Even where the window is large, the machine has
to hold the attention cache for it, and that cost grows with the number of tokens in the message. A
46,000-token message needs roughly six times the cache of an 8,000-token one. On a laptop this is
often the binding constraint rather than the advertised limit. Not measured here.

## What is NOT established

No local model has been run in this project. Every number in the first table is from
`codestral-latest` over an API. The table above shows that the peak difference would decide
whether an episode can run on those models; it does not show that any of them can drive this
harness, which needs reliable structured tool calls. Two hosted small models already failed at
exactly that (`analysis/provider notes`, Nemotron and Cohere North attempts). A single smoke run on
one local model would settle it, and the student's machine has integrated AMD graphics with 15.4 GB
of shared memory and no local runtime installed, so such a run would be processor-bound and slow.
