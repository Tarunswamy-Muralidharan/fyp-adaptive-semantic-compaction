"""A port of ACON's history compression (arXiv 2510.00615, ICML 2026) into this harness.

WHY THIS FILE EXISTS. Until 2026-09-22 every "summariser" number in this project came from our own
`C3Threshold`, which `configs/default.yaml` honestly labels "C3 (ACON-like history threshold)". That
is the SHAPE of ACON's history compression, not ACON. PREREG_B registered a faithful port as
`C8_acon_hist` with a fixture test against their own rendered prompt; this is that port.

WHAT IS PORTED, and from where. Their released code sits at `C:/Users/tmswa/Projects/acon` (env
`ASCC_ACON_DIR` overrides). Everything below is read from their files or copied from their functions:

  * `experiments/smolagents/configs/context_opt/gpt-4.1_history.yaml` - the config used for their
    8-objective QA experiments: `compressor_type: full`, `history_summarization_threshold: 2048`,
    `preserve_last_k_turns: 1`, `history_summary_rule: reset`, prompts `system_prompt` +
    `prompt_history_v2`.
  * `experiments/smolagents/prompts/context_opt/system_prompt.jinja` and `prompt_history_v2.jinja` -
    rendered with jinja2 from THEIR files, so the compression prompt is theirs verbatim. Vendored
    copies live in `refs/acon_prompts/`; when both exist the port asserts they are identical.
  * `src/productive_agents/agents/memory.py::convert_llm_history_to_text` and
    `::extract_last_k_turns` - reproduced line for line below.
  * `src/productive_agents/ctxopt/history_optimizer.py::check_summarization_needed` (prepend the
    previous summary, then `count_tokens(text) > threshold`), `::process` (render, call, then
    `parse_output(response, "# History Summary")`), and `base.py::count_tokens` /
    `::parse_output`.
  * The "reset" rebuild in `memory.py::optimize_history`: a NEW session of
    `[system, first_user_prompt + "\\n\\n<HISTORY_SUMMARY>\\n" + summary + "\\n</HISTORY_SUMMARY>",
    *preserved_turns]`, and `prev_history_summary = summary` (replaced, never accumulated).

WHAT IS NOT AND CANNOT BE THE SAME. Three differences are irreducible and every number from this arm
carries them:

  1. **The agent.** Theirs is a smolagents ReAct loop whose assistant turns are code blocks; ours is
     this harness's tool-calling loop. The port maps our (assistant text, tool call, tool output)
     step onto their (assistant message, user message) pair, then applies THEIR `USER:` / `ASSISTANT:`
     text conversion. The algorithm is theirs; the history it is handed is ours.
  2. **The compressor model.** Theirs is `gpt-4.1`. Ours is whatever the run's model is
     (`codestral-latest`), because the pre-registration holds the model fixed and varies only the
     policy. A weaker compressor is a disadvantage to this arm and must be said whenever it loses.
  3. **The tokenizer behind the threshold.** Their `count_tokens` uses the tokenizer their LLM
     wrapper attached (tiktoken for a gpt-4.1 model). We count with tiktoken `cl100k_base` so the
     THRESHOLD BEHAVIOUR matches theirs as closely as possible, even though our agent model is not an
     OpenAI one. Recorded in the arm's events as `tokenizer`.

Their optimiser's learned guideline is the paper's actual contribution. `prompt_history_v2.jinja` is
the released guideline for the smolagents experiments and is used verbatim; their offline optimiser
(o3 rewriting the guideline from contrastive rollouts) is NOT run, so this port is ACON's compression
mechanism with its released guideline, not ACON's optimisation loop. Say "ACON's released history
compressor" and never "ACON".
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .policies import BasePolicy, PolicyState, Step

ROOT = Path(__file__).resolve().parents[1]
VENDORED = ROOT / "refs" / "acon_prompts"
DEFAULT_ACON_DIR = Path(r"C:\Users\tmswa\Projects\acon")
PROMPT_SUBDIR = Path("experiments/smolagents/prompts/context_opt")
CONFIG_REL = Path("experiments/smolagents/configs/context_opt/gpt-4.1_history.yaml")

# from gpt-4.1_history.yaml
ACON_THRESHOLD = 2048
ACON_PRESERVE_LAST_K_TURNS = 1
ACON_SUMMARY_RULE = "reset"
ACON_PARSE_KEYWORD = "# History Summary"
ACON_TEMPERATURE = 0.0


def acon_dir() -> Path | None:
    d = Path(os.environ.get("ASCC_ACON_DIR") or DEFAULT_ACON_DIR)
    return d if (d / PROMPT_SUBDIR).is_dir() else None


def _read_prompt(name: str) -> tuple[str, str]:
    """(template text, provenance). Prefers their checkout; falls back to the vendored copy.

    When both exist and differ, that is a hard error: the vendored copy is meant to be byte-identical
    and a silent drift would make every fidelity claim in this file false.
    """
    live = None
    d = acon_dir()
    if d is not None:
        p = d / PROMPT_SUBDIR / f"{name}.jinja"
        if p.is_file():
            live = p.read_text(encoding="utf-8")
    vend = None
    vp = VENDORED / f"{name}.jinja"
    if vp.is_file():
        vend = vp.read_text(encoding="utf-8")
    if live is not None and vend is not None and live != vend:
        raise RuntimeError(
            f"{name}.jinja differs between the ACON checkout and refs/acon_prompts/; "
            "re-vendor it deliberately rather than letting the port drift"
        )
    if live is not None:
        return live, f"acon checkout {PROMPT_SUBDIR / (name + '.jinja')}"
    if vend is not None:
        return vend, f"vendored refs/acon_prompts/{name}.jinja"
    raise FileNotFoundError(
        f"{name}.jinja found in neither the ACON checkout (set ASCC_ACON_DIR) nor refs/acon_prompts/"
    )


def system_message() -> str:
    """Their system_prompt.jinja, rendered (it has no variables)."""
    import jinja2

    text, _ = _read_prompt("system_prompt")
    return jinja2.Template(text).render()


def render_history_prompt(task: str, history_text: str, prev_summary: str | None) -> str:
    """Their prompt_history_v2.jinja with their own _build_history_prompt argument construction."""
    import jinja2

    text, _ = _read_prompt("prompt_history_v2")
    if prev_summary:
        prev = f"<PREVIOUS_SUMMARY>\n{prev_summary}\n</PREVIOUS_SUMMARY>"
    else:
        prev = ""
    return jinja2.Template(text).render(task=task, prev_summary=prev, history=history_text)


def count_tokens(text: str) -> int:
    """Their base.py::count_tokens, with tiktoken cl100k_base as the attached tokenizer."""
    try:
        import tiktoken

        return len(tiktoken.get_encoding("cl100k_base").encode(text))
    except Exception:  # noqa: BLE001 - their documented fallback
        return max(1, len(text) // 4) if text else 0


def parse_output(response: str, keyword: str = ACON_PARSE_KEYWORD) -> str:
    """Their base.py::parse_output, verbatim in behaviour."""
    if keyword in response:
        return response[response.index(keyword) + len(keyword):].strip()
    return response


def convert_llm_history_to_text(history: list[dict]) -> str:
    """Their memory.py::convert_llm_history_to_text, verbatim in behaviour.

    Note their `if i == 1 and role == 'user': continue`: index 1 of the slice they pass is the first
    user message (the task), which is dropped from the summarisation input.
    """
    out = ""
    for i, message in enumerate(history):
        if i == 1 and message.get("role") == "user":
            continue
        role = message.get("role")
        content = message.get("content") or ""
        if role == "user":
            out += f"USER:\n{content}\n\n"
        elif role == "assistant":
            out += f"ASSISTANT:\n{content}\n\n"
    return out.strip()


def check_summarization_needed(history_text: str, prev_summary: str | None,
                               threshold: int = ACON_THRESHOLD) -> bool:
    """Their history_optimizer.py::check_summarization_needed."""
    if threshold == -1:
        return True
    text = f"{prev_summary}\n{history_text}" if prev_summary else history_text
    return count_tokens(text) > threshold


def step_as_messages(step: Step) -> list[dict]:
    """One of our steps as the (assistant, user) pair their conversion expects.

    Their assistant turn is the model's own output and their user turn is the observation. Our
    assistant output is a tool call plus optional text, so the assistant message carries both in the
    plain form their text conversion would have seen, and the observation becomes the user message.
    """
    import json

    assistant = (step.role_assistant or "").strip()
    if step.tool_name:
        call = f"{step.tool_name}({json.dumps(step.tool_args or {}, ensure_ascii=False)})"
        assistant = f"{assistant}\n{call}".strip() if assistant else call
    return [
        {"role": "assistant", "content": assistant},
        {"role": "user", "content": step.tool_output},
    ]


def session_view(state: PolicyState) -> list[dict]:
    """[system, first user prompt, then assistant/user per uncompacted step] - their session shape."""
    msgs: list[dict] = [
        {"role": "system", "content": state.system},
        {"role": "user", "content": state.user_task},
    ]
    for step in state.steps:
        if not step.compacted:
            msgs.extend(step_as_messages(step))
    return msgs


class C8AconHist(BasePolicy):
    """ACON's released history compressor, driven by this harness.

    Registered as "C8". Every knob comes from their yaml and is not tunable from ours, so this arm
    cannot be quietly improved: `ACON_THRESHOLD`, `ACON_PRESERVE_LAST_K_TURNS`, `ACON_SUMMARY_RULE`.
    """

    name = "C8"

    def __init__(self, cfg: dict, summariser: Any | None = None):
        super().__init__(cfg, summariser=summariser)
        self.prev_summary: str = ""
        self.preserve_last_k_turns = ACON_PRESERVE_LAST_K_TURNS
        self.threshold = ACON_THRESHOLD

    # --- their optimize_history, "none" baseline strategy, rule "reset" -------------------
    def after_step(self, state: PolicyState, progressed: bool) -> None:
        live = [s for s in state.steps if not s.compacted]
        if len(live) <= self.preserve_last_k_turns:
            return
        preserved = live[-self.preserve_last_k_turns:] if self.preserve_last_k_turns else []
        to_summarise = live[: len(live) - len(preserved)]
        if not to_summarise:
            return
        # their history_for_summarization = session[:preserved_start_idx], i.e. system + first user +
        # every earlier turn; their text conversion then drops index 1 (the task).
        head: list[dict] = [
            {"role": "system", "content": state.system},
            {"role": "user", "content": state.user_task},
        ]
        for step in to_summarise:
            head.extend(step_as_messages(step))
        history_text = convert_llm_history_to_text(head)
        if not history_text.strip():
            return
        if not check_summarization_needed(history_text, self.prev_summary or None, self.threshold):
            return

        prompt = render_history_prompt(state.user_task, history_text, self.prev_summary or None)
        summary, pt, ct = self._acon_call(state, prompt)
        self.prev_summary = parse_output(summary)
        for step in to_summarise:
            step.compacted = True
        state.compact_events.append({
            "reason": "acon_history_threshold",
            "retired": len(to_summarise),
            "threshold": self.threshold,
            "preserve_last_k_turns": self.preserve_last_k_turns,
            "rule": ACON_SUMMARY_RULE,
            "history_tokens": count_tokens(history_text),
            "summary_chars": len(self.prev_summary),
            "compressor_prompt_tokens": pt,
            "compressor_completion_tokens": ct,
            "tokenizer": "tiktoken cl100k_base",
            "prompt_source": _read_prompt("prompt_history_v2")[1],
        })

    def _acon_call(self, state: PolicyState, prompt: str) -> tuple[str, int, int]:
        """Their process(): system message + rendered prompt, temperature 0, no clipping.

        Deliberately does NOT use compactor/summarise.py::LLMSummariser, which clips the payload at
        14,000 characters and sends our own generic summary prompt. Both would break fidelity.
        Compressor tokens are billed to the policy exactly as every other arm's are.
        """
        client = getattr(self.summariser, "client", None)
        if client is None:
            # Oracle backend and unit tests: no model. Their algorithm still runs; the "summary" is
            # the prompt's own history section, marked so no number from such a run is mistaken for
            # a compressed one.
            state.compact_events.append({"reason": "acon_no_compressor", "note": "no LLM client"})
            return "# History Summary\n[no compressor available]", 0, 0
        messages = [
            {"role": "system", "content": system_message()},
            {"role": "user", "content": prompt},
        ]
        prev_temp = getattr(client, "temperature", None)
        try:
            if prev_temp is not None:
                client.temperature = ACON_TEMPERATURE
            result = client.complete(messages, tools=None)
        finally:
            if prev_temp is not None:
                client.temperature = prev_temp
        text = (result.content or "").strip()
        pt = int(result.prompt_tokens or 0)
        ct = int(result.completion_tokens or 0)
        state.compressor_prompt_tokens += pt
        state.compressor_completion_tokens += ct
        return text, pt, ct

    # --- their rebuilt session ------------------------------------------------------------
    def build_messages(self, state: PolicyState) -> list[dict]:
        live = [s for s in state.steps if not s.compacted]
        user = state.user_task
        if self.prev_summary:
            user = (state.user_task + "\n\n<HISTORY_SUMMARY>\n" + self.prev_summary
                    + "\n</HISTORY_SUMMARY>")
        msgs: list[dict] = [
            {"role": "system", "content": state.system},
            {"role": "user", "content": user},
        ]
        return msgs + self._history_messages(live)


def register() -> None:
    """Add C8 to the policy registry. Called by compactor.policies.make_policy on demand."""
    from . import policies

    policies.POLICIES.setdefault("C8", C8AconHist)
