import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compactor.router import classify  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures" / "router_labels.json"


def _samples():
    return json.loads(FIX.read_text(encoding="utf-8"))


def test_router_agreement_at_least_95_percent():
    s = _samples()
    hits = [(x["src"], x["label"], classify(x["tool"], x["text"])) for x in s]
    wrong = [h for h in hits if h[1] != h[2]]
    rate = 1 - len(wrong) / len(hits)
    assert rate >= 0.95, f"agreement {rate:.2f}; wrong: {wrong}"


def test_router_each_class_present():
    s = _samples()
    assert {x["label"] for x in s} >= {"STRUCTURED", "PROSE", "ACK", "LOG", "UNKNOWN"}
