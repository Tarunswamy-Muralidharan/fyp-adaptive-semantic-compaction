"""LLM summariser used by C2/C3/C4 strong. Tokens counted honestly."""

from __future__ import annotations

from harness.llm import LLMClient
from harness.tokens import estimate_tokens

from .policies import GENERIC_SUMMARY_PROMPT


class LLMSummariser:
    def __init__(self, client: LLMClient):
        self.client = client

    def summarise(self, text: str) -> tuple[str, int, int]:
        clipped = text[:14_000]
        messages = [
            {"role": "system", "content": GENERIC_SUMMARY_PROMPT},
            {"role": "user", "content": clipped},
        ]
        result = self.client.complete(messages, tools=None)
        summary = (result.content or "").strip() or clipped[:1500]
        pt = result.prompt_tokens or estimate_tokens(clipped)
        ct = result.completion_tokens or estimate_tokens(summary)
        return summary[:4000], pt, ct
