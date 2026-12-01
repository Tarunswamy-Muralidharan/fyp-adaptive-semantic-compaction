"""Sandboxed file/shell tools. All paths stay inside the workspace."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

import os as _os

# Page size for read_file. Default unchanged (24_000). Lowering this attacks the
# dominant cost term at INGESTION rather than by compaction after the fact: the
# recency window costs whatever one observation costs, so a smaller page is a
# smaller window with zero risk of dropping a fact.
MAX_READ_CHARS = int(_os.environ.get("ASCC_READ_CHARS", 24_000))
MAX_TOOL_CHARS = 32_000
SHELL_TIMEOUT = 20

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List files and folders under a workspace-relative path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative directory, or '.' for root"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file. Use offset/limit for large files (line-based, 1-indexed).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "offset": {"type": "integer", "description": "First line (1-indexed)", "default": 1},
                    "limit": {"type": "integer", "description": "Max lines to return", "default": 200},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a text file with the given content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace the first occurrence of old_str with new_str in a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_str": {"type": "string"},
                    "new_str": {"type": "string"},
                },
                "required": ["path", "old_str", "new_str"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "grep",
            "description": "Search file contents for a regex. Returns matching lines with paths.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string"},
                    "path": {"type": "string", "description": "File or directory to search", "default": "."},
                    "max_matches": {"type": "integer", "default": 80},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "shell",
            "description": "Run a command in the workspace (python, pytest, dir). No network.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Stop and run the official verifier. Call only when you believe the task is done.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {"type": "string"},
                },
                "required": ["reason"],
            },
        },
    },
]

# Environment constraint applied EQUALLY to every arm (not a task or policy change):
# ASCC_DISABLE_TOOLS=grep removes grep from the spec the model sees and from dispatch.
# Live T22 agents solved the task with one grep and 0 ref reads (6/6 runs), so the
# long-horizon read pattern the policy targets never occurred. T20 forced that pattern
# by making grep useless; this forces it by removing grep.
_DISABLED_TOOLS = {s.strip() for s in os.environ.get("ASCC_DISABLE_TOOLS", "").split(",") if s.strip()}
# ASCC_SHELL_ALLOW=<prefix,...>: when set, shell only runs commands starting with an
# allowed prefix. Closes the leak where an agent emulated grep via `shell grep`.
_SHELL_ALLOW = [s.strip() for s in os.environ.get("ASCC_SHELL_ALLOW", "").split(",") if s.strip()]
TOOL_SCHEMAS = [_t for _t in TOOL_SCHEMAS if _t.get("function", {}).get("name") not in _DISABLED_TOOLS]


class ToolError(Exception):
    def __init__(self, message: str, exit_code: int = 1):
        super().__init__(message)
        self.exit_code = exit_code


def _safe_path(workspace: Path, raw: str) -> Path:
    rel = (raw or ".").replace("\\", "/").lstrip("/")
    if rel.startswith("..") or "/../" in f"/{rel}/":
        raise ToolError("path escapes workspace")
    target = (workspace / rel).resolve()
    root = workspace.resolve()
    if target != root and root not in target.parents:
        raise ToolError("path escapes workspace")
    return target


def _clip(text: str, limit: int = MAX_TOOL_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n...[truncated {len(text) - limit} chars]"


class Toolbelt:
    def __init__(self, workspace: Path):
        self.workspace = workspace.resolve()
        self.handlers: dict[str, Callable[..., str]] = {
            "list_dir": self.list_dir,
            "read_file": self.read_file,
            "write_file": self.write_file,
            "edit_file": self.edit_file,
            "grep": self.grep,
            "shell": self.shell,
            "finish": self.finish,
        }
        for _n in _DISABLED_TOOLS:
            self.handlers.pop(_n, None)

    def dispatch(self, name: str, args: dict[str, Any]) -> tuple[str, int, bool]:
        """Return (output, exit_code, is_finish)."""
        if name == "finish":
            return str(args.get("reason") or "done"), 0, True
        fn = self.handlers.get(name)
        if not fn:
            return f"unknown tool: {name}", 1, False
        try:
            out = fn(**{k: v for k, v in args.items() if k in fn.__code__.co_varnames})
            return _clip(out), 0, False
        except ToolError as exc:
            return str(exc), exc.exit_code, False
        except TypeError as exc:
            return f"bad arguments: {exc}", 1, False
        except Exception as exc:  # noqa: BLE001 — surface tool crashes to the agent
            return f"{type(exc).__name__}: {exc}", 1, False

    def list_dir(self, path: str = ".") -> str:
        target = _safe_path(self.workspace, path)
        if not target.exists():
            raise ToolError(f"not found: {path}")
        if target.is_file():
            return f"FILE {target.relative_to(self.workspace)}"
        rows = []
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            kind = "DIR " if child.is_dir() else "FILE"
            size = child.stat().st_size if child.is_file() else 0
            rel = child.relative_to(self.workspace).as_posix()
            rows.append(f"{kind} {rel} {size}")
        return "\n".join(rows) or "(empty)"

    def read_file(self, path: str, offset: int = 1, limit: int = 200) -> str:
        target = _safe_path(self.workspace, path)
        if not target.is_file():
            raise ToolError(f"not a file: {path}")
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        offset = max(1, int(offset or 1))
        limit = max(1, min(int(limit or 200), 400))
        chunk = lines[offset - 1 : offset - 1 + limit]
        body = "\n".join(f"{i + offset}|{line}" for i, line in enumerate(chunk))
        header = f"{path} lines {offset}-{offset + len(chunk) - 1} of {len(lines)}\n"
        return _clip(header + body, MAX_READ_CHARS)

    def write_file(self, path: str, content: str) -> str:
        target = _safe_path(self.workspace, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content if content is not None else "", encoding="utf-8")
        return f"wrote {path} ({len(content or '')} chars)"

    def edit_file(self, path: str, old_str: str, new_str: str) -> str:
        target = _safe_path(self.workspace, path)
        if not target.is_file():
            raise ToolError(f"not a file: {path}")
        text = target.read_text(encoding="utf-8")
        if old_str not in text:
            raise ToolError("old_str not found")
        target.write_text(text.replace(old_str, new_str, 1), encoding="utf-8")
        return f"edited {path}"

    def grep(self, pattern: str, path: str = ".", max_matches: int = 80) -> str:
        target = _safe_path(self.workspace, path)
        try:
            rx = re.compile(pattern)
        except re.error as exc:
            raise ToolError(f"bad regex: {exc}") from exc
        max_matches = max(1, min(int(max_matches or 80), 200))
        files: list[Path]
        if target.is_file():
            files = [target]
        else:
            files = [p for p in target.rglob("*") if p.is_file() and p.stat().st_size < 8_000_000]
        hits: list[str] = []
        for fp in files:
            try:
                lines = fp.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            rel = fp.relative_to(self.workspace).as_posix()
            for i, line in enumerate(lines, 1):
                if rx.search(line):
                    hits.append(f"{rel}:{i}:{line}")
                    if len(hits) >= max_matches:
                        return "\n".join(hits) + f"\n...[hit cap {max_matches}]"
        return "\n".join(hits) or "(no matches)"

    def shell(self, command: str) -> str:

        if _SHELL_ALLOW and not any(str(command).strip().startswith(a) for a in _SHELL_ALLOW):

            raise ToolError(f"shell command not allowed in this environment: {str(command)[:60]!r}")
        if not command or not command.strip():
            raise ToolError("empty command")
        lowered = command.lower()
        if any(tok in lowered for tok in ("curl ", "wget ", "invoke-webrequest", "ssh ", "ftp ")):
            raise ToolError("network commands are blocked")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(self.workspace) + os.pathsep + env.get("PYTHONPATH", "")
        try:
            proc = subprocess.run(
                command,
                cwd=str(self.workspace),
                shell=True,
                capture_output=True,
                text=True,
                timeout=SHELL_TIMEOUT,
                env=env,
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolError(f"timeout after {SHELL_TIMEOUT}s") from exc
        out = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
        if proc.returncode != 0:
            raise ToolError(_clip(out or f"exit {proc.returncode}"), exit_code=proc.returncode)
        return out or "(no output)"

    def finish(self, reason: str = "") -> str:
        return reason


def parse_args(raw: str) -> dict[str, Any]:
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        return {}


def copy_workspace(src: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache"))
