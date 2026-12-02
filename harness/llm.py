"""OpenAI-compatible chat client (Zenmux / xAI / any compatible gateway)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import time

from openai import APIStatusError, OpenAI


@dataclass
class LLMResult:
    content: str
    tool_calls: list[dict[str, Any]]
    prompt_tokens: int
    completion_tokens: int
    raw_finish: str
    # Usage-logging fields (2026-09-18, Week-1 item). All default so that every
    # existing constructor call and fake stays valid. Read from the provider usage
    # object when present: OpenRouter returns usage.cost (USD) and
    # prompt_tokens_details.cached_tokens; Mistral returns
    # prompt_tokens_details.cached_tokens; reasoning models return
    # completion_tokens_details.reasoning_tokens. Missing -> 0 (tokens) / None (cost).
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    cost_usd: float | None = None
    provider: str = ""
    model: str = ""


def _get(obj: Any, name: str) -> Any:
    """Attribute-or-key lookup that tolerates pydantic models, dicts and None."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(name)
    val = getattr(obj, name, None)
    if val is None:
        extra = getattr(obj, "model_extra", None)  # pydantic v2 extra="allow"
        if isinstance(extra, dict):
            val = extra.get(name)
    return val


def _as_int(val: Any) -> int:
    try:
        return int(val or 0)
    except (TypeError, ValueError):
        return 0


def usage_fields(usage: Any) -> dict[str, Any]:
    """Normalise a provider usage object (or dict, or None) into flat fields.

    Keys: prompt_tokens, completion_tokens, cached_tokens, reasoning_tokens (ints,
    0 when absent) and cost_usd (float, or None when the provider did not return it).
    """
    pt = _as_int(_get(usage, "prompt_tokens"))
    ct = _as_int(_get(usage, "completion_tokens"))
    cached = _as_int(_get(_get(usage, "prompt_tokens_details"), "cached_tokens"))
    reasoning = _as_int(_get(_get(usage, "completion_tokens_details"), "reasoning_tokens"))
    cost_raw = _get(usage, "cost")
    cost: float | None
    try:
        cost = None if cost_raw is None else float(cost_raw)
    except (TypeError, ValueError):
        cost = None
    return {
        "prompt_tokens": pt,
        "completion_tokens": ct,
        "cached_tokens": cached,
        "reasoning_tokens": reasoning,
        "cost_usd": cost,
    }


def provider_from_base_url(base_url: str) -> str:
    """Best-effort provider name from the gateway host (used when the config has none)."""
    url = (base_url or "").lower()
    for needle, name in (
        ("openrouter.ai", "openrouter"),
        ("mistral.ai", "mistral"),
        ("inferx.net", "inferx"),
        ("nvidia.com", "nvidia"),
        ("api.x.ai", "xai"),
        ("zenmux", "zenmux"),
        ("openai.com", "openai"),
    ):
        if needle in url:
            return name
    return "openai_compatible"


def _merge_user_runs(messages: list[dict]) -> list[dict]:
    """Merge consecutive user messages into one.

    C4 emits [system, user(task), user(slot block)]. Mistral-family chat templates
    (Devstral) enforce strict role alternation and reject two consecutive user turns
    with a 400 (bisected 2026-09-10: payload accepted the moment the second user
    message was dropped). Content is identical after merging; consecutive tool
    messages are left alone because multiple tool results in a row are normal.
    """
    out: list[dict] = []
    for m in messages:
        if (
            out
            and m.get("role") == "user"
            and out[-1].get("role") == "user"
            and isinstance(m.get("content"), str)
            and isinstance(out[-1].get("content"), str)
        ):
            merged = dict(out[-1])
            merged["content"] = out[-1]["content"] + "\n\n" + m["content"]
            out[-1] = merged
        else:
            out.append(m)
    return out



def _env_temperature(value: float) -> float:
    """ASCC_TEMPERATURE overrides the config temperature (Track C' probes, 2026-09-19).
    Unset or blank -> the config value, so the default path is unchanged."""
    raw = os.environ.get("ASCC_TEMPERATURE", "")
    if not str(raw).strip():
        return value
    try:
        return float(raw)
    except ValueError:
        return value


class LLMClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float,
        max_tokens: int,
        extra_body: dict[str, Any] | None = None,
        provider: str = "",
    ):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.extra_body = extra_body or {}
        self.base_url = base_url
        self.provider = provider or provider_from_base_url(base_url)
        # Running ledger over every call made through this client (agent and
        # compressor alike). harness/agent.py takes a before/after delta so that
        # result.json totals include compressor calls without changing the
        # summariser's (summary, pt, ct) interface.
        self.usage_ledger: dict[str, Any] = {
            "calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "cached_tokens": 0,
            "reasoning_tokens": 0,
            "cost_usd": None,
        }
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=120.0)

    def _record_usage(self, fields: dict[str, Any]) -> None:
        led = self.usage_ledger
        led["calls"] += 1
        for k in ("prompt_tokens", "completion_tokens", "cached_tokens", "reasoning_tokens"):
            led[k] += int(fields.get(k) or 0)
        cost = fields.get("cost_usd")
        if cost is not None:
            led["cost_usd"] = float(led["cost_usd"] or 0.0) + float(cost)

    @classmethod
    def from_config(cls, cfg: dict) -> "LLMClient":
        model = cfg["model"]
        base_url = model.get("base_url", "https://model.inferx.net/endpoints/v1")
        if "inferx.net" in base_url:
            key = os.environ.get("INFERX_API_KEY") or ""
        elif "nvidia.com" in base_url:
            key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("NIM_API_KEY") or ""
        elif "api.x.ai" in base_url:
            key = os.environ.get("XAI_API_KEY") or ""
        elif "zenmux" in base_url:
            key = os.environ.get("ZENMUX_API_KEY") or ""
        else:
            key = (
                (os.environ.get("MISTRAL_API_KEY") if "mistral.ai" in base_url else None)
                or (os.environ.get("OPENROUTER_API_KEY") if "openrouter.ai" in base_url else None)
                or os.environ.get("INFERX_API_KEY")
                or os.environ.get("NVIDIA_API_KEY")
                or os.environ.get("XAI_API_KEY")
                or os.environ.get("OPENAI_API_KEY")
                or os.environ.get("ZENMUX_API_KEY")
                or ""
            )
        if not key:
            raise RuntimeError("No API key. Set INFERX_API_KEY in .env")
        extra = None
        snap = str(model.get("snapshot") or "")
        if "inferx.net" in base_url and "no-thinking" not in snap.lower():
            # InferX serves thinking-enabled Qwen3.6/3.8 by default; reasoning lands in
            # the completion and contaminates token accounting. Verified 2026-08-31:
            # chat_template_kwargs.enable_thinking=False drops "PONG" from 64 -> 3
            # completion tokens. The SDK merges extra_body into the top-level payload.
            extra = {"chat_template_kwargs": {"enable_thinking": False}}
        if "openrouter.ai" in base_url:
            # OpenRouter models (Nemotron etc.) reason by default; reasoning lands in
            # the completion. reasoning.exclude verified clean in eval/decode_probe.py.
            # usage.include=true makes OpenRouter return usage.cost (USD) plus the
            # cached/reasoning token details on every response (Week-1 usage logging).
            extra = {"reasoning": {"exclude": True}, "usage": {"include": True}}
        if "nvidia.com" in base_url:
            extra = {
                "chat_template_kwargs": {
                    "enable_thinking": False,
                    "force_nonempty_content": True,
                }
            }
        # Per-model configs (configs/model_<id>.yaml, selected via ASCC_CONFIG) may
        # carry model.extra_body; it is merged over the provider default, config keys
        # winning at the top level. configs/default.yaml has no extra_body, so the
        # default payload is unchanged.
        cfg_extra = model.get("extra_body")
        if isinstance(cfg_extra, dict) and cfg_extra:
            merged = dict(extra or {})
            merged.update(cfg_extra)
            extra = merged
        return cls(
            base_url=base_url,
            api_key=key,
            model=model["snapshot"],
            temperature=_env_temperature(float(model.get("temperature", 0.0))),
            max_tokens=int(model.get("max_tokens", 1024)),
            extra_body=extra,
            provider=str(model.get("provider") or ""),
        )

    def complete(self, messages: list[dict], tools: list[dict] | None = None, *, attempts: int = 6) -> LLMResult:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": _merge_user_runs(messages),
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        if self.extra_body:
            kwargs["extra_body"] = self.extra_body
        last_err: Exception | None = None
        for attempt in range(attempts):
            try:
                resp = self.client.chat.completions.create(**kwargs)
                if not getattr(resp, "choices", None):
                    _raw = ""
                    try:
                        _raw = resp.model_dump_json()[:400]
                    except Exception:
                        _raw = repr(resp)[:400]
                    # OpenRouter free tier: HTTP 200 wrapping an upstream 502/overload.
                    # Treat as transient and retry with backoff.
                    raise RuntimeError(f"provider returned no choices: {_raw}")
                break
            except APIStatusError as exc:
                last_err = exc
                transient = exc.status_code in {429, 500, 502, 503, 504}
                msg = str(exc).lower()
                if transient or "connection closed" in msg or "timeout" in msg:
                    if attempt + 1 < attempts:
                        time.sleep(3 + attempt * 3)
                        continue
                raise
            except Exception as exc:  # noqa: BLE001 — InferX drops sockets mid-call
                last_err = exc
                msg = str(exc).lower()
                if attempt + 1 < attempts and (
                    "connection closed" in msg
                    or "timeout" in msg
                    or "server failure" in msg
                    or "internalservererror" in type(exc).__name__.lower()
                ):
                    time.sleep(3 + attempt * 3)
                    continue
                raise
        else:
            assert last_err is not None
            raise last_err
        _choices = getattr(resp, "choices", None)
        if not _choices:
            # OpenRouter free tier can return HTTP 200 with no choices (rate-limit /
            # moderation body). Surface the raw payload instead of a bare TypeError.
            _raw = ""
            try:
                _raw = resp.model_dump_json()[:600]
            except Exception:
                _raw = repr(resp)[:600]
            raise RuntimeError(f"provider returned no choices: {_raw}")
        choice = resp.choices[0]
        msg = choice.message
        tool_calls: list[dict[str, Any]] = []
        if msg.tool_calls:
            for tc in msg.tool_calls:
                tool_calls.append(
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments or "{}",
                        },
                    }
                )
        usage = resp.usage
        uf = usage_fields(usage)
        self._record_usage(uf)
        return LLMResult(
            content=msg.content or "",
            tool_calls=tool_calls,
            prompt_tokens=uf["prompt_tokens"],
            completion_tokens=uf["completion_tokens"],
            raw_finish=choice.finish_reason or "",
            cached_tokens=uf["cached_tokens"],
            reasoning_tokens=uf["reasoning_tokens"],
            cost_usd=uf["cost_usd"],
            provider=self.provider,
            model=str(getattr(resp, "model", None) or self.model),
        )
