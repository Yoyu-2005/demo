"""The off-request-path pipeline: extract, check, decide with rules, score, explain, route."""

import logging
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.db.session import SessionLocal
from app.models import Claim, ClaimLineItem
from app.models.enums import ClaimStatus, ClaimType, DocType, ExtractionStatus, LineSource
from app.repositories import claims as claim_repo
from app.repositories import documents as document_repo
from app.services import claims, consistency, counterfactuals, documents, risk, routing, state_machine
from app.services.estimator import policy_input

logger = logging.getLogger("app.processing")

SYSTEM_NOTES = {
    "AUTO_APPROVED": "Good news: your claim passed all checks and was approved automatically.",
    "NEEDS_INFO": "We need a few more documents before we can continue.",
    "UNDER_REVIEW": "A claims specialist is reviewing your claim.",
}
FAILURE_NOTE = "We could not check this automatically, so a claims specialist will review it."


def _log(claim: Claim, step: str) -> None:
    logger.info("pipeline step", extra={"claim_id": claim.id, "step": step})


def latest_documents(claim: Claim) -> dict:
    """The newest upload of each type is the one that counts."""
    return {document.doc_type: document for document in claim.documents}


def merge_ai_lines(claim: Claim) -> None:
    """Use invoice lines only when the customer did not type any."""
    if claim.type == ClaimType.THEFT or any(i.source == LineSource.USER for i in claim.line_items):
        return
    invoice = latest_documents(claim).get(DocType.REPAIR_INVOICE)
    found = ((invoice.extracted or {}).get("fields", {}).get("line_items") if invoice else None) or []
    claim.line_items = [
        ClaimLineItem(
            description=item["description"],
            category=item["category"],
            amount_paise=item["amount_paise"],
            source=LineSource.AI.value,
        )
        for item in found
    ]


def _outstanding_requests(claim: Claim) -> list[str]:
    """Documents the adjuster asked for that have not been uploaded since the request."""
    request = claim.requested_documents
    if not request:
        return []
    asked_at = datetime.fromisoformat(request["requested_at"])
    fresh = {d.doc_type for d in claim.documents if d.created_at >= asked_at}
    return [doc_type for doc_type in request["types"] if doc_type not in fresh]


def analyse(db: Session, claim: Claim) -> str:
    """Fill in every computed field and return the status the claim should move to."""
    for document in claim.documents:
        if document.extraction_status != ExtractionStatus.DONE:
            _log(claim, "extract")
            documents.extract(db, document)

    merge_ai_lines(claim)
    claims.refresh_claimed_amount(claim, claim.policy.idv_paise)

    _log(claim, "consistency")
    current = latest_documents(claim)
    claim.consistency = consistency.run_checks(
        claim.policy.vehicle_reg,
        claim.user.name,
        claim.incident_date,
        claim.claimed_paise,
        [consistency.DocumentFields(d.id, d.doc_type, (d.extracted or {}).get("fields", {})) for d in current.values()],
    )

    _log(claim, "rules")
    decision = claims.run_rules(claim)

    _log(claim, "risk")
    claim.risk_score, claim.risk_level, claim.risk_breakdown = risk.assess(
        risk.RiskContext(
            policy_start=claim.policy.start_date,
            incident_date=claim.incident_date,
            intimation_date=claim.intimation_date or clock.today(),
            claimed_paise=claim.claimed_paise,
            idv_paise=claim.policy.idv_paise,
            other_claims_last_year=claim_repo.count_other_claims(
                db, claim.policy_id, claim.id, claim.created_at - timedelta(days=365)
            ),
            duplicate_document=any(
                document_repo.exists_on_other_claim(db, d.sha256, claim.id) for d in claim.documents
            ),
            checks=claim.consistency,
            confidences=tuple(d.min_confidence for d in current.values() if d.min_confidence is not None),
        )
    )

    _log(claim, "counterfactuals")
    claim.counterfactuals = counterfactuals.generate(
        policy_input(claim.policy),
        claims.engine_input(claim),
        claims.documents_present(claim),
        clock.today(),
        decision,
    )
    claim.ai_recommendation = routing.recommend(claim.decision, claim.risk_level, claim.consistency)
    claim.ai_fallback_used = any(d.ai_fallback_used for d in claim.documents)

    requested = _outstanding_requests(claim)
    missing = list(dict.fromkeys([*decision.missing_documents, *requested]))
    return routing.route(
        claim_type=claim.type,
        payable_paise=decision.payable_paise,
        hard_failures=bool(decision.hard_rule_failures),
        missing_documents=missing,
        checks=claim.consistency,
        risk_score=claim.risk_score,
        needs_human=claim.requested_documents is not None
        or any(d.extraction_status == ExtractionStatus.FAILED for d in current.values()),
    )


def process_claim(claim_id: int) -> None:
    """Background task. A claim must never be left stuck in AI_PROCESSING."""
    with SessionLocal() as db:
        claim = claim_repo.get_by_id(db, claim_id)
        if claim is None or claim.status != ClaimStatus.SUBMITTED:
            return
        try:
            state_machine.transition(
                db, claim, ClaimStatus.AI_PROCESSING, role=state_machine.SYSTEM,
                note="Reading your documents.",
            )  # fmt: skip
            db.commit()
            target = analyse(db, claim)
            state_machine.transition(db, claim, target, role=state_machine.SYSTEM, note=SYSTEM_NOTES[target])
            db.commit()
            _log(claim, f"routed:{target}")
        except Exception:
            logger.exception("Processing failed", extra={"claim_id": claim_id})
            db.rollback()
            _send_to_review(db, claim_id)


def _send_to_review(db: Session, claim_id: int) -> None:
    try:
        claim = claim_repo.get_by_id(db, claim_id)
        db.refresh(claim)
        if claim.status == ClaimStatus.SUBMITTED:
            state_machine.transition(db, claim, ClaimStatus.AI_PROCESSING, role=state_machine.SYSTEM)
        if claim.status == ClaimStatus.AI_PROCESSING:
            state_machine.transition(db, claim, ClaimStatus.UNDER_REVIEW, role=state_machine.SYSTEM, note=FAILURE_NOTE)
        db.commit()
    except Exception:
        logger.exception("Could not move failed claim to review", extra={"claim_id": claim_id})
        db.rollback()
