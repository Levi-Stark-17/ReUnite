import re
from functools import lru_cache

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import Admin
from app.security import hash_password, verify_password
from app.services.audit import log_action
from app.services.login_limiter import limiter

_UNAUTH = {"WWW-Authenticate": "Bearer"}


@lru_cache
def _dummy_hash() -> str:
    return hash_password("not-a-real-password")


def validate_password(password: str) -> None:
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise AppError(422, "Password must be at least 8 characters and contain a letter and a digit.")


def create_first_admin(db: Session, *, username: str, email: str, password: str) -> Admin:
    """The system has exactly one admin account; there is no API to create more."""
    if db.scalar(select(func.count()).select_from(Admin)) > 0:
        raise AppError(409, "An admin already exists. Only one admin account is allowed.")
    validate_password(password)
    admin = Admin(username=username.strip().lower(), email=email.strip().lower(),
                  password_hash=hash_password(password))
    db.add(admin)
    db.flush()
    log_action(db, admin.id, "ADMIN_CREATED", "admin", admin.id, {"username": admin.username})
    db.commit()
    return admin


def authenticate(db: Session, username: str, password: str) -> Admin:
    key = username.strip().lower()
    limiter.check(key)
    admin = db.scalar(select(Admin).where(Admin.username == key))
    # Always run one hash verification so timing does not reveal whether the user exists.
    password_ok = verify_password(password, admin.password_hash if admin else _dummy_hash())
    if not (admin and admin.is_active and password_ok):
        limiter.record_failure(key)
        log_action(db, admin.id if admin else None, "LOGIN_FAILED", "admin",
                   admin.id if admin else None, {"username": key[:50]})
        db.commit()
        raise AppError(401, "Incorrect username or password.", headers=_UNAUTH)
    limiter.reset(key)
    log_action(db, admin.id, "LOGIN_SUCCESS", "admin", admin.id)
    db.commit()
    return admin
