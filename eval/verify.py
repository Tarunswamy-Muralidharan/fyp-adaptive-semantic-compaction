"""Run a task's verify.py against a workspace."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def run_verify(task_dir: Path, workspace: Path) -> tuple[bool, str]:
    script = task_dir / "verify.py"
    if not script.exists():
        return False, "missing verify.py"
    proc = subprocess.run(
        [sys.executable, str(script), str(workspace)],
        capture_output=True,
        text=True,
        timeout=30,
        cwd=str(task_dir),
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode == 0, out
