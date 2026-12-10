from functools import lru_cache

from sqlalchemy.orm import Session

from app.core.errors import UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.repositories import users
from app.schemas.auth import TokenResponse, UserOut


@lru_cache
def _dummy_hash() -> str:
    return hash_password("not-a-real-password")


def login(db: Session, email: str, password: str) -> TokenResponse:
    user = users.get_by_email(db, email)
    # Verify against a dummy hash for unknown emails so timing does not reveal which accounts exist.
    valid = verify_password(password, user.password_hash if user else _dummy_hash())
    if user is None or not valid:
        raise UnauthorizedError("Incorrect email or password.", code="INVALID_CREDENTIALS")
    return TokenResponse(
        access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user)
    )
