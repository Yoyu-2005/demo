from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import NotFoundError
from app.models import Policy, User
from app.repositories import policies
from app.schemas.common import Page, PageParams
from app.schemas.policy import PolicyOut


def to_out(policy: Policy) -> PolicyOut:
    out = PolicyOut.model_validate(policy)
    out.is_active = policy.start_date <= clock.today() <= policy.end_date
    return out


def get_owned(db: Session, user: User, policy_id: int) -> Policy:
    """404 for both missing and someone else's policy, so ids cannot be probed."""
    policy = policies.get_by_id(db, policy_id)
    if policy is None or policy.user_id != user.id:
        raise NotFoundError("We could not find that policy.", code="POLICY_NOT_FOUND")
    return policy


def list_owned(db: Session, user: User, params: PageParams) -> Page[PolicyOut]:
    rows, total = policies.list_for_user(db, user.id, params.offset, params.page_size)
    return Page(items=[to_out(p) for p in rows], total=total, page=params.page, page_size=params.page_size)
