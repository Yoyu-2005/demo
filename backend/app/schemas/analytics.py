from datetime import date

from pydantic import BaseModel


class DayCount(BaseModel):
    date: date
    count: int


class ReasonCount(BaseModel):
    reason: str
    count: int


class AnalyticsSummary(BaseModel):
    total_claims: int
    counts_by_status: dict[str, int]
    auto_approval_rate: float | None  # 0-1; null when there is nothing to measure
    avg_turnaround_hours: float | None
    ai_agreement_rate: float | None
    total_payout_paise: int
    claims_per_day: list[DayCount]
    top_reasons: list[ReasonCount]
