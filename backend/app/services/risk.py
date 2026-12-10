"""Risk score 0-100 (AGENTS.md §6). Pure function; adjuster-only data."""

from dataclasses import dataclass, field
from datetime import date

CAP = 100
LOW_CONFIDENCE = 0.7


@dataclass(frozen=True)
class RiskContext:
    policy_start: date
    incident_date: date
    intimation_date: date
    claimed_paise: int
    idv_paise: int
    other_claims_last_year: int = 0
    duplicate_document: bool = False
    checks: list[dict] = field(default_factory=list)
    confidences: tuple[float, ...] = ()


def level_for(score: int) -> str:
    if score >= 50:
        return "HIGH"
    return "MEDIUM" if score >= 20 else "LOW"


def assess(context: RiskContext) -> tuple[int, str, list[dict]]:
    failed = {check["check"] for check in context.checks if check["status"] == "FAIL"}
    since_start = (context.incident_date - context.policy_start).days
    delay = (context.intimation_date - context.incident_date).days
    signals = (
        (0 <= since_start <= 30, "NEW_POLICY", 30, "Incident within 30 days of policy start"),
        (context.duplicate_document, "DUPLICATE_DOCUMENT", 40, "A document is identical to one on another claim"),
        (context.claimed_paise * 100 > context.idv_paise * 80, "HIGH_VALUE", 15, "Claimed amount above 80% of IDV"),
        (context.other_claims_last_year >= 2, "FREQUENT_CLAIMS", 20, "2 or more other claims in 12 months"),
        (delay > 7, "LATE_INTIMATION", 15, f"Reported {delay} days after the incident"),
        ("VEHICLE_REG" in failed, "VEHICLE_MISMATCH", 25, "Vehicle number mismatch"),
        ("INVOICE_DATE" in failed, "INVOICE_BEFORE_INCIDENT", 25, "Invoice dated before the incident"),
        ("NAME" in failed, "NAME_MISMATCH", 10, "Name mismatch"),
        ("AMOUNT" in failed, "AMOUNT_MISMATCH", 15, "Invoice total differs from claim by more than 5%"),
        (
            any(c < LOW_CONFIDENCE for c in context.confidences),
            "LOW_CONFIDENCE", 10, "Low AI extraction confidence",
        ),
    )  # fmt: skip
    breakdown = [
        {"signal": signal, "points": points, "detail": detail} for applies, signal, points, detail in signals if applies
    ]
    score = min(CAP, sum(item["points"] for item in breakdown))
    return score, level_for(score), breakdown
