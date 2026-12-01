"""ASCC_TEMPERATURE env override in LLMClient.from_config (Track C', 2026-09-19).

Default must be byte-identical to the config value (0.0 in configs/default.yaml).
No network: from_config only builds the client.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.env import ROOT, load_config  # noqa: E402
from harness.llm import LLMClient  # noqa: E402


def _cfg(temp=None):
    model = {"provider": "mistral", "base_url": "https://api.mistral.ai/v1", "snapshot": "codestral-latest", "max_tokens": 1024}
    if temp is not None:
        model["temperature"] = temp
    return {"model": model}


def test_default_unchanged_when_env_unset(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-not-real")
    monkeypatch.delenv("ASCC_TEMPERATURE", raising=False)
    assert LLMClient.from_config(_cfg(0.0)).temperature == 0.0
    assert LLMClient.from_config(_cfg()).temperature == 0.0  # missing key -> 0.0 as before
    assert LLMClient.from_config(_cfg(0.3)).temperature == 0.3
    assert LLMClient.from_config(_cfg("0.5")).temperature == 0.5  # float() coercion as before


def test_default_config_yaml_gives_zero(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-not-real")
    monkeypatch.delenv("ASCC_TEMPERATURE", raising=False)
    monkeypatch.delenv("ASCC_CONFIG", raising=False)
    monkeypatch.setenv("ASCC_MODEL", "codestral-latest")
    monkeypatch.setenv("ASCC_BASE_URL", "https://api.mistral.ai/v1")
    cfg = load_config()
    raw = yaml.safe_load((ROOT / "configs" / "default.yaml").read_text(encoding="utf-8"))
    c = LLMClient.from_config(cfg)
    assert c.temperature == float(raw["model"]["temperature"]) == 0.0


def test_env_override_wins_over_config(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-not-real")
    monkeypatch.setenv("ASCC_TEMPERATURE", "0.7")
    assert LLMClient.from_config(_cfg(0.0)).temperature == 0.7
    monkeypatch.setenv("ASCC_TEMPERATURE", "0")
    assert LLMClient.from_config(_cfg(0.9)).temperature == 0.0  # "0" is an override, not unset


def test_empty_or_blank_env_means_unset(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-not-real")
    monkeypatch.setenv("ASCC_TEMPERATURE", "")
    assert LLMClient.from_config(_cfg(0.2)).temperature == 0.2
    monkeypatch.setenv("ASCC_TEMPERATURE", "   ")
    assert LLMClient.from_config(_cfg(0.2)).temperature == 0.2


def test_override_reaches_the_request_payload(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key-not-real")
    monkeypatch.setenv("ASCC_TEMPERATURE", "0.7")
    c = LLMClient.from_config(_cfg(0.0))
    seen = {}

    def fake_create(**kwargs):
        seen.update(kwargs)
        msg = SimpleNamespace(content="PONG", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")], usage=None, model="codestral-latest")

    monkeypatch.setattr(c.client.chat.completions, "create", fake_create)
    c.complete([{"role": "user", "content": "PING"}], tools=None)
    assert seen["temperature"] == 0.7
