"""Regression checks for unavailable and uncertain Jev reviews."""

import io
import json

import pytest

from demo import codebase_review


@pytest.mark.parametrize(
    ("choice", "probability", "status", "reason"),
    [
        ("supported", 0.95, "accepted", "passed"),
        ("supported", 0.60, "retry", "weak_support"),
        ("material_error", 0.91, "retry", "material_error"),
        ("supported", float("nan"), "unavailable", "review_response"),
        ("unrecognized", 0.99, "unavailable", "review_response"),
    ],
)
def test_review_requires_a_supported_verdict(monkeypatch, choice, probability, status, reason):
    question = "What is the limit?"
    draft = "The limit is 3 (settings.py:1)."
    observed = ["settings.py:\n1|LIMIT = 3"]

    def urlopen(request, timeout):
        payload = json.loads(request.data)
        assert payload["state"] == {"question": question, "draft": draft, "observed_source": observed}
        assert 0 < timeout <= 5
        return io.BytesIO(json.dumps({
            "data": {"answers": {"review": {"choice": choice, "probabilities": {choice: probability}}}},
            "usage": {"input_tokens": 120, "output_tokens": 18, "cost": 0.0001},
        }).encode())

    monkeypatch.setattr(codebase_review, "urlopen", urlopen)
    result = codebase_review.review_answer("test", question, draft, observed)
    assert (result.status, result.reason) == (status, reason)
    assert (result.calls, result.tokens, result.cost) == (1, 138, 0.0001)
    assert result.feedback == (codebase_review.REPAIR_FEEDBACK if status == "retry" else "")


def test_review_does_not_approve_a_truncated_evidence_set(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Oversized source should not be submitted for review")

    monkeypatch.setattr(codebase_review, "urlopen", unexpected)
    observations = ["x" * (codebase_review.REVIEW_MAX_SOURCE_CHARS + 1)]
    result = codebase_review.review_answer("test", "question", "answer", observations)
    assert (result.status, result.reason, result.calls) == ("unavailable", "review_budget", 0)


def test_review_provider_timeout_is_unavailable(monkeypatch):
    def timeout(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(codebase_review, "urlopen", timeout)
    result = codebase_review.review_answer("test", "question", "answer", ["observed"])
    assert (result.status, result.reason, result.calls) == ("unavailable", "review_provider", 1)
