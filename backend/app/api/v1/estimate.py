from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_customer
from app.db.session import get_db
from app.models import User
from app.schemas.estimate import EstimateRequest, EstimateResponse
from app.services import estimator

router = APIRouter(tags=["estimate"])


@router.post("/estimate", response_model=EstimateResponse)
def estimate(data: EstimateRequest, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    return estimator.estimate(db, user, data)
