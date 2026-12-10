"""Human decisions, guarded by optimistic locking."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ConflictError, UnprocessableError
from app.models import Claim, User
from app.models.enums import ClaimStatus
from app.schemas.adjuster import DecisionRequest, RequestInfoRequest
from app.services import claims, state_machine

STALE_MESSAGE = "This claim was updated by someone else. Reload and try again."


def _load(db: Session, adjuster: User, claim_id: int, version: int | None) -> Claim:
    claim = claims.get_visible(db, adjuster, claim_id)
    if version is not None and claim.version != version:
        raise ConflictError(STALE_MESSAGE, code="STALE_VERSION", details={"current_version": claim.version})
    return claim


def _require_under_review(claim: Claim) -> None:
    if claim.status != ClaimStatus.UNDER_REVIEW:
        raise state_machine.InvalidTransition(
            "Only claims under review can be decided.", details={"from": claim.status}
        )


def _approved_amount(claim: Claim, request: DecisionRequest) -> int:
    """APPROVE pays the full claimed amount, PARTIAL pays the amount entered, REJECT pays nothing."""
    ceiling = min(claim.claimed_paise, claim.policy.idv_paise)
    if request.decision == "REJECT":
        if request.approved_paise:
            raise UnprocessableError("A rejected claim cannot have an approved amount.", code="INVALID_AMOUNT")
        return 0
    if request.decision == "PARTIAL":
        if request.approved_paise is None:
            raise UnprocessableError("Enter the amount to approve.", code="AMOUNT_REQUIRED")
        amount = request.approved_paise
    else:
        amount = ceiling if request.approved_paise is None else request.approved_paise
        if amount != ceiling:
            raise UnprocessableError(
                "Approve pays the full claimed amount. Use partial approval for a different amount.",
                code="INVALID_AMOUNT",
                details={"max_paise": ceiling},
            )
    if not 0 < amount <= ceiling:
        raise UnprocessableError(
            "The approved amount must be above zero and no more than the claimed amount and IDV.",
            code="INVALID_AMOUNT",
            details={"max_paise": ceiling},
        )
    return amount


def _is_override(claim: Claim, decision: str, amount: int) -> bool:
    recommendation = (claim.ai_recommendation or {}).get("recommendation")
    if recommendation is None:
        return False
    if decision != recommendation:
        return True
    return decision == "PARTIAL" and amount != (claim.decision or {}).get("payable_paise")


def apply_decision(
    db: Session, claim: Claim, adjuster: User, request: DecisionRequest, at: datetime | None = None
) -> None:
    _require_under_review(claim)
    amount = _approved_amount(claim, request)
    target = {
        "APPROVE": ClaimStatus.APPROVED,
        "PARTIAL": ClaimStatus.PARTIALLY_APPROVED,
        "REJECT": ClaimStatus.REJECTED,
    }[request.decision]
    claim.ai_overridden = _is_override(claim, request.decision, amount)
    claim.payable_paise = amount
    claim.assigned_adjuster_id = adjuster.id
    state_machine.transition(
        db, claim, target, role=state_machine.ADJUSTER, actor_id=adjuster.id, note=request.reason, at=at
    )


def apply_request_info(
    db: Session, claim: Claim, adjuster: User, request: RequestInfoRequest, at: datetime | None = None
) -> None:
    _require_under_review(claim)
    claim.assigned_adjuster_id = adjuster.id
    claim.requested_documents = {
        "types": list(dict.fromkeys(d.value for d in request.documents_needed)),
        "message": request.message,
        "requested_at": (at or clock.utcnow()).isoformat(),
    }
    state_machine.transition(
        db, claim, ClaimStatus.NEEDS_INFO, role=state_machine.ADJUSTER, actor_id=adjuster.id,
        note=request.message, at=at,
    )  # fmt: skip


def apply_settlement(db: Session, claim: Claim, adjuster: User, at: datetime | None = None) -> None:
    state_machine.transition(
        db, claim, ClaimStatus.SETTLED, role=state_machine.ADJUSTER, actor_id=adjuster.id,
        note="Payment has been settled.", at=at,
    )  # fmt: skip


def decide(db: Session, adjuster: User, claim_id: int, request: DecisionRequest) -> Claim:
    claim = _load(db, adjuster, claim_id, request.version)
    apply_decision(db, claim, adjuster, request)
    db.commit()
    return claim


def request_info(db: Session, adjuster: User, claim_id: int, request: RequestInfoRequest) -> Claim:
    claim = _load(db, adjuster, claim_id, request.version)
    apply_request_info(db, claim, adjuster, request)
    db.commit()
    return claim


def settle(db: Session, adjuster: User, claim_id: int, version: int | None) -> Claim:
    claim = _load(db, adjuster, claim_id, version)
    apply_settlement(db, claim, adjuster)
    db.commit()
    return claim
