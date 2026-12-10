from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_customer
from app.db.session import get_db
from app.models import User
from app.schemas.common import Page, PageParams
from app.schemas.policy import PolicyOut
from app.services import policies

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("", response_model=Page[PolicyOut])
def list_policies(
    params: PageParams = Depends(), user: User = Depends(require_customer), db: Session = Depends(get_db)
):
    return policies.list_owned(db, user, params)


@router.get("/{policy_id}", response_model=PolicyOut)
def get_policy(policy_id: int, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    return policies.to_out(policies.get_owned(db, user, policy_id))
