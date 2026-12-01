"""PONG probe: one 1-token chat call per (model_id, base_url).

Reports whether the family is reachable through the key routing in
harness/llm.py (LLMClient.from_config) and which usage fields the provider
returns (prompt_tokens, completion_tokens, prompt_tokens_details.cached_tokens,
completion_tokens_details.reasoning_tokens, cost, ...). This is the probe the
Week-1 build list asks for; eval/decode_probe.py is the codec probe and is not
a PONG probe.

Usage:
    python -m eval.pong_probe --model codestral-latest --base-url https://api.mistral.ai/v1
    python -m eval.pong_probe --plan analysis/batch_plan.json     # every family in the plan

Writes analysis/pong_probe_<stamp>.json. Keys are never printed; error strings
are redacted against every *_KEY / *_TOKEN / *_SECRET value in the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.env import load_dotenv  # noqa: E402

PING_PROMPT = "Reply with the single word PONG."


def utc_stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def looks_secret(name: str) -> bool:
    """*_KEY / *_SECRET / *_PASSWORD / *_TOKEN, but not counters like ASCC_WATCHDOG_TOKENS."""
    u = name.upper()
    if any(m in u for m in ("KEY", "SECRET", "PASSWORD")):
        return True
    return "TOKEN" in u and not u.endswith("TOKENS")


def _secret_values(env: dict[str, str] | None = None) -> list[str]:
    env = os.environ if env is None else env
    return [v for k, v in env.items() if looks_secret(k) and v and len(v) >= 8]


def redact(text: str, env: dict[str, str] | None = None) -> str:
    """Replace every secret-looking env value inside ``text`` with ***."""
    for v in _secret_values(env):
        text = text.replace(v, "***")
    return text


def make_client(model_id: str, base_url: str, max_tokens: int = 1):
    """Build an LLMClient through the same key routing every arm uses."""
    from harness.llm import LLMClient

    cfg = {
        "model": {
            "snapshot": model_id,
            "base_url": base_url,
            "temperature": 0.0,
            "max_tokens": int(max_tokens),
        }
    }
    return LLMClient.from_config(cfg)


def _to_plain(obj: Any) -> Any:
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump()
        except Exception:  # noqa: BLE001
            pass
    if isinstance(obj, dict):
        return obj
    try:
        return json.loads(json.dumps(obj, default=lambda o: getattr(o, "__dict__", str(o))))
    except Exception:  # noqa: BLE001
        return {"repr": repr(obj)[:200]}


def _flatten_keys(d: Any, prefix: str = "") -> list[str]:
    keys: list[str] = []
    if isinstance(d, dict):
        for k, v in d.items():
            path = f"{prefix}{k}"
            if isinstance(v, dict):
                keys.extend(_flatten_keys(v, path + "."))
            else:
                keys.append(path)
    return sorted(keys)


def ping(
    model_id: str,
    base_url: str,
    *,
    max_tokens: int = 1,
    client_factory: Callable[..., Any] = make_client,
) -> dict[str, Any]:
    """One chat call capped at ``max_tokens`` completion tokens.

    Returns a dict with reachable, latency_s, usage (raw provider usage dict),
    usage_fields (flattened key names), content and finish_reason. On any
    failure reachable=False and error carries a redacted message.
    """
    row: dict[str, Any] = {
        "model_id": model_id,
        "base_url": base_url,
        "reachable": False,
        "latency_s": None,
        "usage": None,
        "usage_fields": [],
        "content": "",
        "finish_reason": "",
        "error": None,
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    t0 = time.time()
    try:
        client = client_factory(model_id, base_url, max_tokens)
        kwargs: dict[str, Any] = {
            "model": client.model,
            "messages": [{"role": "user", "content": PING_PROMPT}],
            "max_tokens": int(max_tokens),
            "temperature": 0.0,
        }
        if getattr(client, "extra_body", None):
            kwargs["extra_body"] = client.extra_body
        resp = client.client.chat.completions.create(**kwargs)
        row["latency_s"] = round(time.time() - t0, 3)
        usage = _to_plain(getattr(resp, "usage", None))
        row["usage"] = usage
        row["usage_fields"] = _flatten_keys(usage)
        choices = getattr(resp, "choices", None) or []
        if choices:
            msg = getattr(choices[0], "message", None)
            row["content"] = str(getattr(msg, "content", "") or "")[:40]
            row["finish_reason"] = str(getattr(choices[0], "finish_reason", "") or "")
        row["reachable"] = bool(usage is not None or choices)
        if not row["reachable"]:
            row["error"] = "no usage and no choices in response"
    except Exception as exc:  # noqa: BLE001
        row["latency_s"] = round(time.time() - t0, 3)
        row["error"] = redact(f"{type(exc).__name__}: {exc}")[:400]
    return row


def families_from_plan(plan_path: Path) -> list[tuple[str, str]]:
    data = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    cells = data["cells"] if isinstance(data, dict) else data
    seen: list[tuple[str, str]] = []
    for c in cells:
        if str(c.get("backend", "llm")) != "llm":
            continue
        fam = (str(c["model_id"]), str(c["base_url"]))
        if fam not in seen:
            seen.append(fam)
    return seen


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", help="model id (snapshot) to ping")
    p.add_argument("--base-url", help="OpenAI-compatible base url")
    p.add_argument("--plan", help="batch plan JSON; pings every llm family in it")
    p.add_argument("--max-tokens", type=int, default=1)
    p.add_argument("--out", help="output path (default analysis/pong_probe_<stamp>.json)")
    args = p.parse_args(argv)

    fams: list[tuple[str, str]] = []
    if args.plan:
        fams = families_from_plan(Path(args.plan))
    if args.model and args.base_url:
        fams.append((args.model, args.base_url))
    if not fams:
        p.error("give --model and --base-url, or --plan")

    rows = [ping(m, b, max_tokens=args.max_tokens) for m, b in fams]
    out = Path(args.out) if args.out else ROOT / "analysis" / f"pong_probe_{utc_stamp()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"stamp": utc_stamp(), "rows": rows}, indent=2), encoding="utf-8")

    for r in rows:
        flag = "reachable  " if r["reachable"] else "UNREACHABLE"
        print(
            f"{flag} {r['model_id']:32} {r['base_url']:40} "
            f"{(r['latency_s'] or 0):6.2f}s fields={','.join(r['usage_fields']) or '-'} "
            f"content={r['content']!r} {('err=' + str(r['error'])) if r['error'] else ''}"
        )
    print(f"wrote {out}")
    return 0 if all(r["reachable"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
