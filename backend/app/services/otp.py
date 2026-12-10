import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import ClaimStatus, CollectionStatus, ReportStatus, ReportType
from app.errors import AppError
from app.models import Claim, CollectionRequest, OtpVerification, Report, utcnow
from app.utils import as_utc


def generate_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def hash_code(code: str, key: str) -> str:
    """HMAC-SHA256 keyed with SECRET_KEY and bound to the subject. Raw OTP is never stored."""
    return hmac.new(get_settings().secret_key.encode(), f"{key}:{code}".encode(), hashlib.sha256).hexdigest()


def _scope(report: Report, claim: Claim | None, collection: CollectionRequest | None):
    """(sql conditions, hash key, purpose) for the thing being verified."""
    if collection is not None:
        return (OtpVerification.collection_request_id == collection.id,), f"collection:{collection.id}", "COLLECTION"
    if claim is not None:
        return (OtpVerification.claim_id == claim.id,), f"claim:{claim.id}", "CLAIM"
    return ((OtpVerification.report_id == report.id, OtpVerification.purpose == "REPORT"),
            f"report:{report.id}", "REPORT")


def issue_otp(db: Session, report: Report, *, enforce_cooldown: bool, claim: Claim | None = None,
              collection: CollectionRequest | None = None, email: str | None = None) -> str:
    """`email` overrides the destination (collection requests); otherwise the report's registered email."""
    s = get_settings()
    now = utcnow()
    to_email = email or report.reporter_email
    conds, key, purpose = _scope(report, claim, collection)
    existing = list(db.scalars(select(OtpVerification).where(*conds).order_by(OtpVerification.id.desc())))

    if len(existing) >= s.otp_max_per_report:
        raise AppError(429, "OTP request limit reached.")

    if enforce_cooldown and existing:
        elapsed = (now - as_utc(existing[0].created_at)).total_seconds()
        wait = s.otp_resend_cooldown_seconds - elapsed
        if wait > 0:
            raise AppError(429, f"Please wait {int(wait) + 1} seconds before requesting a new OTP.")

    recent = db.scalar(
        select(func.count()).select_from(OtpVerification).where(
            OtpVerification.email == to_email,
            OtpVerification.created_at >= now - timedelta(hours=1),
        )
    )
    if recent >= s.otp_max_per_email_per_hour:
        raise AppError(429, "Too many OTP requests for this email. Try again later.")

    for old in existing:  # invalidate previous codes
        if not old.verified and as_utc(old.expires_at) > now:
            old.expires_at = now

    code = generate_code()
    db.add(OtpVerification(
        report_id=report.id, claim_id=claim.id if claim else None,
        collection_request_id=collection.id if collection else None, purpose=purpose,
        email=to_email, code_hash=hash_code(code, key),
        expires_at=now + timedelta(minutes=s.otp_expire_minutes),
    ))
    db.flush()
    return code


def _consume(db: Session, report: Report, claim, collection, code: str) -> None:
    """Checks expiry / attempts / hash and marks the OTP verified. Caller changes state and commits."""
    s = get_settings()
    conds, key, _ = _scope(report, claim, collection)
    otp = db.scalar(select(OtpVerification).where(*conds, OtpVerification.verified.is_(False))
                    .order_by(OtpVerification.id.desc()))
    if otp is None:
        raise AppError(400, "No active OTP. Please request a new one.")
    if as_utc(otp.expires_at) <= utcnow():
        raise AppError(400, "OTP expired. Please request a new one.")
    if otp.attempts >= s.otp_max_attempts:
        raise AppError(429, "Too many wrong attempts. Please request a new OTP.")

    if not hmac.compare_digest(otp.code_hash, hash_code(code, key)):
        otp.attempts += 1
        db.commit()  # persist the failed attempt before raising
        raise AppError(400, f"Incorrect OTP. {s.otp_max_attempts - otp.attempts} attempt(s) left.")
    otp.verified = True


def verify_otp(db: Session, report: Report, code: str) -> None:
    """Lost-report OTP: PENDING_OTP -> PENDING_REVIEW."""
    if report.type != ReportType.LOST or report.status != ReportStatus.PENDING_OTP:
        raise AppError(409, "This report does not need OTP verification.")
    _consume(db, report, None, None, code)
    report.status = ReportStatus.PENDING_REVIEW
    db.commit()


def verify_claim_otp(db: Session, claim: Claim, report: Report, code: str) -> None:
    """Claim OTP: PENDING_OTP -> PENDING (admin verification)."""
    if claim.status != ClaimStatus.PENDING_OTP:
        raise AppError(409, "This claim does not need OTP verification.")
    _consume(db, report, claim, None, code)
    claim.status = ClaimStatus.PENDING
    db.commit()


def verify_collection_otp(db: Session, req: CollectionRequest, found: Report, code: str) -> None:
    """Collection OTP: PENDING_OTP -> PENDING (admin review)."""
    if req.status != CollectionStatus.PENDING_OTP:
        raise AppError(409, "This request does not need OTP verification.")
    _consume(db, found, None, req, code)
    req.status = CollectionStatus.PENDING
    db.commit()
