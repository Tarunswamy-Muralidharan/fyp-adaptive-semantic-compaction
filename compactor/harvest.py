"""Schema-free neural fact extractor (C4N).

This is the P1 ablation: same C4 control laws, different recogniser.
The prompt is schema-free on purpose. We do not mention ANSWER=, harbor,
or {{SEAL}}. First prompt is frozen — do not tune it to force a pass.

Extractor tokens count as compressor tokens.
"""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

from harness.tokens import estimate_tokens

# v1 = first frozen prompt (collapse documented). v2/v3 = honest iterations,
# still schema-free (no ANSWER= / harbor / {{SEAL}} instructions).
EXTRACT_PROMPTS = {
    "v1": (
        "You extract durable facts from one tool observation of a long-horizon agent.\n"
        "A durable fact is a concrete identifier, answer, seal, path, or pointer the "
        "agent must remember if this dump is deleted.\n"
        "Copy values verbatim. Do not invent. Ignore filler and rumours about other files.\n"
        "If nothing durable was established, return an empty list.\n"
        "Reply with JSON only: {\"facts\":[{\"key\":\"short-key\",\"value\":\"verbatim\"}]}\n"
        "Keys should be short stable names (file stem, question id if the dump states one, "
        "or a noun). Values must appear in the observation."
    ),
    "v2": (
        "You extract durable facts from one tool observation of a long-horizon agent.\n"
        "Prefer the unique payload this file was written to carry: a short answer, "
        "a unique code, or a next-file pointer. Do not extract the question text, "
        "titles, or values that repeat many times as padding.\n"
        "If several candidate codes appear, keep only those that look unique to this "
        "dump, not a list of similar marks.\n"
        "Copy values verbatim. Do not invent. Empty list if nothing durable.\n"
        "JSON only: {\"facts\":[{\"key\":\"short-key\",\"value\":\"verbatim\"}]}\n"
        "If the dump names a question id, use that id as the key."
    ),
    "v3": (
        "One observation. Return at most two facts.\n"
        "A fact is a short unique payload (name, year, place, or 4-character code) "
        "that would be lost if this dump vanished. Not a question. Not a filename. "
        "Not a repeated padding token.\n"
        "JSON only: {\"facts\":[{\"key\":\"id\",\"value\":\"verbatim\"}]} or {\"facts\":[]}.\n"
        "Values must occur in the observation."
    ),
}
EXTRACT_PROMPT = EXTRACT_PROMPTS["v1"]


class ExtractClient(Protocol):
    def complete(self, messages: list[dict], tools: list | None = None) -> Any: ...


def parse_facts_json(text: str) -> list[tuple[str, str]]:
    raw = (text or "").strip()
    if not raw:
        return []
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return []
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return []
    rows = data.get("facts") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    out: list[tuple[str, str]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = str(row.get("key") or "").strip()[:40]
        val = str(row.get("value") or "").strip()[:80]
        if key and val:
            out.append((key, val))
    return out[:8]


class NeuralHarvester:
    def __init__(self, client: ExtractClient, prompt_id: str = "v1"):
        self.client = client
        self.prompt_id = prompt_id if prompt_id in EXTRACT_PROMPTS else "v1"
        self.prompt = EXTRACT_PROMPTS[self.prompt_id]

    def extract(self, name: str, path: str, blob: str) -> tuple[list[tuple[str, str]], int, int]:
        text = blob or ""
        if len(text) < 20:
            return [], 0, 0
        clipped = text[:3500]
        user = f"tool={name} path={path or '?'}\n---\n{clipped}"
        messages = [
            {"role": "system", "content": self.prompt},
            {"role": "user", "content": user},
        ]
        result = self.client.complete(messages, tools=None)
        content = getattr(result, "content", "") or ""
        pt = int(getattr(result, "prompt_tokens", 0) or 0) or estimate_tokens(user)
        ct = int(getattr(result, "completion_tokens", 0) or 0) or estimate_tokens(content)
        facts = parse_facts_json(content)
        # Refuse values that do not appear in the dump (invented).
        facts = [(k, v) for k, v in facts if v in text]
        return facts, pt, ct
