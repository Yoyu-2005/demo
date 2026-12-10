"""Claim orchestration for customers and the role-specific read models."""

import uuid

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.models import Claim, ClaimLineItem, User
from app.models.enums import ClaimStatus, ClaimType, DocType, LineSource, Role
from app.repositories import claims as claim_repo
from app.schemas.claim import (
    AdjusterClaimListItem,
    ClaimAdjusterView,
    ClaimCreate,
    ClaimCustomerView,
    ClaimListItem,
    ClaimUpdate,
    EventOut,
)
from app.schemas.common import Page, PageParams
from app.services import policies, state_machine
from app.services.estimator import policy_input
from app.services.rules_engine.engine import ClaimInput, Decision, LineInput, evaluate

EDITABLE = (ClaimStatus.DRAFT, ClaimStatus.NEEDS_INFO)


# ---------- access ----------


def get_visible(db: Session, user: User, claim_id: int) -> Claim:
    """Adjusters see every claim; a customer gets 404 for anyone else's."""
    claim = claim_repo.get_by_id(db, claim_id)
    if claim is None or (user.role != Role.ADJUSTER and claim.user_id != user.id):
        raise NotFoundError("We could not find that claim.", code="CLAIM_NOT_FOUND")
    return claim


def get_editable(db: Session, user: User, claim_id: int) -> Claim:
    claim = get_visible(db, user, claim_id)
    if claim.status not in EDITABLE:
        raise ConflictError("This claim can no longer be edited.", code="CLAIM_NOT_EDITABLE")
    return claim


# ---------- engine inputs ----------


def refresh_claimed_amount(claim: Claim, idv_paise: int) -> None:
    if claim.declared_claimed_paise is not None:
        claim.claimed_paise = claim.declared_claimed_paise
    elif claim.type == ClaimType.THEFT:
        claim.claimed_paise = idv_paise
    else:
        claim.claimed_paise = sum(item.amount_paise for item in claim.line_items)


def engine_input(claim: Claim) -> ClaimInput:
    return ClaimInput(
        type=claim.type,
        cause=claim.cause,
        incident_date=claim.incident_date,
        lines=tuple(LineInput(i.description, i.category, i.amount_paise) for i in claim.line_items),
        claimed_paise=claim.claimed_paise,
    )


def documents_present(claim: Claim) -> set[str]:
    return {document.doc_type for document in claim.documents}


def run_rules(claim: Claim) -> Decision:
    decision = evaluate(policy_input(claim.policy), engine_input(claim), documents_present(claim), today=clock.today())
    claim.decision = decision.to_dict()
    claim.payable_paise = decision.payable_paise
    claim.rules_version = decision.rules_version
    return decision


# ---------- commands ----------


def _line_items(items) -> list[ClaimLineItem]:
    return [
        ClaimLineItem(
            description=item.description,
            category=item.category.value,
            amount_paise=item.amount_paise,
            source=LineSource.USER.value,
        )
        for item in items
    ]


def create(db: Session, user: User, data: ClaimCreate) -> Claim:
    policy = policies.get_owned(db, user, data.policy_id)
    claim = Claim(
        claim_number=f"TMP-{uuid.uuid4().hex}",
        policy=policy,
        user_id=user.id,
        type=data.type.value,
        cause=data.cause.value,
        status=ClaimStatus.DRAFT.value,
        incident_date=data.incident_date,
        description=data.description,
        declared_claimed_paise=data.claimed_paise,
        line_items=_line_items(data.line_items),
    )
    refresh_claimed_amount(claim, policy.idv_paise)
    db.add(claim)
    db.flush()
    claim.claim_number = f"CLM-{clock.today().year}-{claim.id:05d}"
    state_machine.record_creation(db, claim, user.id)
    db.commit()
    return claim


def update(db: Session, user: User, claim_id: int, data: ClaimUpdate) -> Claim:
    claim = get_editable(db, user, claim_id)
    for field in ("type", "cause", "incident_date", "description"):
        value = getattr(data, field)
        if value is not None:
            setattr(claim, field, getattr(value, "value", value))
    if "claimed_paise" in data.model_fields_set:  # an explicit null goes back to the line total
        claim.declared_claimed_paise = data.claimed_paise
    if data.line_items is not None:
        claim.line_items = _line_items(data.line_items)
    refresh_claimed_amount(claim, claim.policy.idv_paise)
    claim.updated_at = clock.utcnow()
    db.commit()
    return claim


def submit(db: Session, user: User, claim_id: int) -> Claim:
    """Moves the claim to SUBMITTED. The router then schedules the processing pipeline."""
    claim = get_visible(db, user, claim_id)
    has_amount = (
        claim.type == ClaimType.THEFT
        or claim.line_items
        or claim.declared_claimed_paise
        or DocType.REPAIR_INVOICE in documents_present(claim)
    )
    if claim.status in EDITABLE and not has_amount:
        raise UnprocessableError(
            "Add the repair items, an amount or the repair invoice before submitting.",
            code="NOTHING_TO_CLAIM",
        )
    state_machine.transition(
        db, claim, ClaimStatus.SUBMITTED, role=state_machine.CUSTOMER, actor_id=user.id,
        note="We've received your claim.",
    )  # fmt: skip
    claim.intimation_date = claim.intimation_date or clock.today()
    db.commit()
    return claim


# ---------- queries ----------


def list_item(claim: Claim, user: User) -> ClaimListItem:
    values = {
        "id": claim.id,
        "claim_number": claim.claim_number,
        "type": claim.type,
        "status": claim.status,
        "incident_date": claim.incident_date,
        "claimed_paise": claim.claimed_paise,
        "payable_paise": claim.payable_paise,
        "vehicle_reg": claim.policy.vehicle_reg,
        "make_model": claim.policy.make_model,
        "sla_due_at": claim.sla_due_at,
        "created_at": claim.created_at,
    }
    if user.role != Role.ADJUSTER:
        return ClaimListItem(**values)
    return AdjusterClaimListItem(
        **values,
        customer_name=claim.user.name,
        risk_score=claim.risk_score,
        risk_level=claim.risk_level,
        assigned_adjuster_name=claim.assigned_adjuster.name if claim.assigned_adjuster else None,
    )


def list_claims(db: Session, user: User, filters: claim_repo.ClaimFilters, params: PageParams) -> Page:
    if user.role != Role.ADJUSTER:
        filters.user_id = user.id
        # Risk is adjuster-only, including the ordering and filtering it would leak.
        filters.risk_level = None
        if filters.sort == "risk":
            filters.sort = "newest"
    rows, total = claim_repo.search(db, filters, params.offset, params.page_size)
    item_type = AdjusterClaimListItem if user.role == Role.ADJUSTER else ClaimListItem
    return Page[item_type](
        items=[list_item(c, user) for c in rows], total=total, page=params.page, page_size=params.page_size
    )


NEUTRAL_NOTES = {
    "VEHICLE_REG": "We need to verify the vehicle number on your {doc}.",
    "NAME": "We need to verify the name on your {doc}.",
    "INVOICE_DATE": "We need to verify the date on your repair invoice.",
    "FIR_DATE": "We need to verify the date on your FIR.",
    "AMOUNT": "We need to verify the total on your repair invoice.",
    "LICENCE_VALIDITY": "We need to verify the validity of your driving licence.",
}

DOC_LABELS = {
    "REPAIR_INVOICE": "repair invoice",
    "DRIVING_LICENCE": "driving licence",
    "FIR": "FIR",
    "RC": "registration certificate",
}


def verification_notes(claim: Claim) -> list[str]:
    """Customer-safe wording: says what to check, never the conflicting values or any score."""
    notes = []
    for check in claim.consistency or []:
        if check["status"] != "PASS" and check["check"] in NEUTRAL_NOTES:
            note = NEUTRAL_NOTES[check["check"]].format(doc=DOC_LABELS.get(check["source_b"], "documents"))
            if note not in notes:
                notes.append(note)
    return notes


def _decision_reason(claim: Claim) -> str | None:
    decided = ("APPROVED", "PARTIALLY_APPROVED", "REJECTED", "NEEDS_INFO")
    for event in reversed(claim.events):
        if event.actor_role == state_machine.ADJUSTER and event.to_status in decided:
            return event.note
    return None


def view(db: Session, claim: Claim, user: User) -> ClaimCustomerView:
    db.refresh(claim, ["events", "documents", "line_items"])
    requested = claim.requested_documents if claim.status == ClaimStatus.NEEDS_INFO else None
    if claim.status == ClaimStatus.NEEDS_INFO and not requested:
        missing = (claim.decision or {}).get("missing_documents") or []
        requested = {"types": missing, "message": "Please upload the missing documents and submit again."}
    values = {
        "id": claim.id,
        "claim_number": claim.claim_number,
        "policy": policies.to_out(claim.policy),
        "type": claim.type,
        "cause": claim.cause,
        "status": claim.status,
        "incident_date": claim.incident_date,
        "intimation_date": claim.intimation_date,
        "description": claim.description,
        "claimed_paise": claim.claimed_paise,
        "payable_paise": claim.payable_paise,
        "decision": claim.decision,
        "counterfactuals": claim.counterfactuals or [],
        "line_items": claim.line_items,
        "documents": claim.documents,
        "verification_notes": verification_notes(claim),
        "requested_documents": requested,
        "decision_reason": _decision_reason(claim),
        "ai_fallback_used": claim.ai_fallback_used,
        "rules_version": claim.rules_version,
        "sla_due_at": claim.sla_due_at,
        "version": claim.version,
        "created_at": claim.created_at,
        "updated_at": claim.updated_at,
    }
    if user.role != Role.ADJUSTER:
        return ClaimCustomerView.model_validate(values, from_attributes=True)
    return ClaimAdjusterView.model_validate(
        values
        | {
            "customer": claim.user,
            "consistency": claim.consistency or [],
            "risk_score": claim.risk_score,
            "risk_level": claim.risk_level,
            "risk_breakdown": claim.risk_breakdown or [],
            "ai_recommendation": claim.ai_recommendation,
            "ai_overridden": claim.ai_overridden,
            "assigned_adjuster_id": claim.assigned_adjuster_id,
        },
        from_attributes=True,
    )


def events(db: Session, user: User, claim_id: int) -> list[EventOut]:
    claim = get_visible(db, user, claim_id)
    return [EventOut.model_validate(e) for e in claim_repo.list_events(db, claim.id)]
