from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_adjuster
from app.db.session import get_db
from app.models import User
from app.schemas.adjuster import DecisionRequest, RequestInfoRequest, SettleRequest
from app.schemas.claim import ClaimAdjusterView
from app.schemas.explanation import SummaryOut
from app.services import adjuster, claims, explanation

router = APIRouter(prefix="/adjuster/claims", tags=["adjuster"])


@router.post("/{claim_id}/decision", response_model=ClaimAdjusterView)
def decide(
    claim_id: int,
    data: DecisionRequest,
    user: User = Depends(require_adjuster),
    db: Session = Depends(get_db),
):
    return claims.view(db, adjuster.decide(db, user, claim_id, data), user)


@router.post("/{claim_id}/request-info", response_model=ClaimAdjusterView)
def request_info(
    claim_id: int,
    data: RequestInfoRequest,
    user: User = Depends(require_adjuster),
    db: Session = Depends(get_db),
):
    return claims.view(db, adjuster.request_info(db, user, claim_id, data), user)


@router.post("/{claim_id}/settle", response_model=ClaimAdjusterView)
def settle(
    claim_id: int,
    data: SettleRequest | None = None,
    user: User = Depends(require_adjuster),
    db: Session = Depends(get_db),
):
    version = data.version if data else None
    return claims.view(db, adjuster.settle(db, user, claim_id, version), user)


@router.get("/{claim_id}/summary", response_model=SummaryOut)
def summary(claim_id: int, user: User = Depends(require_adjuster), db: Session = Depends(get_db)):
    return explanation.summarize(db, user, claim_id)
