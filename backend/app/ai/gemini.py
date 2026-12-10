"""Gemini via google-genai with structured output, a 30 s timeout and two retries."""

import json
import logging
import time
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.ai import prompts
from app.ai.provider import ExtractionResult, LLMProvider
from app.models.enums import PartCategory

logger = logging.getLogger("app.ai.gemini")

TIMEOUT_MS = 30_000
RETRIES = 2


class Text(BaseModel):
    value: str | None
    confidence: float


class Amount(BaseModel):
    value: float | None
    confidence: float


class Item(BaseModel):
    description: str
    category: PartCategory
    amount: float


class Items(BaseModel):
    value: list[Item]
    confidence: float


class InvoiceSchema(BaseModel):
    garage_name: Text
    invoice_number: Text
    invoice_date: Text
    vehicle_reg: Text
    customer_name: Text
    line_items: Items
    total: Amount


class LicenceSchema(BaseModel):
    holder_name: Text
    licence_number: Text
    valid_until: Text


class FirSchema(BaseModel):
    fir_number: Text
    date: Text
    vehicle_reg: Text
    complainant_name: Text
    police_station: Text


class RcSchema(BaseModel):
    owner_name: Text
    vehicle_reg: Text
    make_model: Text


SCHEMAS: dict[str, type[BaseModel]] = {
    "REPAIR_INVOICE": InvoiceSchema,
    "DRIVING_LICENCE": LicenceSchema,
    "FIR": FirSchema,
    "RC": RcSchema,
}
DATE_FIELDS = {"invoice_date", "valid_until", "date"}


def _paise(rupees: float) -> int:
    return int((Decimal(str(rupees)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def to_result(parsed: BaseModel) -> ExtractionResult:
    """Normalise model output: ISO dates, integer paise, confidence clamped to 0-1."""
    fields, confidence = {}, {}
    for name in type(parsed).model_fields:
        item = getattr(parsed, name)
        score = min(1.0, max(0.0, item.confidence))
        value = item.value
        if name == "line_items":
            value = [
                {
                    "description": i.description[:200],
                    "category": i.category.value,
                    "amount_paise": _paise(i.amount),
                }
                for i in value
                if 0 < i.amount < 100_000_000
            ]
            score = score if value else 0.0
        elif name == "total":
            name, value = "total_paise", None if value is None else _paise(value)
        elif name in DATE_FIELDS and value is not None:
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                value = None
        if value is None:
            score = 0.0
        fields[name], confidence[name] = value, score
    return ExtractionResult(fields, confidence)


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, client=None, sleep=time.sleep) -> None:
        self.model = model
        self.sleep = sleep
        self.client = client or genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS))

    def _generate(self, contents, config=None) -> str:
        for attempt in range(RETRIES + 1):
            try:
                response = self.client.models.generate_content(model=self.model, contents=contents, config=config)
                if not response.text:
                    raise ValueError("Empty response from the model")
                return response.text
            except Exception as exc:
                logger.warning("Gemini attempt %d failed: %s", attempt + 1, type(exc).__name__)
                if attempt == RETRIES:
                    raise
                self.sleep(2**attempt)
        raise AssertionError("unreachable")

    def extract_document(self, file_bytes: bytes, mime_type: str, doc_type: str) -> ExtractionResult:
        schema = SCHEMAS[doc_type]
        text = self._generate(
            [
                types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                prompts.EXTRACTION_PROMPT.format(doc_type=doc_type),
            ],
            types.GenerateContentConfig(response_mime_type="application/json", response_schema=schema, temperature=0),
        )
        return to_result(schema.model_validate_json(text))

    def explain_decision(self, decision: dict, counterfactuals: list[dict], lang: str) -> str:
        return self._generate(
            prompts.EXPLANATION_PROMPT.format(
                language=prompts.LANGUAGE_NAMES[lang],
                decision=json.dumps(decision, ensure_ascii=False),
                counterfactuals=json.dumps(counterfactuals, ensure_ascii=False),
            )
        ).strip()

    def summarize_for_adjuster(self, claim_context: dict) -> str:
        return self._generate(
            prompts.SUMMARY_PROMPT.format(context=json.dumps(claim_context, ensure_ascii=False))
        ).strip()
