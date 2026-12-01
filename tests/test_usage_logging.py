"""Usage logging (2026-09-18 Week-1 item): LLMResult usage fields, per-step trace
rows and result.json totals, ASCC_CONFIG overlays, OpenRouter usage.include.

No network: every LLM is a fake or a monkeypatched SDK call.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import env as env_mod  # noqa: E402
from harness.agent import AgentRunner, EpisodeResult  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.llm import LLMClient, LLMResult, provider_from_base_url, usage_fields  # noqa: E402


# ----------------------------------------------------------------------------- LLMResult


def test_llmresult_defaults_are_backward_compatible():
    r = LLMResult("hi", [], 10, 2, "stop")
    assert r.cached_tokens == 0
    assert r.reasoning_tokens == 0
    assert r.cost_usd is None
    assert r.provider == ""
    assert r.model == ""


def test_usage_fields_from_nested_object():
    usage = SimpleNamespace(
        prompt_tokens=1200,
        completion_tokens=30,
        prompt_tokens_details=SimpleNamespace(cached_tokens=1024),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=7),
        cost=0.00123,
    )
    f = usage_fields(usage)
    assert f == {
        "prompt_tokens": 1200,
        "completion_tokens": 30,
        "cached_tokens": 1024,
        "reasoning_tokens": 7,
        "cost_usd": 0.00123,
    }


def test_usage_fields_from_dict_mistral_shape():
    usage = {"prompt_tokens": 500, "completion_tokens": 9, "prompt_tokens_details": {"cached_tokens": 256}}
    f = usage_fields(usage)
    assert f["cached_tokens"] == 256
    assert f["reasoning_tokens"] == 0
    assert f["cost_usd"] is None


def test_usage_fields_missing_gives_zero_and_none():
    assert usage_fields(None) == {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cached_tokens": 0,
        "reasoning_tokens": 0,
        "cost_usd": None,
    }
    bare = SimpleNamespace(prompt_tokens=3, completion_tokens=1)
    f = usage_fields(bare)
    assert (f["cached_tokens"], f["reasoning_tokens"], f["cost_usd"]) == (0, 0, None)
    # details present but null (OpenRouter on non-caching models)
    nulls = SimpleNamespace(prompt_tokens=3, completion_tokens=1, prompt_tokens_details=None, cost=None)
    assert usage_fields(nulls)["cached_tokens"] == 0
    assert usage_fields(nulls)["cost_usd"] is None


def test_usage_fields_reads_sdk_model_extra_cost():
    """OpenRouter's usage.cost is not in the SDK's typed model; it lands in model_extra."""
    from openai.types.completion_usage import CompletionUsage

    u = CompletionUsage.model_validate(
        {
            "prompt_tokens": 10,
            "completion_tokens": 2,
            "total_tokens": 12,
            "cost": 0.0005,
            "prompt_tokens_details": {"cached_tokens": 4},
            "completion_tokens_details": {"reasoning_tokens": 1},
        }
    )
    f = usage_fields(u)
    assert (f["cached_tokens"], f["reasoning_tokens"], f["cost_usd"]) == (4, 1, 0.0005)


def test_provider_from_base_url():
    assert provider_from_base_url("https://openrouter.ai/api/v1") == "openrouter"
    assert provider_from_base_url("https://api.mistral.ai/v1") == "mistral"
    assert provider_from_base_url("https://model.inferx.net/endpoints/v1") == "inferx"
    assert provider_from_base_url("https://example.test/v1") == "openai_compatible"


# ----------------------------------------------------------------------------- from_config


def test_from_config_openrouter_requests_usage_and_merges_config_extra_body(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
    cfg = {
        "model": {
            "provider": "openrouter",
            "base_url": "https://openrouter.ai/api/v1",
            "snapshot": "openai/gpt-4.1-mini",
            "temperature": 0.0,
            "max_tokens": 4096,
            "extra_body": {"reasoning": {"effort": "minimal"}},
        }
    }
    c = LLMClient.from_config(cfg)
    assert c.extra_body["usage"] == {"include": True}
    # config extra_body wins at the top level over the provider default
    assert c.extra_body["reasoning"] == {"effort": "minimal"}
    assert c.provider == "openrouter"
    assert c.max_tokens == 4096
    assert c.usage_ledger["calls"] == 0 and c.usage_ledger["cost_usd"] is None


def test_from_config_openrouter_default_extra_body_without_config_override(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-real")
    cfg = {"model": {"base_url": "https://openrouter.ai/api/v1", "snapshot": "x/y"}}
    c = LLMClient.from_config(cfg)
    assert c.extra_body == {"reasoning": {"exclude": True}, "usage": {"include": True}}
    assert c.provider == "openrouter"  # inferred from base_url when the config has none


def test_from_config_default_inferx_payload_unchanged(monkeypatch):
    monkeypatch.setenv("INFERX_API_KEY", "test-key-not-real")
    cfg = {
        "model": {
            "provider": "inferx",
            "base_url": "https://model.inferx.net/endpoints/v1",
            "snapshot": "Qwen3.6-35B-A3B-fp8-no-thinking",
        }
    }
    c = LLMClient.from_config(cfg)
    assert c.extra_body == {}
    assert c.provider == "inferx"
    cfg["model"]["snapshot"] = "Qwen3.6-35B-A3B-fp8"
    c2 = LLMClient.from_config(cfg)
    assert c2.extra_body == {"chat_template_kwargs": {"enable_thinking": False}}


def test_from_config_mistral_no_extra_body(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-not-real")
    cfg = {"model": {"provider": "mistral", "base_url": "https://api.mistral.ai/v1", "snapshot": "codestral-latest"}}
    c = LLMClient.from_config(cfg)
    assert c.extra_body == {}
    assert c.provider == "mistral"


# ----------------------------------------------------------------------------- complete()


def _fake_response(usage, model="openai/gpt-4.1-mini"):
    tc = SimpleNamespace(id="call_1", function=SimpleNamespace(name="finish", arguments='{"reason": "ok"}'))
    msg = SimpleNamespace(content="", tool_calls=[tc])
    choice = SimpleNamespace(message=msg, finish_reason="tool_calls")
    return SimpleNamespace(choices=[choice], usage=usage, model=model)


def test_complete_populates_usage_fields_and_ledger(monkeypatch):
    c = LLMClient("https://openrouter.ai/api/v1", "k", "openai/gpt-4.1-mini", 0.0, 64)
    usage = SimpleNamespace(
        prompt_tokens=100,
        completion_tokens=5,
        prompt_tokens_details=SimpleNamespace(cached_tokens=64),
        completion_tokens_details=SimpleNamespace(reasoning_tokens=0),
        cost=0.0002,
    )
    seen = {}

    def fake_create(**kwargs):
        seen.update(kwargs)
        return _fake_response(usage)

    monkeypatch.setattr(c.client.chat.completions, "create", fake_create)
    r = c.complete([{"role": "user", "content": "PONG"}], tools=None)
    assert seen["model"] == "openai/gpt-4.1-mini" and "extra_body" not in seen  # no extra_body given
    assert (r.prompt_tokens, r.completion_tokens) == (100, 5)
    assert (r.cached_tokens, r.reasoning_tokens, r.cost_usd) == (64, 0, 0.0002)
    assert r.provider == "openrouter" and r.model == "openai/gpt-4.1-mini"
    assert r.tool_calls[0]["function"]["name"] == "finish"
    r2 = c.complete([{"role": "user", "content": "PONG"}], tools=None)
    assert r2.cost_usd == 0.0002
    led = c.usage_ledger
    assert led["calls"] == 2 and led["prompt_tokens"] == 200 and led["cached_tokens"] == 128
    assert led["cost_usd"] == pytest.approx(0.0004)


def test_complete_missing_usage_gives_zero_and_none(monkeypatch):
    c = LLMClient("https://api.mistral.ai/v1", "k", "codestral-latest", 0.0, 64)
    monkeypatch.setattr(c.client.chat.completions, "create", lambda **kw: _fake_response(None, model=None))
    r = c.complete([{"role": "user", "content": "PONG"}], tools=None)
    assert (r.prompt_tokens, r.cached_tokens, r.reasoning_tokens, r.cost_usd) == (0, 0, 0, None)
    assert r.model == "codestral-latest"
    assert c.usage_ledger["cost_usd"] is None and c.usage_ledger["calls"] == 1


# ----------------------------------------------------------------------------- agent loop


class _FakeLLM:
    """Scripted LLM: read_file then finish. Each step carries scripted usage."""

    def __init__(self, usages, with_ledger=False, compressor_call=None):
        self.model = "fake-model"
        self.provider = "fakeprov"
        self.usages = list(usages)
        self.i = 0
        self.compressor_call = compressor_call
        if with_ledger:
            self.usage_ledger = {
                "calls": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "cached_tokens": 0,
                "reasoning_tokens": 0,
                "cost_usd": None,
            }

    def _record(self, u):
        led = getattr(self, "usage_ledger", None)
        if led is None:
            return
        led["calls"] += 1
        for k in ("prompt_tokens", "completion_tokens", "cached_tokens", "reasoning_tokens"):
            led[k] += int(u.get(k) or 0)
        if u.get("cost_usd") is not None:
            led["cost_usd"] = float(led["cost_usd"] or 0.0) + float(u["cost_usd"])

    def complete(self, messages, tools=None):
        u = self.usages[self.i]
        self.i += 1
        self._record(u)
        if self.i == 1 and self.compressor_call is not None:
            # simulate a summariser call through the same client mid-episode
            self._record(self.compressor_call)
        if self.i == 1:
            call = {"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": "a.txt"})}}
        else:
            call = {"id": "c2", "type": "function", "function": {"name": "finish", "arguments": json.dumps({"reason": "done"})}}
        return LLMResult(
            content="",
            tool_calls=[call],
            prompt_tokens=int(u.get("prompt_tokens") or 0),
            completion_tokens=int(u.get("completion_tokens") or 0),
            raw_finish="tool_calls",
            cached_tokens=int(u.get("cached_tokens") or 0),
            reasoning_tokens=int(u.get("reasoning_tokens") or 0),
            cost_usd=u.get("cost_usd"),
            provider=self.provider,
            model=self.model,
        )


def _run_episode(tmp_path: Path, llm, monkeypatch):
    from compactor.policies import make_policy

    for var in ("ASCC_CONFIG", "ASCC_TOOL_SHIM", "ASCC_DUMP_PROMPTS", "ASCC_WATCHDOG_TOKENS", "ASCC_WATCHDOG_SEC", "ASCC_PROMPT"):
        monkeypatch.delenv(var, raising=False)
    cfg = load_config()
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "a.txt").write_text("hello\n", encoding="utf-8")
    policy = make_policy("C0", cfg, None)
    runner = AgentRunner(llm, policy, cfg)
    res = runner.run(
        task_id="TX",
        workspace=ws,
        user_task="read a.txt then finish",
        goal="g",
        acceptance="a",
        seed=0,
        verify_fn=lambda w: (True, "ok"),
    )
    rows = [json.loads(l) for l in (ws / ".trace.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    return res, rows


def test_agent_logs_usage_per_step_and_sums_totals(tmp_path, monkeypatch):
    usages = [
        {"prompt_tokens": 900, "completion_tokens": 10, "cached_tokens": 0, "reasoning_tokens": 3, "cost_usd": 0.001},
        {"prompt_tokens": 1500, "completion_tokens": 8, "cached_tokens": 800, "reasoning_tokens": 0, "cost_usd": 0.002},
    ]
    res, rows = _run_episode(tmp_path, _FakeLLM(usages), monkeypatch)
    assert res.success and res.reason == "verified"
    assert [r["tool"] for r in rows] == ["read_file", "finish"]
    assert (rows[0]["cached"], rows[0]["reasoning"], rows[0]["cost"]) == (0, 3, 0.001)
    assert (rows[1]["cached"], rows[1]["reasoning"], rows[1]["cost"]) == (800, 0, 0.002)
    assert rows[1]["pt"] == 1500 and rows[1]["est"] > 0  # existing keys untouched
    assert res.peak_api == 1500
    assert res.peak_est == max(r["est"] for r in rows)
    assert res.peak_tokens == max(res.peak_api, res.peak_est)  # historical semantics kept
    assert res.cost_usd_total == pytest.approx(0.003)
    assert res.cached_tokens_total == 800
    assert res.reasoning_tokens_total == 3
    assert res.provider == "fakeprov"
    assert res.usage_calls == 0  # no client ledger on this fake -> agent-call sums
    d = res.as_dict()
    for k in ("peak_api", "peak_est", "cost_usd_total", "cached_tokens_total", "reasoning_tokens_total", "provider", "usage_calls"):
        assert k in d
    assert d["peak_tokens"] == res.peak_tokens and d["cost_usd_total"] == pytest.approx(0.003)
    json.dumps(d)  # result.json serialisable


def test_agent_totals_include_compressor_calls_via_client_ledger(tmp_path, monkeypatch):
    usages = [
        {"prompt_tokens": 900, "completion_tokens": 10, "cached_tokens": 100, "reasoning_tokens": 0, "cost_usd": 0.001},
        {"prompt_tokens": 1000, "completion_tokens": 8, "cached_tokens": 200, "reasoning_tokens": 0, "cost_usd": 0.002},
    ]
    comp = {"prompt_tokens": 3000, "completion_tokens": 200, "cached_tokens": 50, "reasoning_tokens": 0, "cost_usd": 0.004}
    res, _ = _run_episode(tmp_path, _FakeLLM(usages, with_ledger=True, compressor_call=comp), monkeypatch)
    assert res.usage_calls == 3
    assert res.cost_usd_total == pytest.approx(0.007)
    assert res.cached_tokens_total == 350
    # peaks are agent-call quantities and ignore the compressor call
    assert res.peak_api == 1000


def test_agent_missing_usage_gives_zero_none_and_estimate_peaks(tmp_path, monkeypatch):
    usages = [{"prompt_tokens": 0, "completion_tokens": 0}, {"prompt_tokens": 0, "completion_tokens": 0}]
    res, rows = _run_episode(tmp_path, _FakeLLM(usages), monkeypatch)
    assert res.peak_api == 0
    assert res.peak_est > 0 and res.peak_tokens == res.peak_est
    assert res.cost_usd_total is None
    assert res.cached_tokens_total == 0 and res.reasoning_tokens_total == 0
    assert all(r["cost"] is None and r["cached"] == 0 for r in rows)


def test_episode_result_new_fields_default():
    r = EpisodeResult("T", "C0", 0, True, "verified", 1, 10, 10, 1, 0, 0, 11, 0.1)
    assert r.peak_api == 0 and r.peak_est == 0 and r.cost_usd_total is None
    assert r.as_dict()["cost_usd_total"] is None


# ----------------------------------------------------------------------------- ASCC_CONFIG


def _write_overlay(tmp_path: Path, body: dict) -> Path:
    p = tmp_path / "model_test.yaml"
    p.write_text(yaml.safe_dump(body), encoding="utf-8")
    return p


def test_ascc_config_overlay_merges_over_default_and_beats_ascc_model(tmp_path, monkeypatch):
    overlay = _write_overlay(
        tmp_path,
        {
            "model": {
                "provider": "openrouter",
                "base_url": "https://openrouter.ai/api/v1",
                "snapshot": "openai/gpt-4.1-mini",
                "max_tokens": 4096,
                "extra_body": {"usage": {"include": True}},
            },
            "caps": {"max_steps": 55},
        },
    )
    monkeypatch.setenv("ASCC_CONFIG", str(overlay))
    monkeypatch.setenv("ASCC_MODEL", "codestral-latest")
    monkeypatch.setenv("ASCC_BASE_URL", "https://api.mistral.ai/v1")
    cfg = load_config()
    assert cfg["model"]["snapshot"] == "openai/gpt-4.1-mini"
    assert cfg["model"]["base_url"] == "https://openrouter.ai/api/v1"
    assert cfg["model"]["provider"] == "openrouter"
    assert cfg["model"]["max_tokens"] == 4096
    assert cfg["model"]["temperature"] == 0.0  # from default.yaml
    assert cfg["model"]["extra_body"] == {"usage": {"include": True}}
    assert cfg["caps"]["max_steps"] == 55
    assert cfg["caps"]["max_tokens_episode"] == 2000000  # untouched default sibling
    assert cfg["adaptive"]["k_raw"] == 2  # untouched default section
    assert cfg["config_overlay"] == str(overlay)


def test_ascc_config_env_fills_keys_the_overlay_leaves_unset(tmp_path, monkeypatch):
    overlay = _write_overlay(tmp_path, {"model": {"max_tokens": 2048}})
    monkeypatch.setenv("ASCC_CONFIG", str(overlay))
    monkeypatch.setenv("ASCC_MODEL", "codestral-latest")
    monkeypatch.setenv("ASCC_BASE_URL", "https://api.mistral.ai/v1")
    cfg = load_config()
    assert cfg["model"]["snapshot"] == "codestral-latest"
    assert cfg["model"]["base_url"] == "https://api.mistral.ai/v1"
    assert cfg["model"]["max_tokens"] == 2048


def test_ascc_config_unset_matches_historical_behaviour(monkeypatch):
    monkeypatch.delenv("ASCC_CONFIG", raising=False)
    monkeypatch.setenv("ASCC_MODEL", "m-x")
    monkeypatch.setenv("ASCC_BASE_URL", "https://example.test/v1")
    cfg = load_config()
    raw = yaml.safe_load((env_mod.ROOT / "configs" / "default.yaml").read_text(encoding="utf-8"))
    assert "config_overlay" not in cfg
    assert cfg["model"]["snapshot"] == "m-x"
    assert cfg["model"]["base_url"] == "https://example.test/v1"
    for k in ("caps", "adaptive", "window", "threshold", "protected_slots", "compressor", "logging", "run"):
        assert cfg[k] == raw[k]
    monkeypatch.setenv("ASCC_CONFIG", "")  # empty string == unset
    assert "config_overlay" not in load_config()


def test_ascc_config_relative_path_resolves_against_repo_root(monkeypatch):
    monkeypatch.setenv("ASCC_CONFIG", "configs/ablate_slots_off.yaml")
    monkeypatch.delenv("ASCC_MODEL", raising=False)
    monkeypatch.delenv("ASCC_BASE_URL", raising=False)
    cfg = load_config()
    assert cfg["config_overlay"] == str(env_mod.ROOT / "configs" / "ablate_slots_off.yaml")
    raw = yaml.safe_load((env_mod.ROOT / "configs" / "ablate_slots_off.yaml").read_text(encoding="utf-8"))
    for section, body in raw.items():
        if isinstance(body, dict):
            for k, v in body.items():
                if not isinstance(v, dict):
                    assert cfg[section][k] == v


def test_explicit_path_argument_wins_over_ascc_config(tmp_path, monkeypatch):
    overlay = _write_overlay(tmp_path, {"model": {"snapshot": "from-overlay"}})
    explicit = tmp_path / "explicit.yaml"
    explicit.write_text(yaml.safe_dump({"model": {"snapshot": "from-explicit", "provider": "p"}}), encoding="utf-8")
    monkeypatch.setenv("ASCC_CONFIG", str(overlay))
    monkeypatch.delenv("ASCC_MODEL", raising=False)
    cfg = load_config(explicit)
    assert cfg["model"]["snapshot"] == "from-explicit"
    assert "config_overlay" not in cfg


def test_ascc_config_rejects_non_mapping(tmp_path, monkeypatch):
    p = tmp_path / "bad.yaml"
    p.write_text("- just\n- a list\n", encoding="utf-8")
    monkeypatch.setenv("ASCC_CONFIG", str(p))
    with pytest.raises(ValueError):
        load_config()
