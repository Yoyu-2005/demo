"""Provider behaviour with a fake Gemini client. No test ever calls the real API."""

import json
from types import SimpleNamespace

import pytest

from app.ai.gemini import RETRIES, GeminiProvider
from app.ai.mock import MockProvider
from app.ai.provider import FallbackProvider, get_provider
from app.core.config import get_settings
from app.seed import sample_docs


class FakeClient:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0
        self.models = self

    def generate_content(self, **kwargs):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(text=outcome)


def gemini(*outcomes):
    sleeps = []
    client = FakeClient(*outcomes)
    return GeminiProvider("key", "model", client=client, sleep=sleeps.append), client, sleeps


def field(value, confidence=0.9):
    return {"value": value, "confidence": confidence}


INVOICE_JSON = json.dumps(
    {
        "garage_name": field("Garage"),
        "invoice_number": field(None, 0.8),
        "invoice_date": field("not a date"),
        "vehicle_reg": field("KA01AB1234", 1.4),
        "customer_name": field("Priya"),
        "line_items": {"value": [{"description": "Bumper", "category": "PLASTIC", "amount": 20000.505}],
                       "confidence": 0.8},
        "total": field(20000.505),
    }
)  # fmt: skip


def test_structured_extraction_is_normalised():
    provider, _, _ = gemini(INVOICE_JSON)

    result = provider.extract_document(b"%PDF-", "application/pdf", "REPAIR_INVOICE")

    assert result.fields["total_paise"] == 2_000_051
    assert result.fields["line_items"][0]["amount_paise"] == 2_000_051
    assert result.fields["invoice_date"] is None and result.confidence["invoice_date"] == 0.0
    assert result.confidence["vehicle_reg"] == 1.0
    assert result.min_confidence == 0.0


def test_retries_twice_with_backoff_then_succeeds():
    provider, client, sleeps = gemini(TimeoutError(), "", "  Plain explanation. ")

    assert provider.explain_decision({}, [], "en") == "Plain explanation."
    assert client.calls == RETRIES + 1 and sleeps == [1, 2]


def test_fallback_to_mock_after_repeated_failure():
    provider, client, _ = gemini(*[ConnectionError()] * 3)
    wrapped = FallbackProvider(provider, MockProvider("nowhere"))

    result = wrapped.extract_document(b"x", "application/pdf", "RC")

    assert client.calls == 3
    assert result.fallback_used and wrapped.fallback_used
    assert result.fields == {"owner_name": None, "vehicle_reg": None, "make_model": None}


def test_summary_goes_to_the_model():
    provider, _, _ = gemini("Summary.")
    assert provider.summarize_for_adjuster({"claimed_paise": 1}) == "Summary."


@pytest.fixture
def gemini_settings(monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")


def test_gemini_without_a_key_uses_mock_and_says_so(gemini_settings):
    provider = get_provider()
    result = provider.extract_document(b"x", "application/pdf", "FIR")
    assert result.fallback_used


def test_default_provider_is_mock():
    assert isinstance(get_provider(), MockProvider)


def test_mock_reads_generated_samples_deterministically(tmp_path):
    folder = sample_docs.generate(tmp_path)
    mock = MockProvider(folder)
    names = {"invoice_clean.pdf", "invoice_mismatch.pdf", "fir_sample.pdf", "dl_sample.pdf", "rc_sample.pdf"}
    assert {p.name for p in folder.glob("*.pdf")} == names

    data = (folder / "invoice_mismatch.pdf").read_bytes()
    first = mock.extract_document(data, "application/pdf", "REPAIR_INVOICE")
    assert first.fields["vehicle_reg"] == "KA01AB1284"
    assert first.min_confidence > 0.9
    assert mock.extract_document(data, "application/pdf", "REPAIR_INVOICE") == first
    assert mock.extract_document(data, "application/pdf", "RC").min_confidence == 0.0
    sample_docs.generate(tmp_path)
    assert (folder / "invoice_mismatch.pdf").read_bytes() == data
