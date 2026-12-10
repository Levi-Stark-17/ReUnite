from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.enums import ReportType
from app.schemas import ClaimCreate, ClaimCreated, ClaimTrackOut, OtpSentOut, OtpVerifyIn
from app.services import claims as claim_service
from app.services import otp as otp_service
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import OutgoingEmail, otp_email, queue_email, send_and_record
from app.services.reports import get_report
from app.utils import mask_email

router = APIRouter(prefix="/api/claims", tags=["claims"])


def _claim_otp_email(db: Session, lost, code: str) -> OutgoingEmail:
    subject, body, stored = otp_email(lost, code, get_settings().otp_expire_minutes, purpose="claim")
    return queue_email(db, to=lost.reporter_email, subject=subject, body=body,
                       report_id=lost.id, stored_body=stored)


@router.post("", response_model=ClaimCreated, status_code=201)
def create_claim(data: ClaimCreate, background: BackgroundTasks, db: Session = Depends(get_db),
                 mailer: Mailer = Depends(get_mailer)):
    """Start a claim for a lost report that has a confirmed match. An OTP is emailed to the
    email address registered on the lost report."""
    try:
        claim, lost = claim_service.create_claim(db, data)
        code = otp_service.issue_otp(db, lost, enforce_cooldown=False, claim=claim)
        email = _claim_otp_email(db, lost, code)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return ClaimCreated(
        tracking_code=lost.tracking_code, status=claim.status, otp_sent_to=mask_email(lost.reporter_email),
        otp_expires_in_seconds=get_settings().otp_expire_minutes * 60,
        message="OTP sent. Verify it to submit your claim for admin review.")


@router.post("/{tracking_code}/otp/verify", response_model=ClaimTrackOut)
def verify_claim_otp(tracking_code: str, body: OtpVerifyIn, db: Session = Depends(get_db)):
    lost = get_report(db, tracking_code, ReportType.LOST)
    claim = claim_service.latest_claim(db, lost)
    otp_service.verify_claim_otp(db, claim, lost, body.code)
    return claim_service.to_claim_track_out(claim, lost)


@router.post("/{tracking_code}/otp/resend", response_model=OtpSentOut)
def resend_claim_otp(tracking_code: str, background: BackgroundTasks, db: Session = Depends(get_db),
                     mailer: Mailer = Depends(get_mailer)):
    from app.enums import ClaimStatus
    from app.errors import AppError
    lost = get_report(db, tracking_code, ReportType.LOST)
    claim = claim_service.latest_claim(db, lost)
    if claim.status != ClaimStatus.PENDING_OTP:
        raise AppError(409, "This claim does not need OTP verification.")
    try:
        code = otp_service.issue_otp(db, lost, enforce_cooldown=True, claim=claim)
        email = _claim_otp_email(db, lost, code)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return OtpSentOut(otp_sent_to=mask_email(lost.reporter_email),
                      otp_expires_in_seconds=get_settings().otp_expire_minutes * 60,
                      message="A new OTP has been sent. Older codes no longer work.")


@router.get("/{tracking_code}", response_model=ClaimTrackOut)
def track_claim(tracking_code: str, db: Session = Depends(get_db)):
    lost = get_report(db, tracking_code, ReportType.LOST)
    return claim_service.to_claim_track_out(claim_service.latest_claim(db, lost), lost)
