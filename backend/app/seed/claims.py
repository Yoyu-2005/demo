"""About 25 demo claims spread over the last 60 days.

They go through the same rules, checks, routing and adjuster code as real claims; only the clock is backdated.
"""

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.models import Claim, ClaimLineItem, Document, Policy, User
from app.models.enums import ClaimStatus
from app.schemas.adjuster import DecisionRequest, RequestInfoRequest
from app.seed.sample_docs import render_pdf
from app.services import adjuster as adjuster_service
from app.services import claims as claim_service
from app.services import processing, state_machine
from app.storage.local import get_storage

logger = logging.getLogger("app.seed")

SMALL = (("Rear bumper", "PLASTIC", 12_000), ("Labour", "LABOUR", 8_000))
GLASSWORK = (("Windscreen", "GLASS", 18_000), ("Fitting labour", "LABOUR", 3_000))
TAIL = (("Tail lamp", "PLASTIC", 9_000), ("Tailgate paint and labour", "LABOUR", 11_000))
MEDIUM = (
    ("Front door panel", "METAL", 42_000),
    ("Side mirror", "PLASTIC", 9_000),
    ("Windscreen", "GLASS", 22_000),
    ("Labour", "LABOUR", 16_000),
)
LARGE = (
    ("Front bumper", "PLASTIC", 30_000),
    ("Bonnet", "METAL", 60_000),
    ("Radiator", "METAL", 45_000),
    ("Labour", "LABOUR", 35_000),
)
GOLDEN = (
    ("Front bumper", "PLASTIC", 20_000),
    ("Headlamp assembly", "GLASS", 15_000),
    ("Bonnet", "METAL", 30_000),
    ("Labour", "LABOUR", 20_000),
)

GOLDEN_DESCRIPTION = "Front-end collision with a road divider on Hosur Road"
MISMATCH_DESCRIPTION = "Scraped a pillar while parking in the basement"


@dataclass(frozen=True)
class SeedClaim:
    policy: str
    filed_days_ago: float
    description: str
    items: tuple = ()
    stage: str = ""  # status expected after processing, or where to stop
    then: tuple = ()  # adjuster actions
    lag_days: int = 2  # incident -> intimation
    type: str = "ACCIDENT"
    cause: str = "COLLISION"
    declared_rupees: int | None = None
    invoice_reg: str | None = None


SETTLE = (("settle",),)


def accept(reason: str) -> tuple:
    return ("accept", reason)


# Order matters per policy: the risk score counts earlier claims.
SEED_CLAIMS = [
    SeedClaim("CC-MC-100003", 58, "Reversed into a gate post", SMALL, "AUTO_APPROVED", SETTLE),
    SeedClaim("CC-MC-100005", 55, "Bumper hit by a two-wheeler", SMALL, "AUTO_APPROVED", SETTLE),
    SeedClaim("CC-MC-100004", 52, "Tail lamp broken in a market lane", TAIL, "AUTO_APPROVED", SETTLE),
    SeedClaim("CC-MC-100006", 48, "Rear-ended at a signal", SMALL, "AUTO_APPROVED", SETTLE),
    SeedClaim("CC-MC-100007", 46, "Stone cracked the windscreen", GLASSWORK, "AUTO_APPROVED", SETTLE),
    SeedClaim("CC-MC-100003", 44, "Tailgate dented in parking", TAIL, "AUTO_APPROVED"),
    SeedClaim("CC-MC-100002", 40, "Cracked windscreen on the Outer Ring Road", GLASSWORK, "AUTO_APPROVED", SETTLE),
    SeedClaim("CC-MC-100005", 40, "Windscreen chipped by flying gravel", GLASSWORK, "AUTO_APPROVED"),
    SeedClaim("CC-MC-100008", 35, "Minor scrape at a toll booth", SMALL, "AUTO_APPROVED"),
    SeedClaim(
        "CC-MC-100004", 30, "Damage reported from before the policy began", TAIL, "UNDER_REVIEW",
        (("reject", "The incident happened before the policy period started."),), lag_days=105,
    ),
    SeedClaim(
        "CC-MC-100006", 27, "Side-swiped by a truck on the expressway", MEDIUM, "UNDER_REVIEW",
        (("partial", "Mirror was pre-damaged according to the survey photos.", 65_000),),
    ),
    SeedClaim("CC-MC-100007", 25, "Parking sensor panel damaged", TAIL, "AUTO_APPROVED"),
    SeedClaim(
        "CC-MC-100003", 24, "Hit by a car at a junction", MEDIUM, "UNDER_REVIEW",
        (("approve", "Goodwill: garage confirmed all parts were less than a month old."),),
    ),
    SeedClaim(
        "CC-MC-100005", 20, "Flooded underpass damaged the front end", MEDIUM, "UNDER_REVIEW",
        (accept("Invoice and photos verified with the garage."), ("settle",)),
        type="NATURAL_CALAMITY", cause="FLOOD",
    ),
    SeedClaim(
        "CC-MC-100001", 18, MISMATCH_DESCRIPTION, GOLDEN, "UNDER_REVIEW",
        lag_days=9, declared_rupees=70_000, invoice_reg="KA01AB1284",
    ),
    SeedClaim(
        "CC-MC-100008", 16, "Skidded into a barrier in the rain", MEDIUM, "UNDER_REVIEW",
        (accept("Damage is consistent with the description."),), cause="SKID_OR_ROLLOVER",
    ),
    SeedClaim(
        "CC-MC-100007", 12, "Crash reported after a party", MEDIUM, "UNDER_REVIEW",
        (("reject", "Police record shows drunk driving, which the policy excludes."),), cause="DRUNK_DRIVING",
    ),
    SeedClaim(
        "CC-MC-100001", 8, GOLDEN_DESCRIPTION, GOLDEN, "UNDER_REVIEW",
        (accept("Depreciation and deductible applied as per policy."),),
    ),
    SeedClaim(
        "CC-MC-100008", 6, "Rear door damaged by a reversing van", MEDIUM, "UNDER_REVIEW",
        (("request", "Please upload your registration certificate so we can confirm ownership.", "RC"),),
    ),
    SeedClaim("CC-MC-100004", 3, "Head-on collision on the Mumbai highway", LARGE, "NEEDS_INFO"),
    SeedClaim(
        "CC-MC-100006", 1.5, "Car stolen from outside the apartment", (), "UNDER_REVIEW",
        type="THEFT", cause="THEFT",
    ),
    SeedClaim("CC-MC-100003", 1, "Tree branch fell on the bonnet", MEDIUM, "UNDER_REVIEW", cause="FALLING_OBJECT"),
    SeedClaim("CC-MC-100002", 0.5, "Scratch on the rear door in office parking", SMALL, "DRAFT"),
    SeedClaim("CC-MC-100005", 0.2, "Scooter clipped the front wing", SMALL, "SUBMITTED"),
    SeedClaim("CC-MC-100008", 0.05, "Pothole damaged the alloy and bumper", TAIL, "AI_PROCESSING"),
]  # fmt: skip


def _documents(spec: SeedClaim, claim: Claim, holder: str, policy: Policy, filed: date) -> dict[str, dict]:
    incident = claim.incident_date
    day_after = min(incident + timedelta(days=1), filed).isoformat()
    licence = {
        "holder_name": holder,
        "licence_number": f"KA01{policy.id:011d}",
        "valid_until": date(filed.year + 5, 12, 31).isoformat(),
    }
    fir = {
        "fir_number": f"{claim.id:04d}/{filed.year}",
        "date": day_after,
        "vehicle_reg": policy.vehicle_reg,
        "complainant_name": holder,
        "police_station": "Jayanagar Police Station",
    }
    if spec.type == "THEFT":
        rc = {"owner_name": holder, "vehicle_reg": policy.vehicle_reg, "make_model": policy.make_model}
        return {"FIR": fir, "RC": rc, "DRIVING_LICENCE": licence}
    invoice = {
        "garage_name": "City Auto Care",
        "invoice_number": f"CAC-{claim.id:04d}",
        "invoice_date": day_after,
        "vehicle_reg": spec.invoice_reg or policy.vehicle_reg,
        "customer_name": holder,
        "line_items": [
            {"description": i.description, "category": i.category, "amount_paise": i.amount_paise}
            for i in claim.line_items
        ],
        "total_paise": sum(i.amount_paise for i in claim.line_items),
    }
    return {"REPAIR_INVOICE": invoice, "DRIVING_LICENCE": licence}


def _attach_documents(db: Session, claim: Claim, documents: dict[str, dict], at: datetime) -> None:
    for doc_type, fields in documents.items():
        data = render_pdf(doc_type, fields, footer=f"{claim.claim_number} - seeded sample document")
        claim.documents.append(
            Document(
                doc_type=doc_type,
                original_filename=f"{doc_type.lower()}_{claim.claim_number}.pdf",
                storage_key=get_storage().save(data, "pdf"),
                mime_type="application/pdf",
                size_bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                extraction_status="DONE",
                extracted={"fields": fields, "confidence": {name: 0.95 for name in fields}},
                min_confidence=0.95,
                created_at=at,
            )
        )
    db.flush()


def _create(db: Session, spec: SeedClaim, policy: Policy, owner: User) -> Claim:
    created = clock.utcnow() - timedelta(days=spec.filed_days_ago)
    filed = created.astimezone(clock.IST).date()
    claim = Claim(
        claim_number=f"TMP-{policy.id}-{spec.filed_days_ago}",
        policy=policy,
        user=owner,
        type=spec.type,
        cause=spec.cause,
        status=ClaimStatus.DRAFT.value,
        incident_date=filed - timedelta(days=spec.lag_days),
        description=spec.description,
        declared_claimed_paise=spec.declared_rupees * 100 if spec.declared_rupees else None,
        line_items=[
            ClaimLineItem(description=d, category=c, amount_paise=a * 100, source="USER") for d, c, a in spec.items
        ],
        created_at=created,
        updated_at=created,
    )
    claim_service.refresh_claimed_amount(claim, policy.idv_paise)
    db.add(claim)
    db.flush()
    claim.claim_number = f"CLM-{filed.year}-{claim.id:05d}"
    state_machine.record_creation(db, claim, owner.id, at=created)
    documents = _documents(spec, claim, owner.name, policy, filed)
    if spec.stage == "NEEDS_INFO":
        documents.pop("FIR", None)
    elif spec.type == "ACCIDENT" and claim.claimed_paise > 10_000_000:
        raise ValueError("Large seeded claims must expect NEEDS_INFO or include an FIR")
    _attach_documents(db, claim, documents, created)
    return claim


def _advance(db: Session, spec: SeedClaim, claim: Claim, reviewer: User) -> None:
    if spec.stage == "DRAFT":
        return
    at = claim.created_at + timedelta(minutes=5)
    state_machine.transition(
        db, claim, "SUBMITTED", role="customer", actor_id=claim.user_id, note="We've received your claim.", at=at
    )
    claim.intimation_date = at.astimezone(clock.IST).date()
    if spec.stage == "SUBMITTED":
        return
    state_machine.transition(db, claim, "AI_PROCESSING", role="system", note="Reading your documents.", at=at)
    if spec.stage == "AI_PROCESSING":
        return

    db.flush()
    target = processing.analyse(db, claim)
    if target != spec.stage:
        # Possible when someone filed claims of their own before seeding.
        logger.warning("Seed claim %s routed to %s, expected %s", claim.claim_number, target, spec.stage)
    at += timedelta(minutes=1)
    state_machine.transition(db, claim, target, role="system", note=processing.SYSTEM_NOTES[target], at=at)

    if claim.status == "UNDER_REVIEW" and spec.then:
        at += timedelta(hours=min(20, spec.filed_days_ago * 8))
    for action, *args in spec.then:
        db.flush()
        if action == "settle":
            at += timedelta(hours=min(48, spec.filed_days_ago * 4))
            adjuster_service.apply_settlement(db, claim, reviewer, at=at)
        elif action == "request":
            request = RequestInfoRequest(message=args[0], documents_needed=[args[1]], version=claim.version)
            adjuster_service.apply_request_info(db, claim, reviewer, request, at=at)
        else:
            amount = None
            if action == "accept":
                decision, amount = "PARTIAL", claim.decision["payable_paise"]
            elif action == "partial":
                decision, amount = "PARTIAL", args[1] * 100
            else:
                decision = action.upper()
            request = DecisionRequest(decision=decision, approved_paise=amount, reason=args[0], version=claim.version)
            adjuster_service.apply_decision(db, claim, reviewer, request, at=at)


def seed_claims(db: Session, users: dict[str, User], policies: dict[str, Policy]) -> int:
    reviewers = [users["arjun@demo.in"], users["kavita@demo.in"]]
    owners = {user.id: user for user in users.values()}
    created = 0
    for index, spec in enumerate(SEED_CLAIMS):
        policy = policies[spec.policy]
        exists = db.scalar(select(Claim.id).where(Claim.policy_id == policy.id, Claim.description == spec.description))
        if exists:
            continue
        claim = _create(db, spec, policy, owners[policy.user_id])
        _advance(db, spec, claim, reviewers[index % len(reviewers)])
        db.commit()
        created += 1
    return created
