from pydantic import BaseModel


class ExplanationOut(BaseModel):
    lang: str
    text: str
    source: str  # "ai" or "template"
    ai_fallback_used: bool


class SummaryOut(BaseModel):
    summary: str
    ai_fallback_used: bool
