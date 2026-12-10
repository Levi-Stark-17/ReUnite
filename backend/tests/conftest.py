import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.config import get_settings
from app.database import Base, get_db, make_engine
from app.main import app
from app.seed_data import seed_categories
from app.services.auth import create_first_admin
from app.services.login_limiter import limiter
from app.services.mailer import get_mailer


@pytest.fixture(autouse=True)
def _env(monkeypatch, tmp_path):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "0")
    monkeypatch.setenv("PBKDF2_ITERATIONS", "1000")  # fast hashing in tests
    get_settings.cache_clear()
    limiter.reset_all()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def engine():
    e = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(e)
    with sessionmaker(bind=e)() as s:
        seed_categories(s)
    yield e
    e.dispose()


@pytest.fixture()
def db(engine):
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    yield session
    session.close()


class FakeMailer:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to, subject, body):
        self.sent.append((to, subject, body))

    def last_code(self) -> str:
        return re.search(r"verification code is (\d{6})", self.sent[-1][2]).group(1)


@pytest.fixture()
def mailer():
    return FakeMailer()


@pytest.fixture()
def client(engine, mailer):
    Session = sessionmaker(bind=engine, expire_on_commit=False)

    def _get_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_mailer] = lambda: mailer
    yield TestClient(app)
    app.dependency_overrides.clear()


ADMIN_PASSWORD = "Admin@12345"


@pytest.fixture()
def admin(db):
    return create_first_admin(db, username="admin", email="admin@example.com", password=ADMIN_PASSWORD)


@pytest.fixture()
def auth(client, admin):
    r = client.post("/api/admin/login", data={"username": "admin", "password": ADMIN_PASSWORD})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
