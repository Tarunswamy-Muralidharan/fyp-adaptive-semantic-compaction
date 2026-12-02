"""Load .env files and YAML config."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_dotenv(*, repo_only: bool = False) -> None:
    paths = [ROOT / ".env"]
    if not repo_only:
        paths.append(Path(r"C:\Users\tmswa\Projects\zenmux-test\.env"))
    for path in paths:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    """Recursive dict merge: keys in `over` win; nested dicts merge; other values replace."""
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def resolve_config_overlay() -> Path | None:
    """Path named by ASCC_CONFIG (per-model overlay such as configs/model_gpt41mini.yaml).

    Relative paths resolve against the repo root, then the current directory.
    Returns None when the variable is unset or empty.
    """
    raw = (os.environ.get("ASCC_CONFIG") or "").strip()
    if not raw:
        return None
    p = Path(raw)
    if p.is_absolute():
        return p
    root_rel = ROOT / p
    return root_rel if root_rel.exists() else p


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load the experiment config.

    Precedence (2026-09-18):
      1. `path` argument (eval/run.py --config) if given, exactly as before;
      2. else ASCC_CONFIG=<yaml>: configs/default.yaml with that file deep-merged over
         it, so a per-model overlay may carry only a `model:` block. Keys the overlay
         sets explicitly (model.snapshot, model.base_url) win over ASCC_MODEL /
         ASCC_BASE_URL, because the overlay is the more specific statement of which
         family runs; the env vars still fill anything the overlay leaves unset;
      3. else configs/default.yaml with ASCC_MODEL / ASCC_BASE_URL overriding, byte-
         identical to the historical behaviour.
    """
    overlay_path = None if path is not None else resolve_config_overlay()
    cfg_path = path or (ROOT / "configs" / "default.yaml")
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    overlay_model: dict[str, Any] = {}
    if overlay_path is not None:
        overlay = yaml.safe_load(overlay_path.read_text(encoding="utf-8")) or {}
        if not isinstance(overlay, dict):
            raise ValueError(f"ASCC_CONFIG {overlay_path} must be a YAML mapping")
        data = _deep_merge(data or {}, overlay)
        overlay_model = dict(overlay.get("model") or {})
        data["config_overlay"] = str(overlay_path)
    model = data.setdefault("model", {})
    if os.environ.get("ASCC_MODEL") and "snapshot" not in overlay_model:
        model["snapshot"] = os.environ["ASCC_MODEL"]
    if os.environ.get("ASCC_BASE_URL") and "base_url" not in overlay_model:
        model["base_url"] = os.environ["ASCC_BASE_URL"]
    if model.get("snapshot") in (None, "unset"):
        model["snapshot"] = os.environ.get("ASCC_MODEL") or "Qwen3.6-35B-A3B-fp8-no-thinking"
    if model.get("provider") in (None, "unset"):
        model["provider"] = "inferx"
    model.setdefault(
        "base_url",
        os.environ.get("ASCC_BASE_URL") or "https://model.inferx.net/endpoints/v1",
    )
    model.setdefault("temperature", 0.0)
    model.setdefault("max_tokens", 1024)
    return data
