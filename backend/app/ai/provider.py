"""The LLM boundary. Providers extract and explain; they never decide money or status."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger("app.ai")

DOC_FIELDS = {
    "REPAIR_INVOICE": (
        "garage_name", "invoice_number", "invoice_date", "vehicle_reg", "customer_name", "line_items",
        "total_paise",
    ),
    "DRIVING_LICENCE": ("holder_name", "licence_number", "valid_until"),
    "FIR": ("fir_number", "date", "vehicle_reg", "complainant_name", "police_station"),
    "RC": ("owner_name", "vehicle_reg", "make_model"),
}  # fmt: skip


@dataclass
class ExtractionResult:
    fields: dict[str, Any]
    confidence: dict[str, float] = field(default_factory=dict)
    fallback_used: bool = False

    @property
    def min_confidence(self) -> float:
        return min(self.confidence.values(), default=0.0)


def unreadable(doc_type: str) -> ExtractionResult:
    names = DOC_FIELDS[doc_type]
    return ExtractionResult({name: None for name in names}, {name: 0.0 for name in names})


class LLMProvider(ABC):
    fallback_used: bool = False

    @abstractmethod
    def extract_document(self, file_bytes: bytes, mime_type: str, doc_type: str) -> ExtractionResult: ...

    @abstractmethod
    def explain_decision(self, decision: dict, counterfactuals: list[dict], lang: str) -> str: ...

    @abstractmethod
    def summarize_for_adjuster(self, claim_context: dict) -> str: ...


class FallbackProvider(LLMProvider):
    """Uses the primary provider and drops to the fallback if it fails."""

    def __init__(self, primary: LLMProvider | None, fallback: LLMProvider) -> None:
        self.primary = primary
        self.fallback = fallback
        self.fallback_used = False

    def _call(self, method: str, *args):
        if self.primary is not None:
            try:
                return getattr(self.primary, method)(*args)
            except Exception as exc:
                # Log the type only: provider messages can echo document content or request URLs.
                logger.warning("AI provider failed in %s: %s", method, type(exc).__name__)
        self.fallback_used = True
        return getattr(self.fallback, method)(*args)

    def extract_document(self, file_bytes: bytes, mime_type: str, doc_type: str) -> ExtractionResult:
        result = self._call("extract_document", file_bytes, mime_type, doc_type)
        result.fallback_used = self.fallback_used
        return result

    def explain_decision(self, decision: dict, counterfactuals: list[dict], lang: str) -> str:
        return self._call("explain_decision", decision, counterfactuals, lang)

    def summarize_for_adjuster(self, claim_context: dict) -> str:
        return self._call("summarize_for_adjuster", claim_context)


def get_provider() -> LLMProvider:
    """A new instance per use, so `fallback_used` describes this call only."""
    from app.ai.gemini import GeminiProvider
    from app.ai.mock import MockProvider

    settings = get_settings()
    mock = MockProvider(settings.sample_docs_dir)
    if settings.llm_provider != "gemini":
        return mock
    primary = None
    if settings.gemini_api_key:
        primary = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    else:
        logger.warning("LLM_PROVIDER=gemini but GEMINI_API_KEY is empty; using the mock provider")
    return FallbackProvider(primary, mock)
