"""Fidelity tests for the ACON history-compressor port (PREREG_B's registered fixture test).

The point of these tests is not that the port works, it is that the port is THEIRS. Each test pins
one thing our arm must share with `C:/Users/tmswa/Projects/acon`: the prompt text, the threshold rule,
the output parsing, the text conversion, the preserve rule and the rebuilt session. If any of them
drifts, no number from the C8 arm may be attributed to ACON's compressor, so these tests are the
licence for that attribution.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compactor import acon_port as A  # noqa: E402
from compactor.policies import PolicyState, Step, make_policy  # noqa: E402

ACON = Path(os.environ.get("ASCC_ACON_DIR") or A.DEFAULT_ACON_DIR)
HAS_CHECKOUT = (ACON / A.PROMPT_SUBDIR).is_dir()
needs_checkout = pytest.mark.skipif(not HAS_CHECKOUT, reason="ACON checkout not present")


def _step(assistant: str, tool: str, args: dict, out: str, cid: str = "c1") -> Step:
    return Step(role_assistant=assistant, tool_name=tool, tool_args=args, tool_output=out,
                tool_exit=0, tool_call_id=cid)


# --------------------------------------------------------------- prompt fidelity
@needs_checkout
def test_our_rendered_prompt_is_byte_identical_to_theirs():
    """Render their jinja file ourselves and compare against the port's prompt, byte for byte."""
    import jinja2

    task = "Answer the eight questions in questions.md."
    history_text = "ASSISTANT:\nread_file({\"path\": \"q01.md\"})\n\nUSER:\nANSWER=KX7R4M"
    prev = "earlier summary text"

    theirs_tpl = (ACON / A.PROMPT_SUBDIR / "prompt_history_v2.jinja").read_text(encoding="utf-8")
    theirs = jinja2.Template(theirs_tpl).render(
        task=task,
        prev_summary=f"<PREVIOUS_SUMMARY>\n{prev}\n</PREVIOUS_SUMMARY>",
        history=history_text,
    )
    ours = A.render_history_prompt(task, history_text, prev)
    assert ours == theirs


@needs_checkout
def test_vendored_prompts_match_the_checkout():
    for name in ("system_prompt", "prompt_history_v2"):
        live = (ACON / A.PROMPT_SUBDIR / f"{name}.jinja").read_text(encoding="utf-8")
        vend = (A.VENDORED / f"{name}.jinja").read_text(encoding="utf-8")
        assert live == vend, f"{name}.jinja drifted from the checkout"


def test_prompt_carries_their_guideline_verbatim():
    """A few load-bearing lines of their released guideline must survive rendering."""
    out = A.render_history_prompt("T", "H", None)
    for line in ("### REASONING", "### COMPLETED",
                 "Ensure agent can resume task with no loss of information.",
                 "Preserve all essential artifacts and data needed to complete the task."):
        assert line in out
    assert "<PREVIOUS_SUMMARY>" not in out  # absent when there is no previous summary
    assert "H" in out and "T" in out


def test_empty_previous_summary_renders_their_empty_string():
    """Their _build_history_prompt passes '' for prev_summary, not the string 'None'."""
    out = A.render_history_prompt("T", "H", None)
    assert "None" not in out


@needs_checkout
def test_config_constants_match_their_yaml():
    text = (ACON / A.CONFIG_REL).read_text(encoding="utf-8")
    assert f"history_summarization_threshold: {A.ACON_THRESHOLD}" in text
    assert f"preserve_last_k_turns: {A.ACON_PRESERVE_LAST_K_TURNS}" in text
    assert f'history_summary_rule: "{A.ACON_SUMMARY_RULE}"' in text
    assert 'prompt_history_user: "prompt_history_v2"' in text
    assert 'prompt_system: "system_prompt"' in text
    assert 'compressor_type: "full"' in text


# --------------------------------------------------------------- algorithm fidelity
def test_threshold_prepends_the_previous_summary():
    """Their check_summarization_needed measures prev_summary + '\\n' + history."""
    small = "x" * 200
    assert not A.check_summarization_needed(small, None, threshold=A.ACON_THRESHOLD)
    big_prev = "y " * 4000
    assert A.check_summarization_needed(small, big_prev, threshold=A.ACON_THRESHOLD)


def test_threshold_minus_one_always_summarises():
    assert A.check_summarization_needed("", None, threshold=-1)


def test_parse_output_keeps_everything_after_their_keyword_and_falls_back():
    assert A.parse_output("blah\n# History Summary\nkept text") == "kept text"
    assert A.parse_output("no keyword here") == "no keyword here"


def test_text_conversion_matches_their_prefixes_and_drops_index_one():
    msgs = [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "THE TASK"},
        {"role": "assistant", "content": "A1"},
        {"role": "user", "content": "O1"},
    ]
    out = A.convert_llm_history_to_text(msgs)
    assert "THE TASK" not in out          # their i == 1 user skip
    assert "SYS" not in out               # system has no USER:/ASSISTANT: branch
    assert out == "ASSISTANT:\nA1\n\nUSER:\nO1"


# --------------------------------------------------------------- policy behaviour
class _StubClient:
    """Records what the port would send, returns a fixed summary. No network."""

    temperature = 0.7  # deliberately not 0, to prove the port forces their temperature

    def __init__(self):
        self.calls: list[list[dict]] = []
        self.temps: list[float] = []

    def complete(self, messages, tools=None):
        self.calls.append(messages)
        self.temps.append(self.temperature)

        class R:
            content = "### REASONING\nr\n### COMPLETED\nc"
            prompt_tokens = 123
            completion_tokens = 45

        return R()


class _StubSummariser:
    def __init__(self, client):
        self.client = client

    def summarise(self, text):  # never used by C8, present so the type matches
        raise AssertionError("C8 must not route through LLMSummariser")


def _payload(seed: int, n_words: int) -> str:
    """Varied text, because tiktoken merges long runs of one character.

    `"x" * 4000` is only 500 tokens, so a fixture built from repeated characters silently sits below
    their 2,048 threshold and every compaction test passes for the wrong reason.
    """
    import random

    rng = random.Random(seed)
    stems = ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "rate", "value", "line", "row"]
    return " ".join(f"{rng.choice(stems)}{rng.randint(0, 999)}" for _ in range(n_words))


def _state(n_steps: int, n_words: int = 60) -> PolicyState:
    st = PolicyState(condition="C8", system="SYS", user_task="THE TASK")
    for i in range(n_steps):
        st.steps.append(_step("", "read_file", {"path": f"f{i}.md"}, _payload(i, n_words), f"c{i}"))
    return st


def test_below_threshold_nothing_is_compacted():
    client = _StubClient()
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, _StubSummariser(client))
    st = _state(2, n_words=10)
    pol.after_step(st, True)
    assert client.calls == []
    assert [s.compacted for s in st.steps] == [False, False]


def test_over_threshold_compacts_all_but_the_last_turn_and_bills_the_compressor():
    client = _StubClient()
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, _StubSummariser(client))
    st = _state(4, n_words=400)
    pol.after_step(st, True)
    assert len(client.calls) == 1
    assert [s.compacted for s in st.steps] == [True, True, True, False]  # preserve_last_k_turns = 1
    assert st.compressor_prompt_tokens == 123 and st.compressor_completion_tokens == 45
    ev = [e for e in st.compact_events if e.get("reason") == "acon_history_threshold"]
    assert ev and ev[0]["retired"] == 3 and ev[0]["threshold"] == 2048
    assert ev[0]["rule"] == "reset" and ev[0]["tokenizer"] == "tiktoken cl100k_base"


def test_the_compressor_call_uses_their_system_prompt_and_their_temperature():
    client = _StubClient()
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, _StubSummariser(client))
    pol.after_step(_state(4, n_words=400), True)
    sys_msg, user_msg = client.calls[0]
    assert sys_msg["role"] == "system"
    assert sys_msg["content"] == A.system_message()
    assert "### REASONING" in user_msg["content"]        # their guideline reached the model
    assert client.temps == [A.ACON_TEMPERATURE]          # forced to 0.0 for the call
    assert client.temperature == 0.7                     # and restored afterwards


def test_summary_is_parsed_with_their_keyword_then_placed_in_their_wrapper():
    client = _StubClient()
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, _StubSummariser(client))
    st = _state(4, n_words=400)
    pol.after_step(st, True)
    msgs = pol.build_messages(st)
    assert msgs[0]["role"] == "system"
    user = msgs[1]["content"]
    assert user.startswith("THE TASK")
    assert "<HISTORY_SUMMARY>" in user and "</HISTORY_SUMMARY>" in user
    assert "### REASONING" in user                        # no keyword in the reply -> whole reply kept
    # only the preserved turn survives as real history
    assert sum(1 for m in msgs if m["role"] == "tool") == 1


def test_summary_is_replaced_not_accumulated():
    """history_summary_rule 'reset': the second summary replaces the first."""
    client = _StubClient()
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, _StubSummariser(client))
    st = _state(4, n_words=400)
    pol.after_step(st, True)
    first = pol.prev_summary
    for i in range(4, 8):
        st.steps.append(_step("", "read_file", {"path": f"f{i}.md"}, _payload(100 + i, 400), f"c{i}"))
    pol.after_step(st, True)
    assert len(client.calls) == 2
    assert pol.prev_summary.count("### REASONING") == 1, "reset must not concatenate summaries"
    assert pol.build_messages(st)[1]["content"].count("<HISTORY_SUMMARY>") == 1
    assert first == pol.prev_summary  # the stub returns the same text; the point is it is not doubled


def test_previous_summary_is_passed_into_the_next_prompt():
    client = _StubClient()
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, _StubSummariser(client))
    st = _state(4, n_words=400)
    pol.after_step(st, True)
    for i in range(4, 8):
        st.steps.append(_step("", "read_file", {"path": f"f{i}.md"}, _payload(100 + i, 400), f"c{i}"))
    pol.after_step(st, True)
    assert "<PREVIOUS_SUMMARY>" in client.calls[1][1]["content"]


def test_no_compressor_client_is_recorded_and_not_silently_treated_as_compression():
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, None)
    st = _state(4, n_words=400)
    pol.after_step(st, True)
    assert any(e.get("reason") == "acon_no_compressor" for e in st.compact_events)


def test_c8_does_not_use_our_own_summariser_path():
    """LLMSummariser clips at 14k chars and sends our generic prompt; both would break fidelity."""
    client = _StubClient()
    stub = _StubSummariser(client)          # its summarise() raises if called
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, stub)
    pol.after_step(_state(4, n_words=400), True)   # must not raise
    assert len(client.calls) == 1


def test_registering_c8_leaves_every_other_policy_untouched():
    from compactor import policies

    before = {k: v for k, v in policies.POLICIES.items() if k != "C8"}
    make_policy("C8", {"adaptive": {}, "threshold": {}}, None)
    after = {k: v for k, v in policies.POLICIES.items() if k != "C8"}
    assert before == after


# --------------------------------------------------------------- integration guard
def test_matrix_wires_a_compressor_for_c8():
    """The bug that wasted six live episodes on 2026-09-22.

    eval/matrix.py built a summariser only for C2 and C3, so the port ran with no client, logged
    `acon_no_compressor` and replaced the history with a placeholder string. Every number from such a
    run is worthless and must never be attributed to ACON's compressor. This test pins the wiring.
    """
    src = (Path(__file__).resolve().parents[1] / "eval" / "matrix.py").read_text(encoding="utf-8")
    assert '"C8"' in src, "eval/matrix.py must build a summariser for condition C8"
    import re

    pattern = r"if condition in \{([^}]*)\}:"
    m = re.search(pattern, src)
    assert m, "could not find the summariser condition set in eval/matrix.py"
    assert "C8" in m.group(1), f"C8 missing from the summariser condition set: {m.group(1)}"


def test_no_compressor_path_is_loud_enough_to_invalidate_a_run():
    """A run that hit the placeholder path must be identifiable from its artifacts alone."""
    pol = make_policy("C8", {"adaptive": {}, "threshold": {}}, None)
    st = _state(4, n_words=400)
    pol.after_step(st, True)
    reasons = [e.get("reason") for e in st.compact_events]
    assert "acon_no_compressor" in reasons
    assert "[no compressor available]" in pol.prev_summary
