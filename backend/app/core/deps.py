from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.repositories import users

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    if credentials is None:
        raise UnauthorizedError()
    user = users.get_by_id(db, decode_access_token(credentials.credentials))
    if user is None:
        raise UnauthorizedError()
    return user


def require_role(role: str) -> Callable[..., User]:
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role != role:
            raise ForbiddenError()
        return user

    return dependency


require_customer = require_role("customer")
require_adjuster = require_role("adjuster")
