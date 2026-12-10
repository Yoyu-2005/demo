from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Policy


def get_by_id(db: Session, policy_id: int) -> Policy | None:
    return db.get(Policy, policy_id)


def list_for_user(db: Session, user_id: int, offset: int, limit: int) -> tuple[list[Policy], int]:
    owned = Policy.user_id == user_id
    total = db.scalar(select(func.count()).select_from(Policy).where(owned))
    rows = db.scalars(select(Policy).where(owned).order_by(Policy.id).offset(offset).limit(limit))
    return list(rows), total
