"""Line-level keep for observation masking. Not LLMLingua; no extra model."""

from __future__ import annotations

import re

# High-signal lines we copy through when masking a bulky tool dump.
SIGNAL_RE = re.compile(
    r"harbor\s*[:=]|next_packet|\{\{[A-Z0-9]{4}\}\}|desk_seal="
    r"|\bERROR\b|\bFAILED\b|Traceback|request_id=|endpoint="
    r"|PROGRESS:|ticket|BATCH_LIMIT|VAT_BPS|normalize_sku|summary\.json"
    r"|p\d{2}\s*[=:][A-Z0-9]{4}|QUESTION_ID|ANSWER\s*[=:]|\bQ\d+\s*[=:]|NEXT=",
    re.I,
)


def extractive_keep(
    text: str, exit_code: int = 0, max_chars: int = 1600, anchors: list | None = None,
    plain: bool = False,
) -> str:
    """Keep headers, signal lines, a short tail, and any ANCHOR-bearing line.

    Anchors are the values of facts harvested from this observation. Without them
    the extract can silently drop the very line the fact came from: on T30 the
    ANSWER= line was absent from every extract under a 4000-char budget, so the
    agent re-read the same four files 69 times because the answer genuinely was
    not there (trajectories/T30_C4_llm_s0_20260909T073959Z). Anchor lines are
    emitted first and are never truncated away.
    """
    raw = text or ""
    lines = raw.splitlines()
    if not lines:
        return f"<tool_result truncated: exit={exit_code}, 0 chars>"
    if len(raw) <= max_chars and len(lines) <= 24:
        return raw
    keep_idx: set[int] = set()
    for i in range(min(5, len(lines))):
        keep_idx.add(i)
    year = re.compile(r"\b(1[5-9]\d{2}|20\d{2})\b")
    proper = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
    for i, ln in enumerate(lines):
        if SIGNAL_RE.search(ln) or year.search(ln) or proper.search(ln):
            keep_idx.add(i)
    for i in range(max(0, len(lines) - 2), len(lines)):
        keep_idx.add(i)
    anchor_vals = [str(a).split(":", 1)[-1].strip() for a in (anchors or [])]
    anchor_vals = [v for v in anchor_vals if len(v) >= 2]
    a_idx = {i for i, ln in enumerate(lines) if any(v in ln for v in anchor_vals)}
    keep_idx.update(a_idx)
    a_text = "\n".join(lines[i] for i in sorted(a_idx))
    body = [lines[i] for i in sorted(keep_idx) if i not in a_idx]
    out = "\n".join(body)
    room = max(0, max_chars - len(a_text))
    if len(out) > room:
        out = out[:room] + "…"
    if a_text:
        out = a_text + ("\n" + out if out else "")
    if plain:
        # Direction B: the header announces truncation ("kept=12/166") and may be what
        # triggers the re-read loop. Render kept lines as if they were the file.
        return out
    return (
        f"<extractive keep exit={exit_code} kept={len(keep_idx)}/{len(lines)} "
        f"src_chars={len(raw)}>\n{out}"
    )


def sketch(path: str, exit_code: int, n_chars: int, facts: list[str]) -> str:
    """Path + harvested facts only. Smaller than extractive keep."""
    fact_s = " | ".join(facts[:16]) if facts else "(none)"
    return (
        f"<sketch exit={exit_code} path={path or '?'} src_chars={n_chars} "
        f"facts={fact_s}>"
    )


def redundant_cover_stub(facts: list[str]) -> str:
    """Shorter than a sketch when another dump already covers these facts."""
    fact_s = " | ".join(facts[:16]) if facts else "(none)"
    return f"<redundant cover of {fact_s}>"


def unique_cover_indices(fact_sets: list) -> list[int]:
    """Minimum hitting-set of dumps whose fact keys cover the union.

    Tie-break toward later indices (more recent dumps).
    """
    sets = [frozenset(s or ()) for s in fact_sets]
    n = len(sets)
    universe: set[str] = set()
    for s in sets:
        universe |= s
    if n == 0 or not universe:
        return []

    if n <= 18:
        best_size = n + 1
        best: list[int] = list(range(n))
        best_recency = -1
        for mask in range(1, 1 << n):
            size = mask.bit_count()
            if size > best_size:
                continue
            cov: set[str] = set()
            idxs: list[int] = []
            recency = 0
            for i in range(n):
                if mask >> i & 1:
                    cov |= sets[i]
                    idxs.append(i)
                    recency += i
            if universe <= cov and (
                size < best_size or (size == best_size and recency > best_recency)
            ):
                best_size = size
                best = idxs
                best_recency = recency
        return best

    remaining = set(universe)
    chosen: list[int] = []
    used = [False] * n
    while remaining:
        best_i = -1
        best_g = 0
        for i, s in enumerate(sets):
            if used[i]:
                continue
            gained = len(s & remaining)
            if gained > best_g or (gained == best_g and gained > 0 and i > best_i):
                best_g = gained
                best_i = i
        if best_i < 0 or best_g == 0:
            break
        used[best_i] = True
        chosen.append(best_i)
        remaining -= sets[best_i]
    return chosen


_QKEY = re.compile(r"^Q(\d+)$", re.I)
_PACKET = re.compile(r"^p(\d{2})\.md$", re.I)


def dump_supports_fact(blob: str, fact: str, path: str = "") -> bool:
    """True if this tool dump is evidence for `fact`, not a cross-question rumour.

    A later harvest may mark an earlier dump covered only when the dump is
    *about* that fact (QUESTION_ID / ANSWER= / packet path / CLUE_FOR).
    Substring hits on other-question rumours do not count.
    """
    if ":" not in (fact or ""):
        return False
    key, val = fact.split(":", 1)
    key = key.strip()
    val = val.strip()
    if not val or len(val) < 2:
        return False
    blob = blob or ""
    path = (path or "").replace("\\", "/")

    qm = _QKEY.match(key)
    if qm:
        n = int(qm.group(1))
        qn = f"Q{n}"
        if re.search(rf"(?:^|\|)ANSWER={re.escape(val)}(?:\b|$)", blob, re.M):
            if re.search(rf"QUESTION_ID\s*[=:]\s*{qn}\b", blob, re.I):
                return True
            if re.search(rf"(?:^|/)[qce]{n:02d}\.md$", path):
                return True
            return False
        if re.search(rf"QUESTION_ID\s*[=:]\s*{qn}\b", blob, re.I) and val in blob:
            return True
        if re.search(rf"CLUE_FOR\s*[=:]\s*{qn}\b", blob, re.I):
            return True
        if re.search(rf"(?:^|/)[qce]{n:02d}\.md$", path) and val in blob:
            return True
        return False

    if key.lower().endswith(".next"):
        return val in blob or val in path

    pm = _PACKET.match(key)
    if pm:
        if path.endswith(key) or path.endswith("packets/" + key):
            return True
        return "{{" + val + "}}" in blob

    if key == "const":
        # const:<file>:<NAME>:<value> -- supported only by a dump OF that file that
        # contains the `NAME = value` line itself (line-number prefix tolerated).
        parts = val.split(":", 2)
        if len(parts) != 3:
            return False
        fname, name, value = (x.strip() for x in parts)
        if not (path == fname or path.endswith("/" + fname)):
            return False
        return re.search(
            rf"^(?:\d+\|)?{re.escape(name)}\s*=\s*{re.escape(value)}\s*$", blob, re.M
        ) is not None

    return False


def invertibility_ok(compacted: str, facts: list[str]) -> bool:
    """True if every fact token still appears in compacted text or is empty."""
    blob = compacted or ""
    for fact in facts:
        val = fact.split(":", 1)[-1] if ":" in fact else fact
        if val and val not in blob:
            return False
    return True
