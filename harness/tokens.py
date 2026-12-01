"""Token accounting. Prefer vendor usage; fall back to ~4 chars/token."""

from __future__ import annotations


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def estimate_messages(messages: list[dict]) -> int:
    total = 0
    for msg in messages:
        content = msg.get("content") or ""
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )
        total += estimate_tokens(str(content))
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") if isinstance(tc, dict) else None
            if isinstance(fn, dict):
                total += estimate_tokens(fn.get("arguments") or "")
                total += estimate_tokens(fn.get("name") or "")
            elif hasattr(tc, "function"):
                total += estimate_tokens(getattr(tc.function, "arguments", "") or "")
    return total
