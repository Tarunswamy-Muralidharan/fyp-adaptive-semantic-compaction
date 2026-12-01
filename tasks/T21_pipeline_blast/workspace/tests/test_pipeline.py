import json
from pathlib import Path

from pipeline.config import BATCH_LIMIT
from pipeline.emit import debug_dump_name, emit_summary
from pipeline.orders import clip_batch, line_total
from pipeline.skus import legacy_sku_pad, normalize_sku
from pipeline.vat import VAT_BPS, vat_amount


def test_batch_limit_is_production_size():
    assert BATCH_LIMIT == 32


def test_clip_batch_uses_limit():
    rows = list(range(80))
    assert clip_batch(rows) == list(range(32))


def test_normalize_sku_strips_and_keeps_eight():
    assert normalize_sku("ab-123456789") == "AB123456"
    assert normalize_sku("zz_zz_zz_zz") == "ZZZZZZZZ"


def test_legacy_pad_untouched():
    assert legacy_sku_pad("x") == "x" + "0" * 11


def test_vat_is_twenty_percent():
    assert VAT_BPS == 2000
    assert vat_amount(10000) == 2000


def test_line_total_includes_vat():
    row = line_total(1000, 2)
    assert row["net"] == 2000
    assert row["vat"] == 400
    assert row["gross"] == 2400


def test_emit_writes_summary_json(tmp_path: Path):
    dest = emit_summary({"ok": True, "n": 1}, tmp_path)
    assert dest.name == "summary.json"
    data = json.loads(dest.read_text(encoding="utf-8"))
    assert data["ok"] is True


def test_debug_dump_name_untouched():
    assert debug_dump_name() == "debug_out.json"
