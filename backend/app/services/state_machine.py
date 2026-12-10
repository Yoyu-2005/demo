"""Explicit claim state machine (AGENTS.md §10). Every transition appends a claim_events row."""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.errors import ConflictError
from app.models import Claim, ClaimEvent
from app.models.enums import ClaimStatus as S

SYSTEM, CUSTOMER, ADJUSTER = "system", "customer", "adjuster"

TRANSITIONS: dict[tuple[str, str], str] = {
    (S.DRAFT, S.SUBMITTED): CUSTOMER,
    (S.SUBMITTED, S.AI_PROCESSING): SYSTEM,
    (S.AI_PROCESSING, S.AUTO_APPROVED): SYSTEM,
    (S.AI_PROCESSING, S.NEEDS_INFO): SYSTEM,
    (S.AI_PROCESSING, S.UNDER_REVIEW): SYSTEM,
    (S.NEEDS_INFO, S.SUBMITTED): CUSTOMER,
    (S.UNDER_REVIEW, S.APPROVED): ADJUSTER,
    (S.UNDER_REVIEW, S.PARTIALLY_APPROVED): ADJUSTER,
    (S.UNDER_REVIEW, S.NEEDS_INFO): ADJUSTER,
    (S.UNDER_REVIEW, S.REJECTED): ADJUSTER,
    (S.APPROVED, S.SETTLED): ADJUSTER,
    (S.PARTIALLY_APPROVED, S.SETTLED): ADJUSTER,
    (S.AUTO_APPROVED, S.SETTLED): ADJUSTER,
}

SLA_BY_STATUS = {S.UNDER_REVIEW: timedelta(hours=48), S.NEEDS_INFO: timedelta(days=7)}


class InvalidTransition(ConflictError):
    code = "INVALID_TRANSITION"
    message = "This claim cannot move to that status right now."


def record_creation(db: Session, claim: Claim, actor_id: int, at: datetime | None = None) -> None:
    db.add(
        ClaimEvent(
            created_at=at or utcnow(),
            claim_id=claim.id,
            from_status=None,
            to_status=claim.status,
            actor_id=actor_id,
            actor_role=CUSTOMER,
            note="Claim draft created.",
        )
    )


def transition(
    db: Session,
    claim: Claim,
    to_status: str,
    *,
    role: str,
    actor_id: int | None = None,
    note: str = "",
    at: datetime | None = None,
) -> ClaimEvent:
    """Move the claim and log the event. The caller commits."""
    from_status = claim.status
    if TRANSITIONS.get((from_status, to_status)) != role:
        raise InvalidTransition(details={"from": str(from_status), "to": str(to_status)})

    now = at or utcnow()
    claim.status = str(to_status)
    claim.updated_at = now
    sla = SLA_BY_STATUS.get(to_status)
    claim.sla_due_at = now + sla if sla else None
    claim.explanations = None  # cached texts describe the previous state
    claim.ai_summary = None
    event = ClaimEvent(
        claim_id=claim.id,
        from_status=str(from_status),
        to_status=str(to_status),
        actor_id=actor_id,
        actor_role=role,
        note=note,
        created_at=now,
    )
    db.add(event)
    return event
