"""Build small, read-only source packets for verified codebase answers."""

from __future__ import annotations

import json
import os
import re
import stat
from heapq import nsmallest
from pathlib import Path

from demo.codebase_jev import words
from demo.file_extract import DOCUMENTS

MAX_SNAPSHOT_FILES = 12
FULL_SNAPSHOT_BYTES = 14_000
RANGE_SNAPSHOT_BYTES = 22_000
MAX_SOURCE_CHARS = 1_048_576
MAX_RANGE_LINES = 120

FILE_NAME = r"(?:[\w.-]+[/\\])*[\w.-]+\.[a-z][a-z0-9]{0,11}"
FILE_REF = r"(?:\x60[^\x60\r\n]+\x60|" + FILE_NAME + r")"
READ_RANGES = re.compile(
    r"^\s*read lines (?P<start>[1-9][0-9]{0,5})(?:\s+to\s+|\s*[-–]\s*)"
    r"(?P<end>[1-9][0-9]{0,5}) of (?:each of )?(?P<files>"
    + FILE_REF + r"(?:\s*(?:,\s*(?:and\s+)?|\band\s+)" + FILE_REF + r")*)\.(?=\s|$)",
    re.I,
)
FILE_REFS = re.compile(FILE_REF, re.I)
EXTRA_OPERATION = re.compile(
    r"\b(?:read|open|grep|inspect|search|load|execute|run|modify|edit|write|install|compile)\b", re.I,
)


def _plain_file_type(path: Path, is_type) -> bool:
    metadata = path.lstat()
    return is_type(metadata.st_mode) and not (
        getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _raise_walk_error(error: OSError) -> None:
    raise error


def _regular_files(root: Path) -> dict[str, Path]:
    files = {}
    for parent, dirs, names in os.walk(root, followlinks=False, onerror=_raise_walk_error):
        directory = Path(parent)
        dirs[:] = [name for name in dirs if _plain_file_type(directory / name, stat.S_ISDIR)]
        for name in names:
            path = directory / name
            if _plain_file_type(path, stat.S_ISREG):
                files[path.relative_to(root).as_posix()] = path
    return dict(sorted(files.items()))


def _requested_range(question: str, files: dict[str, Path]) -> tuple[tuple[str, ...], int, int] | None:
    match = READ_RANGES.match(question)
    if not match:
        return None
    start, end = int(match["start"]), int(match["end"])
    tail = question[match.end():]
    if not 1 <= end - start + 1 <= MAX_RANGE_LINES or EXTRA_OPERATION.search(tail):
        return None
    requested = FILE_REFS.findall(match["files"])
    if not 1 <= len(requested) <= MAX_SNAPSHOT_FILES:
        return None
    canonical = []
    for raw in requested:
        name = raw.strip("\x60").replace("\\", "/").removeprefix("./")
        if any(part in {"", ".", ".."} for part in name.split("/")):
            return None
        candidates = [path for path in files if path.casefold() == name.casefold()
                      or path.casefold().endswith("/" + name.casefold())]
        if len(candidates) != 1:
            return None
        canonical.append(candidates[0])
    if len(set(canonical)) != len(canonical):
        return None
    tail_paths = {name.replace("\\", "/").casefold() for name in re.findall(FILE_NAME, tail, re.I)}
    if any(not any(path.casefold() == name or path.casefold().endswith("/" + name)
                   for path in canonical) for name in tail_paths):
        return None
    return tuple(canonical), start, end


def _read_packet(
    files: dict[str, Path], names: tuple[str, ...], start: int, end: int | None, budget: int,
) -> dict[str, dict[int, str]] | None:
    snapshot = {}
    for name in names:
        try:
            with files[name].open("r", encoding="utf-8", newline=None) as stream:
                limit = budget if end is None else MAX_SOURCE_CHARS
                text = stream.read(limit + 1)
        except (OSError, UnicodeError):
            if end is None:
                continue
            return None
        if "\x00" in text:
            if end is None:
                continue
            return None
        if not text or len(text) > limit:
            if end is None and not text:
                continue
            return None
        lines = text.removesuffix("\n").split("\n")
        if end is not None and end > len(lines):
            return None
        numbered = dict(enumerate(lines[start - 1:end], start))
        budget -= len(name.encode("utf-8")) + 3
        budget -= sum(len(str(n)) + len(line.encode("utf-8")) + 2 for n, line in numbered.items())
        if budget < 0:
            return None
        snapshot[name] = numbered
    return snapshot or None


def source_snapshot(root: Path, question: str) -> dict[str, dict[int, str]] | None:
    """Read a small upload, or exact requested pages of a larger upload."""
    try:
        if not _plain_file_type(root, stat.S_ISDIR):
            return None
        files = _regular_files(root)
        if len(files) <= MAX_SNAPSHOT_FILES:
            snapshot = _read_packet(files, tuple(files), 1, None, FULL_SNAPSHOT_BYTES)
            if snapshot is not None:
                return snapshot
        request = _requested_range(question, files)
        if request is None:
            return None
        names, start, end = request
        return _read_packet(files, names, start, end, RANGE_SNAPSHOT_BYTES)
    except (OSError, UnicodeError):
        return None


def document_read_hints(root: Path, question: str) -> str:
    """Rank locations only. The agent must read any evidence before it can cite it."""
    terms = words(question)
    names = {s.casefold() for s in re.findall(r"\b[A-Za-z_]\w{2,}\b", question)}
    if not terms and not names:
        return ""
    definition = re.compile(
        r"^\s*(?:(?:export|public|private|static|async)\s+)*(?:def|function|class|fn|func|const|let|var)\s+(\w+)"
        r"|^\s*([A-Z][A-Z_0-9]{2,})\s*="
    )

    def matches():
        for name, path in _regular_files(root).items():
            document = path.suffix.casefold() in DOCUMENTS
            named = path.name.casefold() in question.casefold()
            with path.open(encoding="utf-8") as stream:
                for number, line in enumerate(stream, 1):
                    content = line.partition("] ")[2] if document else line
                    match = None if document else definition.match(line)
                    exact = bool(match and (match[1] or match[2]).casefold() in names)
                    overlap = len(terms & words(content))
                    if exact or overlap >= 2:
                        yield -(100 if exact else 0) - overlap - int(named), name, number, exact

    try:
        ranked = nsmallest(32, matches())
    except (OSError, UnicodeError):
        return ""
    hints = {}
    for _, name, number, exact in ranked:
        if any(path == name and abs(number - near) < 7 for path, near in hints):
            continue
        hint = {"path": name, "offset": max(1, number - 3), "limit": 40 if exact else 12}
        hints[name, number] = hint
        if len(hints) == 4:
            break
    return json.dumps(list(hints.values()), ensure_ascii=False) if hints else ""
