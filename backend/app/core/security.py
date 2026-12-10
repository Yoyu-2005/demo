from datetime import timedelta

import bcrypt
import jwt

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import UnauthorizedError

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:  # bcrypt refuses passwords longer than 72 bytes
        return False


def create_access_token(user_id: int, role: str, expires_minutes: int | None = None) -> str:
    settings = get_settings()
    now = utcnow()
    lifetime = settings.jwt_expire_minutes if expires_minutes is None else expires_minutes
    payload = {"sub": str(user_id), "role": role, "iat": now, "exp": now + timedelta(minutes=lifetime)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    try:
        payload = jwt.decode(
            token, get_settings().jwt_secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp"]}
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise UnauthorizedError("Your session has expired. Please sign in again.") from exc
