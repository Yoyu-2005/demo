from datetime import datetime

from app.schemas.common import ORMModel


class DocumentOut(ORMModel):
    id: int
    doc_type: str
    original_filename: str
    mime_type: str
    size_bytes: int
    extraction_status: str
    extracted: dict | None
    min_confidence: float | None
    ai_fallback_used: bool
    created_at: datetime
