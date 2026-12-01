"""Per-model config files (configs/model_<id>.yaml) and the Week-1 pre-registrations.

Guards for the 2026-09-18 Week-1 item: every model config is a copy of configs/default.yaml
in which only the `model` block differs (plus an informational `model_notes` block), the
default code path is unchanged, and each PREREG_<track>_20260918.md carries the sections
the programme requires.
"""

from pathlib import Path
import sys

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.env import load_config  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ROOT / "configs"
ANALYSIS = ROOT / "analysis"

MODEL_FILES = {
    "model_codestral.yaml": ("codestral-latest", "https://api.mistral.ai/v1"),
    "model_gpt-4.1-mini.yaml": ("openai/gpt-4.1-mini", "https://openrouter.ai/api/v1"),
    "model_deepseek-v3.2.yaml": ("deepseek/deepseek-v3.2", "https://openrouter.ai/api/v1"),
    "model_claude-haiku-4.5.yaml": ("anthropic/claude-haiku-4.5", "https://openrouter.ai/api/v1"),
    "model_gemini-2.5-flash.yaml": ("google/gemini-2.5-flash", "https://openrouter.ai/api/v1"),
}

PREREG_FILES = ["PREREG_A_20260918.md", "PREREG_B_20260918.md", "PREREG_C_20260918.md", "PREREG_D_20260918.md"]
PREREG_SECTIONS = ["## 1. Claim", "## 3. Cells", "## 4. Predictions", "kill criteria", "## 6. Statistical tests", "## 7. Budget", "## 8. Artifacts"]
NO_UNLISTED = "No number may be reported from a run not listed in this file."


def _load(name: str) -> dict:
    return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def default_cfg() -> dict:
    return _load("default.yaml")


@pytest.mark.parametrize("name", sorted(MODEL_FILES))
def test_model_block_is_the_only_changed_block(name: str, default_cfg: dict):
    cfg = _load(name)
    assert set(cfg) == set(default_cfg) | {"model_notes"}, f"{name}: unexpected top-level keys"
    for key in default_cfg:
        if key == "model":
            continue
        assert cfg[key] == default_cfg[key], f"{name}: block '{key}' differs from default.yaml"


@pytest.mark.parametrize("name", sorted(MODEL_FILES))
def test_model_block_shape(name: str):
    snapshot, base_url = MODEL_FILES[name]
    model = _load(name)["model"]
    assert model["snapshot"] == snapshot
    assert model["base_url"] == base_url
    assert model["temperature"] == 0.0 and isinstance(model["temperature"], float)
    assert isinstance(model["max_tokens"], int) and model["max_tokens"] in (1024, 4096)
    assert isinstance(model["extra_body"], dict)
    assert model["provider"] == ("mistral" if "mistral.ai" in base_url else "openrouter")
    if "openrouter.ai" in base_url:
        assert model["extra_body"].get("usage") == {"include": True}


@pytest.mark.parametrize("name", sorted(MODEL_FILES))
def test_model_notes_and_price_placeholder(name: str):
    notes = _load(name)["model_notes"]
    assert notes["prompt"] == "v2"
    assert notes["tool_shim"] == "required"
    assert isinstance(notes["known_quirks"], list) and notes["known_quirks"]
    price = notes["price_usd_per_million"]
    for key in ("input", "output", "cached_input"):
        assert key in price  # placeholder (None) until analysis/price_ledger.json exists
    assert "source" in price
    assert notes["tier"] in ("minimum", "full")


def test_gemini_is_probe_gated():
    cfg = _load("model_gemini-2.5-flash.yaml")
    assert cfg["model_notes"]["status"] == "probe-gated"
    assert cfg["model"]["extra_body"]["reasoning"]["max_tokens"] == 0


@pytest.mark.parametrize("name", sorted(MODEL_FILES))
def test_load_config_with_explicit_path(name: str, monkeypatch):
    monkeypatch.delenv("ASCC_MODEL", raising=False)
    monkeypatch.delenv("ASCC_BASE_URL", raising=False)
    cfg = load_config(CONFIGS / name)
    snapshot, base_url = MODEL_FILES[name]
    assert cfg["model"]["snapshot"] == snapshot
    assert cfg["model"]["base_url"] == base_url
    assert cfg["model"]["temperature"] == 0.0


def test_default_code_path_unchanged(monkeypatch, default_cfg):
    """With no env override, load_config() still resolves configs/default.yaml's model block."""
    monkeypatch.delenv("ASCC_MODEL", raising=False)
    monkeypatch.delenv("ASCC_BASE_URL", raising=False)
    monkeypatch.delenv("ASCC_CONFIG", raising=False)
    cfg = load_config()
    assert cfg["model"]["snapshot"] == default_cfg["model"]["snapshot"]
    assert cfg["model"]["base_url"] == default_cfg["model"]["base_url"]
    assert "model_notes" not in cfg


def test_readme_models_documents_ascc_config_and_every_file():
    text = (CONFIGS / "README_models.md").read_text(encoding="utf-8")
    assert "ASCC_CONFIG" in text
    for name in MODEL_FILES:
        assert name in text, f"README_models.md does not mention {name}"
    assert "ASCC_PROMPT=v2" in text and "ASCC_TOOL_SHIM=1" in text


@pytest.mark.parametrize("name", PREREG_FILES)
def test_prereg_has_required_sections(name: str):
    text = (ANALYSIS / name).read_text(encoding="utf-8")
    for section in PREREG_SECTIONS:
        assert section.lower() in text.lower(), f"{name}: missing section '{section}'"
    assert NO_UNLISTED in text
    assert "odds" in text.lower()
    assert "| min |" in text or "min" in text  # minimum / full budget tiers


@pytest.mark.parametrize("name", PREREG_FILES)
def test_prereg_references_model_configs_or_track_model(name: str):
    text = (ANALYSIS / name).read_text(encoding="utf-8")
    assert "configs/model_" in text
    assert "FOUR_TRACK_PROGRAM_20260918.md" in text
