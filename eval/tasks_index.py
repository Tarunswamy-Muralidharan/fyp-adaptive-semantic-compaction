from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"


@dataclass
class TaskSpec:
    id: str
    dir: Path
    workspace: Path
    prompt: str
    goal: str
    acceptance: str


def load_task(task_id: str) -> TaskSpec:
    matches = sorted(TASKS.glob(f"{task_id}_*"))
    if not matches:
        # allow exact folder
        direct = TASKS / task_id
        if direct.is_dir():
            matches = [direct]
    if not matches:
        raise FileNotFoundError(f"no task folder for {task_id}")
    folder = matches[0]
    meta = yaml.safe_load((folder / "task.yaml").read_text(encoding="utf-8"))
    prompt = (folder / "prompt.md").read_text(encoding="utf-8")
    return TaskSpec(
        id=meta["id"],
        dir=folder,
        workspace=folder / "workspace",
        prompt=prompt,
        goal=meta["goal"],
        acceptance=meta["acceptance"],
    )


def all_task_ids() -> list[str]:
    ids = []
    for folder in sorted(TASKS.iterdir()):
        if (folder / "task.yaml").exists():
            ids.append(yaml.safe_load((folder / "task.yaml").read_text(encoding="utf-8"))["id"])
    return ids
