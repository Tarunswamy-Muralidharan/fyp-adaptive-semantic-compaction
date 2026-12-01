"""Text-class router for the method table (analysis/ADAPTIVE_PLAN.md §4).

classify(tool_name, text) -> one of ACK, STRUCTURED, PROSE, LOG, UNKNOWN. No model call.
The class decides which compaction method a page may receive once it leaves the raw window:
STRUCTURED -> harvest-and-free (M1) or clip; PROSE -> sentence stub (M2) / LLM summary (M3);
ACK -> drop (M4); LOG -> clip with anchored lines; UNKNOWN -> clip (M6).

Order of tests (first hit wins):
  1. ACK by tool or by a short "wrote/edited ..." line.
  2. STRUCTURED by *character* share of key=value / {{token}} / def-class lines (>= 30%), or
     >= 3 def/class lines, or >= 3 brace-token lines.
  3. PROSE when natural sentences cover >= 60% of the characters AND lexical diversity is
     >= 0.30 (filler like "notes notes notes" fails diversity).
  4. STRUCTURED by planted markers (>= 2 lines of the form UPPER_KEY=value).
  5. LOG by timestamp / level tokens on >= 30% of lines.
  6. UNKNOWN.
"""
from __future__ import annotations

import re

ACK, STRUCTURED, PROSE, LOG, UNKNOWN = "ACK", "STRUCTURED", "PROSE", "LOG", "UNKNOWN"

_LINE_PREFIX = re.compile(r"^\d+\|")
_HEADER = re.compile(r"^\S+ lines \d+-\d+ of \d+$")
_KV = re.compile(r"^\s*[A-Za-z_][\w.\-]*\s*=\s*\S")
_MARKER = re.compile(r"^[A-Z_]{3,}\s*=")
_BRACE = re.compile(r"\{\{[^}]{2,12}\}\}")
_DEF = re.compile(r"^\s*(def|class)\s+\w+|^\s*(import|from)\s+\w+")
_LOGLINE = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}|\d{2}:\d{2}:\d{2}|\[?(ERROR|WARN|WARNING|INFO|DEBUG|FATAL)\]?\b)")
_ACK_START = re.compile(r"^(wrote|edited|applied|created|deleted|finished|ok\b)", re.I)
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]+")


def _lines(text: str) -> list[str]:
    out = []
    for ln in (text or "").splitlines():
        ln = _LINE_PREFIX.sub("", ln).rstrip()
        if ln.strip():
            out.append(ln)
    return out


def _sentence_chars(body: list[str]) -> int:
    total = 0
    for ln in body:
        for seg in _SENT_SPLIT.split(ln):
            seg = seg.strip()
            if len(seg.split()) >= 7 and seg[-1:] in ".!?\")":
                symbols = sum(1 for ch in seg if ch in "={}|<>[]#$%^&*;")
                if symbols <= max(2, len(seg) // 40):
                    total += len(seg)
    return total


def _diversity(body: list[str]) -> float:
    words = [w.lower() for ln in body for w in _WORD.findall(ln)]
    if len(words) < 20:
        return 1.0
    return len(set(words)) / len(words)


def classify(tool_name: str, text: str) -> str:
    t = text or ""
    if tool_name in {"write_file", "edit_file", "finish"}:
        return ACK
    if len(t) < 200 and _ACK_START.match(t.strip()):
        return ACK
    lines = _lines(t)
    if not lines:
        return ACK if len(t) < 200 else UNKNOWN
    body = lines[1:] if _HEADER.match(lines[0]) else lines
    if not body:
        return UNKNOWN
    nb = len(body)
    chars = sum(len(ln) for ln in body) or 1
    kv_chars = sum(len(ln) for ln in body if _KV.match(ln))
    brace_lines = sum(1 for ln in body if _BRACE.search(ln))
    brace_chars = sum(len(ln) for ln in body if _BRACE.search(ln))
    def_lines = sum(1 for ln in body if _DEF.match(ln))
    def_chars = sum(len(ln) for ln in body if _DEF.match(ln))
    if (kv_chars + brace_chars + def_chars) / chars >= 0.30 or def_lines >= 3 or brace_lines >= 3:
        return STRUCTURED
    if _sentence_chars(body) / chars >= 0.60 and _diversity(body) >= 0.30:
        return PROSE
    if sum(1 for ln in body if _MARKER.match(ln)) >= 2:
        return STRUCTURED
    if sum(1 for ln in body if _LOGLINE.match(ln)) / nb >= 0.30:
        return LOG
    return UNKNOWN


__all__ = ["classify", "ACK", "STRUCTURED", "PROSE", "LOG", "UNKNOWN"]
