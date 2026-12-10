"""KPIs for the adjuster dashboard.

Aggregates in Python, which is fine for thousands of claims; move to SQL or a rollup table beyond that.
"""

from collections import Counter
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.models import Claim
from app.models.enums import ClaimStatus
from app.repositories import claims as claim_repo
from app.schemas.analytics import AnalyticsSummary, DayCount, ReasonCount

DAYS = 60
PAID = ("AUTO_APPROVED", "APPROVED", "PARTIALLY_APPROVED", "SETTLED")
DECISIONS = ("AUTO_APPROVED", "APPROVED", "PARTIALLY_APPROVED", "REJECTED")


def _reasons(claim: Claim) -> list[str]:
    decision = claim.decision or {}
    reasons = [f["message"] for f in decision.get("hard_rule_failures", [])]
    if not reasons:
        reasons = list({line["clause"] for line in decision.get("lines", []) if line.get("deduction_paise", 0) > 0})
        if decision.get("deductible_paise") and decision.get("claimed_paise", 0) > decision.get("payable_paise", 0):
            reasons.append("Compulsory deductible")
    return reasons


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def summary(db: Session) -> AnalyticsSummary:
    claims = claim_repo.all_with_events(db)
    filed = [c for c in claims if c.status != ClaimStatus.DRAFT]

    by_status = {status.value: 0 for status in ClaimStatus}
    by_status.update(Counter(c.status for c in claims))

    processed = auto = decided_by_person = agreed = 0
    turnaround: list[float] = []
    per_day: Counter = Counter()
    reasons: Counter = Counter()

    for claim in filed:
        submitted = next((e for e in claim.events if e.to_status == "SUBMITTED"), None)
        decision = next((e for e in claim.events if e.to_status in DECISIONS), None)
        if submitted:
            per_day[submitted.created_at.astimezone(clock.IST).date()] += 1
            if decision:
                turnaround.append((decision.created_at - submitted.created_at).total_seconds() / 3600)
        if any(e.from_status == "AI_PROCESSING" for e in claim.events):
            processed += 1
            auto += any(e.to_status == "AUTO_APPROVED" for e in claim.events)
        by_person = any(e.actor_role == "adjuster" and e.to_status in DECISIONS for e in claim.events)
        if by_person and claim.ai_recommendation:
            decided_by_person += 1
            agreed += not claim.ai_overridden
        reasons.update(_reasons(claim))

    today = clock.today()
    days = [today - timedelta(days=offset) for offset in range(DAYS - 1, -1, -1)]
    return AnalyticsSummary(
        total_claims=len(filed),
        counts_by_status=by_status,
        auto_approval_rate=_rate(auto, processed),
        avg_turnaround_hours=round(sum(turnaround) / len(turnaround), 1) if turnaround else None,
        ai_agreement_rate=_rate(agreed, decided_by_person),
        total_payout_paise=sum(c.payable_paise or 0 for c in filed if c.status in PAID),
        claims_per_day=[DayCount(date=day, count=per_day[day]) for day in days],
        top_reasons=[ReasonCount(reason=r, count=n) for r, n in reasons.most_common(6)],
    )
