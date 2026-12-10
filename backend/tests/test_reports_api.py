from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import NotificationStatus, ReportStatus
from app.models import Notification, OtpVerification, utcnow
from app.utils import mask_email

FORM = {
    "item_name": "Black leather wallet", "description": "Has a metro card inside",
    "category_id": "4", "color": "Black", "brand": "Wildcraft", "location": "Central Library",
    "event_date": "2026-10-20", "reporter_name": "Manjeet", "reporter_email": "manjeet@example.com",
    "reporter_phone": "9876543210",
}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def create_lost(client, **over):
    return client.post("/api/reports/lost", data={**FORM, **over})


def test_categories_endpoint(client):
    r = client.get("/api/categories")
    assert r.status_code == 200 and any(c["name"] == "Keys" for c in r.json())


def test_lost_report_needs_otp_then_goes_to_review(client, mailer):
    r = create_lost(client)
    assert r.status_code == 201
    code = r.json()["tracking_code"]
    assert r.json()["status"] == "PENDING_OTP"
    assert len(mailer.sent) == 1 and mailer.sent[0][0] == "manjeet@example.com"

    bad = client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": "000000"})
    assert bad.status_code == 400 and "4 attempt(s) left" in bad.json()["detail"]

    ok = client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": mailer.last_code()})
    assert ok.status_code == 200 and ok.json()["status"] == "PENDING_REVIEW"
    assert client.get(f"/api/reports/track/{code}").json()["status"] == "PENDING_REVIEW"


def test_found_report_skips_otp(client, mailer):
    r = client.post("/api/reports/found", data=FORM)
    assert r.status_code == 201 and r.json()["status"] == "PENDING_REVIEW"
    assert mailer.sent == []


def test_otp_locks_after_max_attempts(client, mailer):
    code = create_lost(client).json()["tracking_code"]
    for _ in range(get_settings().otp_max_attempts):
        assert client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": "000000"}).status_code == 400
    locked = client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": mailer.last_code()})
    assert locked.status_code == 429


def test_expired_otp_rejected(client, engine, mailer):
    code = create_lost(client).json()["tracking_code"]
    with Session(engine) as s:
        otp = s.scalars(select(OtpVerification)).first()
        otp.expires_at = utcnow() - timedelta(minutes=1)
        s.commit()
    r = client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": mailer.last_code()})
    assert r.status_code == 400 and "expired" in r.json()["detail"]


def test_resend_invalidates_old_code(client, mailer):
    code = create_lost(client).json()["tracking_code"]
    old = mailer.last_code()
    assert client.post(f"/api/reports/lost/{code}/otp/resend").status_code == 200
    new = mailer.last_code()
    if old != new:
        assert client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": old}).status_code == 400
    assert client.post(f"/api/reports/lost/{code}/otp/verify", json={"code": new}).status_code == 200


def test_resend_cooldown(client, monkeypatch):
    monkeypatch.setenv("OTP_RESEND_COOLDOWN_SECONDS", "60")
    get_settings.cache_clear()
    code = create_lost(client).json()["tracking_code"]
    assert client.post(f"/api/reports/lost/{code}/otp/resend").status_code == 429


def test_otp_not_stored_in_plaintext(client, engine, mailer):
    create_lost(client)
    otp = mailer.last_code()
    with Session(engine) as s:
        assert s.scalars(select(OtpVerification)).first().code_hash != otp
        n = s.scalars(select(Notification)).first()
        assert otp not in n.body
        assert n.status == NotificationStatus.SENT


def test_validation_errors(client):
    assert create_lost(client, event_date="2099-01-01").status_code == 422
    assert create_lost(client, reporter_email="not-an-email").status_code == 422
    assert create_lost(client, category_id="999").status_code == 422


def test_image_upload_checks_real_file_type(client):
    fake = client.post("/api/reports/found", data=FORM, files={"image": ("x.png", b"just text", "image/png")})
    assert fake.status_code == 422
    good = client.post("/api/reports/found", data=FORM, files={"image": ("x.png", PNG, "image/png")})
    assert good.status_code == 201
    track = client.get(f"/api/reports/track/{good.json()['tracking_code']}").json()
    assert track["image_url"].startswith("/uploads/") and track["image_url"].endswith(".png")


def test_tracking_is_public_but_masked(client):
    code = create_lost(client).json()["tracking_code"]
    body = client.get(f"/api/reports/track/{code.lower()}").json()
    assert body["reporter_email_masked"] == "m******@example.com"
    assert "reporter_phone" not in body and "reporter_email" not in body
    assert client.get("/api/reports/track/LF-NOPE0000").status_code == 404


def test_mask_email():
    assert mask_email("ab@x.com") == "a*@x.com"
