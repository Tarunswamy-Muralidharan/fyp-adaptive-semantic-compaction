"""Live context notepad for the upload chat.

Collects extracted patterns from uploaded files and mirrors the answering agent's
active context, compacted summary, and removed/retired steps so the UI can show
what ASCC actually knows at each moment and export it as a file.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from demo.codebase_jev import CAMEL, declaration_inventory, words
from demo.file_extract import DOCUMENTS

MAX_FILE_SCAN_BYTES = 300_000
MAX_PATTERNS = 600
MAX_PER_FILE = 40
MAX_HEAD_LINES = 8
MAX_LINES_PER_SECTION = 70
MAX_LINE = 240

DEF_RE = re.compile(
    r"^\s*(?:(?:export|public|private|static|async)\s+)*"
    r"(?:def|class|function|fn|func)\s+([A-Za-z_]\w*)"
)
JSON_FIELD_RE = re.compile(
    r'"([^"]{1,60})"\s*:\s*("[^"]{0,120}"|-?\d+(?:\.\d+)?|true|false|null)'
)
ASSIGN_RE = re.compile(
    r"^\s*(?:export\s+)?(?:const|let|var\s+)?([A-Za-z_][\w.-]*)\s*[:=]\s*([^=][^#]{1,120})$"
)
HEADING_RE = re.compile(r"^\s*(?:#{1,4}\s+\S|\[Page \d+\]|Sheet\s+\d+|\d+[.)]\s+[A-Z])")


def clip(text: str, limit: int = MAX_LINE) -> str:
    line = " ".join(str(text).split())
    return line if len(line) <= limit else line[: limit - 1] + "…"


def _pattern(path: str, number: int, kind: str, name: str, value: str, literal: str = "") -> dict:
    return {
        "path": path,
        "line": number,
        "kind": kind,
        "name": clip(name, 80),
        "value": clip(value),
        "literal": clip(literal, 120),
    }


def label(pattern: dict) -> str:
    if pattern["name"]:
        return f"{pattern['path']}:{pattern['line']} · {pattern['name']} = {pattern['literal'] or pattern['value']}"
    return f"{pattern['path']}:{pattern['line']} · {pattern['value']}"


NAME_WORDS = re.compile(r"[A-Za-z0-9]+")


def _name_terms(name: str) -> set[str]:
    tokens = (word.casefold() for word in NAME_WORDS.findall(CAMEL.sub(" ", name or "")))
    return {word[:-1] if len(word) > 3 and word.endswith("s") else word for word in tokens}


def match_patterns(patterns: list[dict], question: str, limit: int = 8) -> list[dict]:
    """Rank extracted patterns by lexical overlap with the live prompt."""
    terms = words(question or "")
    if not terms:
        return []
    scored = []
    for pattern in patterns:
        text = f"{pattern['path']} {pattern['name']} {pattern['value']}"
        hits = terms & words(text)
        name_hits = terms & _name_terms(pattern["name"])
        exact = 12 if pattern["name"] and re.search(rf"\b{re.escape(pattern['name'])}\b", question, re.I) else 0
        named = 2 if pattern["path"].casefold() in question.casefold() else 0
        literal = 6 if pattern["kind"] == "literal" and (name_hits or exact) else 0
        score = len(hits) + 2 * len(name_hits) + exact + named + literal
        if not (hits or name_hits) or score < 2:
            continue
        scored.append((score, -pattern["line"], pattern))
    scored.sort(key=lambda item: (-item[0], -item[1]))
    return [item[2] for item in scored[:limit]]


def extract_patterns(root: Path, files: list[str], details: list[dict] | None = None) -> dict:
    """Build a bounded, ordered inventory of patterns extracted from the upload."""
    notes = {item["path"]: item.get("notes", []) for item in (details or []) if item.get("path")}
    kinds = {item["path"]: item.get("kind", "Text") for item in (details or []) if item.get("path")}
    patterns: list[dict] = []
    seen: set[tuple[str, int, str]] = set()
    file_info: list[dict] = []
    truncated = False

    literals: dict[str, list] = {}
    for path, facts, _ in declaration_inventory(root):
        literals[path] = list(facts)

    for name in files:
        path = root / name
        kind = kinds.get(name, "Text")
        if path.suffix.casefold() in DOCUMENTS and not kind:
            kind = "Document"
        info = {"path": name, "lines": 0, "chars": 0, "kind": kind, "notes": notes.get(name, []), "partial": False}
        file_patterns: list[dict] = []
        try:
            with path.open(encoding="utf-8", errors="replace") as stream:
                for number, raw in enumerate(stream, 1):
                    info["lines"] += 1
                    info["chars"] += len(raw)
                    if len(file_patterns) >= MAX_PER_FILE and number > MAX_HEAD_LINES:
                        info["partial"] = True
                        continue
                    line = raw.strip()
                    if not line:
                        continue
                    content = line.partition("] ")[2] if kind != "Text" and "] " in line[:40] else line
                    facts: list[dict] = []
                    if name in literals:
                        for item in literals[name]:
                            if item.start <= number <= item.end:
                                facts.append(_pattern(name, item.start, "literal", item.name,
                                                      f"{item.name} = {item.value}", item.value))
                                break
                    if not facts:
                        match = DEF_RE.match(content)
                        if match:
                            facts.append(_pattern(name, number, "definition", match[1], content))
                        else:
                            fields = JSON_FIELD_RE.findall(content)
                            if fields:
                                for key, value in fields[:3]:
                                    facts.append(_pattern(name, number, "field", key, value))
                            else:
                                match = ASSIGN_RE.match(content) if "==" not in content else None
                                if match and not content.startswith(("#", "//", "/*", "*")):
                                    facts.append(_pattern(name, number, "field", match[1], match[2].strip()))
                                elif HEADING_RE.match(content) or any(ch.isdigit() for ch in content):
                                    facts.append(_pattern(name, number, "fact", "", content))
                                elif number <= MAX_HEAD_LINES:
                                    facts.append(_pattern(name, number, "text", "", content))
                    for fact in facts:
                        key = (name, fact["line"], fact["name"])
                        if key in seen:
                            continue
                        seen.add(key)
                        file_patterns.append(fact)
        except (OSError, UnicodeError):
            continue
        file_info.append(info)
        patterns.extend(file_patterns)

    patterns.sort(key=lambda item: (item["path"].casefold(), item["line"]))
    if len(patterns) > MAX_PATTERNS:
        truncated = True
        patterns = patterns[:MAX_PATTERNS]
    return {
        "files": file_info,
        "patterns": patterns,
        "truncated": truncated,
        "text_lines": sum(item["lines"] for item in file_info),
        "text_chars": sum(item["chars"] for item in file_info),
    }


def _limit(lines: list[str], max_lines: int = MAX_LINES_PER_SECTION) -> list[str]:
    if len(lines) <= max_lines:
        return lines
    return lines[:max_lines] + [f"… {len(lines) - max_lines} more lines omitted from the live view"]


def _event_text(event: dict) -> str:
    labels = {"list_dir": "list_dir", "read_file": "read_file", "grep": "grep"}
    tool = labels.get(event.get("tool"), str(event.get("tool", "tool")))
    ok = "ok" if event.get("ok") else "failed"
    return f"{tool}({clip(event.get('label', ''), 100)}) · {ok}"


def _compact_event_text(event: dict) -> str:
    details = ", ".join(f"{key}={value}" for key, value in event.items() if key != "reason")
    return f"{event.get('reason', 'compacted')}" + (f" · {clip(details, 150)}" if details else "")


def _step_text(step, *, removed: bool) -> str:
    args = clip(json.dumps(step.tool_args, ensure_ascii=False), 100) if step.tool_args else ""
    output = clip(step.tool_output, 140)
    size = len(getattr(step, "raw_backup", "") or step.tool_output) if removed else len(step.tool_output)
    prefix = "REMOVED" if removed else "ACTIVE"
    return f"{prefix} {step.tool_name}({args}) · {size:,} chars · {output}"


def _slot_lines(slots) -> list[str]:
    if slots is None:
        return []
    rendered = slots.render().splitlines()
    lines = []
    for heading in ("GOAL:", "ACCEPTANCE:", "RULES:", "CRITICAL_IDS:", "FACTS:",
                    "PATHS:", "LAST_ERROR:", "PLAN_STATUS:", "PROGRESS_LOG:"):
        for line in rendered:
            if line.startswith(heading):
                value = clip(line, 300)
                if value.strip() != heading.strip():
                    lines.append(value)
                break
    return lines


def build_notepad(root: Path, *, extraction: dict, question: str = "", previous: list | None = None,
                  hints: str = "", lookup: dict | None = None, agent: dict | None = None,
                  result: dict | None = None, stage: str = "upload", error: str = "",
                  revision: int = 0) -> dict:
    """Assemble the live notepad snapshot from upload, lookup, agent, and answer state."""
    previous = previous or []
    lookup = lookup or {}
    result = result or {}
    agent = agent or {}
    patterns = extraction.get("patterns", [])
    files = extraction.get("files", [])
    matched_all = match_patterns(patterns, question, limit=len(patterns))
    matched = matched_all[:6]

    state = agent.get("state")
    observed = agent.get("observed") or {}
    events = agent.get("events") or []
    compact_events = list(getattr(state, "compact_events", []) or [])
    steps = list(getattr(state, "steps", []) or [])
    removed_steps = [step for step in steps if getattr(step, "compacted", False)]
    active_steps = [step for step in steps if not getattr(step, "compacted", False)
                    and getattr(step, "kind", "") != "user_nudge"]

    followups = len(previous)
    if result.get("answer") and followups and previous[-1][0] == question:
        followups -= 1

    prompt = []
    if question:
        prompt.append(f"Prompt: {clip(question, 400)}")
        prompt.append(f"Follow-ups in memory: {followups}")
        prompt.append(f"Prompt-matched patterns: {len(matched_all)} of {len(patterns)}")
        for item in matched[:6]:
            prompt.append("  → " + label(item))
    else:
        prompt.append("No prompt yet. Extracted patterns are ready below.")
    if hints:
        prompt.append("Read hints: " + clip(hints, 240))

    active = []
    if lookup.get("answer"):
        active.append(f"Jev quick lookup ({lookup.get('lookup_status', 'answered')}): {clip(lookup['answer'], 400)}")
        for source in lookup.get("sources", []):
            active.append(f"  · {source.get('path')}:{source.get('start')}–{source.get('end')}")
    active.extend(_slot_lines(getattr(state, "slots", None)))
    active.append(f"Observed source lines: {sum(len(lines) for lines in observed.values())} "
                  f"across {len(observed)} files")
    for item in active_steps[-6:]:
        active.append(_step_text(item, removed=False))
    if events:
        active.append("Recent tool calls: " + ", ".join(_event_text(e) for e in events[-6:]))
    if not active:
        active.append("Upload ready — no agent context yet.")

    compacted = []
    summary = getattr(state, "running_summary", "") or ""
    diary = [clip(ln, 220) for ln in summary.splitlines()
             if ln.strip() and not ln.lstrip().startswith("MASK_DIARY")]
    if summary:
        compacted.append("Compacted summary (carried forward):")
        compacted.extend(clip(ln, 300) for ln in summary.splitlines() if ln.strip())
    if compact_events:
        compacted.append(f"Compaction events ({len(compact_events)}):")
        compacted.extend("  · " + _compact_event_text(event) for event in compact_events[:24])
    if not compacted:
        compacted.append("No compaction yet — full context is active.")

    removed = []
    if removed_steps:
        removed.append(f"Retired tool steps ({len(removed_steps)}):")
        removed.extend("  · " + _step_text(step, removed=True) for step in removed_steps[-30:])
    elif diary:
        removed.append(f"Masked from raw window ({len(diary)}):")
        removed.extend("  · " + ln for ln in diary[-30:])
    else:
        removed.append("Nothing removed yet.")
    if extraction.get("truncated"):
        removed.append(f"Pattern inventory capped at {MAX_PATTERNS} entries (larger uploads show a sample).")

    answer_lines = []
    if result.get("answer"):
        answer_lines.append("Answer:")
        answer_lines.extend(clip(ln, 300) for ln in str(result["answer"]).splitlines() if ln.strip())
    if result.get("sources"):
        answer_lines.append("Evidence: " + ", ".join(
            f"{s.get('path')}:{s.get('start')}–{s.get('end')}" for s in result["sources"][:16]))
    if result or lookup:
        details = [f"stage={stage}", f"model_calls={result.get('model_calls', 0)}",
                   f"compactions={result.get('compactions', len(compact_events))}",
                   f"jev_calls={result.get('jev_calls', lookup.get('jev_calls', 0))}",
                   f"jev_tokens={result.get('jev_tokens', lookup.get('jev_tokens', 0))}"]
        if result.get("review_status"):
            details.append(f"review={result['review_status']}")
            if result.get("review_reason"):
                details.append(f"reason={result['review_reason']}")
            if result.get("review_score") is not None:
                details.append(f"score={result['review_score']}")
        answer_lines.append(" · ".join(details))
    if error:
        answer_lines.append(f"Error: {clip(error, 300)}")
    if not answer_lines:
        answer_lines.append("No answer yet.")

    return {
        "version": 1,
        "stage": stage,
        "revision": revision,
        "question": question,
        "error": error,
        "files": files,
        "patterns": patterns,
        "totals": {
            "files": len(files),
            "extracted_lines": extraction.get("text_lines", 0),
            "extracted_chars": extraction.get("text_chars", 0),
            "patterns": len(patterns),
            "matched": len(matched_all),
            "active_lines": sum(len(lines) for lines in observed.values()),
            "facts": len(getattr(getattr(state, "slots", None), "facts", []) or []),
            "compactions": len(compact_events),
            "removed_steps": len(removed_steps) or len(diary),
        },
        "sections": {
            "prompt": _limit(prompt),
            "active": _limit(active),
            "compacted": _limit(compacted),
            "removed": _limit(removed),
            "answer": _limit(answer_lines),
        },
    }
