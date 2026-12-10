from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_customer
from app.db.session import get_db
from app.models import User
from app.models.enums import ClaimStatus, ClaimType
from app.repositories.claims import ClaimFilters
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
from app.schemas.explanation import ExplanationOut
from app.services import claims, explanation, processing

router = APIRouter(prefix="/claims", tags=["claims"])


@router.post("", response_model=ClaimCustomerView, status_code=201)
def create_claim(data: ClaimCreate, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    return claims.view(db, claims.create(db, user, data), user)


@router.patch("/{claim_id}", response_model=ClaimCustomerView)
def update_claim(
    claim_id: int, data: ClaimUpdate, user: User = Depends(require_customer), db: Session = Depends(get_db)
):
    return claims.view(db, claims.update(db, user, claim_id, data), user)


@router.post("/{claim_id}/submit", response_model=ClaimCustomerView)
def submit_claim(
    claim_id: int,
    background: BackgroundTasks,
    user: User = Depends(require_customer),
    db: Session = Depends(get_db),
):
    claim = claims.submit(db, user, claim_id)
    background.add_task(processing.process_claim, claim.id)
    return claims.view(db, claim, user)


@router.get("", response_model=Page[AdjusterClaimListItem] | Page[ClaimListItem])
def list_claims(
    status: ClaimStatus | None = None,
    type: ClaimType | None = None,
    risk: Literal["LOW", "MEDIUM", "HIGH"] | None = None,
    q: str | None = Query(None, max_length=40, description="Search by claim number"),
    sort: Literal["newest", "oldest", "risk"] = "newest",
    params: PageParams = Depends(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filters = ClaimFilters(status=status, type=type, risk_level=risk, search=q, sort=sort)
    return claims.list_claims(db, user, filters, params)


@router.get("/{claim_id}", response_model=ClaimAdjusterView | ClaimCustomerView)
def get_claim(claim_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return claims.view(db, claims.get_visible(db, user, claim_id), user)


@router.get("/{claim_id}/events", response_model=list[EventOut])
def claim_events(claim_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return claims.events(db, user, claim_id)


@router.get("/{claim_id}/explanation", response_model=ExplanationOut)
def claim_explanation(
    claim_id: int,
    lang: Literal["en", "hi", "kn"] = "en",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return explanation.explain(db, user, claim_id, lang)
