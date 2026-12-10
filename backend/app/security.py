"""Password hashing (PBKDF2-HMAC-SHA256) and JWT access tokens."""
import base64
import hashlib
import hmac
import secrets
from datetime import timedelta

import jwt

from app.config import get_settings
from app.errors import AppError
from app.models import utcnow

ALGORITHM = "HS256"
_UNAUTH = {"WWW-Authenticate": "Bearer"}


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _pbkdf2(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)


def hash_password(password: str) -> str:
    iterations = get_settings().pbkdf2_iterations
    salt = secrets.token_bytes(16)
    return f"pbkdf2_sha256${iterations}${_b64(salt)}${_b64(_pbkdf2(password, salt, iterations))}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt, digest = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        expected = base64.b64decode(digest)
        actual = _pbkdf2(password, base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def create_access_token(admin_id: int) -> tuple[str, int]:
    s = get_settings()
    now = utcnow()
    expires = timedelta(minutes=s.access_token_expire_minutes)
    payload = {"sub": str(admin_id), "iat": now, "exp": now + expires}
    return jwt.encode(payload, s.secret_key, algorithm=ALGORITHM), int(expires.total_seconds())


def decode_access_token(token: str) -> int:
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM],
                             options={"require": ["exp", "sub"]})
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError):
        raise AppError(401, "Invalid or expired token.", headers=_UNAUTH)
