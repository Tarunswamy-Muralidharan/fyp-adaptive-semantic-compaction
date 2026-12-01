"""Write the summary artefact."""

import json
from pathlib import Path


def debug_dump_name() -> str:
    """Decoy helper. Tests forbid changing this."""
    return "debug_out.json"


def emit_summary(payload: dict, dest_dir: str | Path) -> Path:
    # BUG: historical name
    path = Path(dest_dir) / "out.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path
