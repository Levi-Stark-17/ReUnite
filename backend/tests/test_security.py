from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import get_settings
from app.errors import AppError
from app.security import create_access_token, decode_access_token, hash_password, verify_password
from app.services.auth import create_first_admin


def test_password_hash_roundtrip_and_salting():
    h1, h2 = hash_password("Secret123"), hash_password("Secret123")
    assert h1 != h2 and "Secret123" not in h1
    assert verify_password("Secret123", h1) and not verify_password("secret123", h1)
    assert not verify_password("x", "garbage")


def test_token_roundtrip_and_rejections():
    token, _ = create_access_token(7)
    assert decode_access_token(token) == 7
    with pytest.raises(AppError):
        decode_access_token(token + "x")
    expired = jwt.encode({"sub": "7", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                         get_settings().secret_key, algorithm="HS256")
    with pytest.raises(AppError):
        decode_access_token(expired)
    wrong_key = jwt.encode({"sub": "7", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
                           "another-secret-key-another-secret-key", algorithm="HS256")
    with pytest.raises(AppError):
        decode_access_token(wrong_key)


def test_only_one_admin_allowed(db, admin):
    with pytest.raises(AppError) as e:
        create_first_admin(db, username="second", email="s@example.com", password="Another123")
    assert e.value.status_code == 409


def test_weak_password_rejected(db):
    for pw in ("short1", "onlyletters", "12345678"):
        with pytest.raises(AppError):
            create_first_admin(db, username="a", email="a@example.com", password=pw)
