from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Claim, ClaimEvent


@dataclass
class ClaimFilters:
    user_id: int | None = None
    status: str | None = None
    type: str | None = None
    risk_level: str | None = None
    search: str | None = None
    sort: str = "newest"


def get_by_id(db: Session, claim_id: int) -> Claim | None:
    return db.get(Claim, claim_id)


def search(db: Session, filters: ClaimFilters, offset: int, limit: int) -> tuple[list[Claim], int]:
    conditions = []
    if filters.user_id is not None:
        conditions.append(Claim.user_id == filters.user_id)
    if filters.status:
        conditions.append(Claim.status == filters.status)
    if filters.type:
        conditions.append(Claim.type == filters.type)
    if filters.risk_level:
        conditions.append(Claim.risk_level == filters.risk_level)
    if filters.search:
        conditions.append(Claim.claim_number.icontains(filters.search, autoescape=True))

    order = {
        "newest": (Claim.created_at.desc(), Claim.id.desc()),
        "oldest": (Claim.created_at.asc(), Claim.id.asc()),
        # Riskiest first, then the ones waiting longest.
        "risk": (func.coalesce(Claim.risk_score, -1).desc(), Claim.created_at.asc(), Claim.id.asc()),
    }[filters.sort]

    total = db.scalar(select(func.count()).select_from(Claim).where(*conditions))
    statement = (
        select(Claim)
        .where(*conditions)
        .options(selectinload(Claim.policy), selectinload(Claim.user), selectinload(Claim.assigned_adjuster))
        .order_by(*order)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement)), total


def list_events(db: Session, claim_id: int) -> list[ClaimEvent]:
    return list(db.scalars(select(ClaimEvent).where(ClaimEvent.claim_id == claim_id).order_by(ClaimEvent.id)))


def count_other_claims(db: Session, policy_id: int, claim_id: int, since: datetime) -> int:
    """Other filed (non-draft) claims on the same policy."""
    return db.scalar(
        select(func.count())
        .select_from(Claim)
        .where(
            Claim.policy_id == policy_id,
            Claim.id != claim_id,
            Claim.status != "DRAFT",
            Claim.created_at >= since,
        )
    )


def all_with_events(db: Session) -> list[Claim]:
    return list(db.scalars(select(Claim).options(selectinload(Claim.events)).order_by(Claim.id)))
