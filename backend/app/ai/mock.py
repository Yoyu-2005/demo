"""Deterministic provider with no network access.

Extraction for the generated sample documents is read from their manifest, keyed by SHA-256.
Anything else is reported as unreadable, which sends the claim to a human.
"""

import hashlib
import json
from pathlib import Path

from app.ai import templates
from app.ai.provider import ExtractionResult, LLMProvider, unreadable

MANIFEST = "manifest.json"


class MockProvider(LLMProvider):
    def __init__(self, sample_docs_dir: str | Path) -> None:
        self.manifest_path = Path(sample_docs_dir) / MANIFEST

    def extract_document(self, file_bytes: bytes, mime_type: str, doc_type: str) -> ExtractionResult:
        manifest = {}
        if self.manifest_path.exists():
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        entry = manifest.get(hashlib.sha256(file_bytes).hexdigest())
        if entry is None or entry["doc_type"] != doc_type:
            return unreadable(doc_type)
        return ExtractionResult(dict(entry["fields"]), dict(entry["confidence"]))

    def explain_decision(self, decision: dict, counterfactuals: list[dict], lang: str) -> str:
        return templates.explanation(decision, counterfactuals, lang)

    def summarize_for_adjuster(self, claim_context: dict) -> str:
        return templates.summary(claim_context)
