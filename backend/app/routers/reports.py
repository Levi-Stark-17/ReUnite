import json
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.enums import ReportType
from app.errors import AppError
from app.models import Category
from app.schemas import (CategoryOut, FoundReportCreated, LostReportCreated, OtpSentOut,
                         OtpVerifyIn, ReportCreate, ReportTrackOut)
from app.services import otp as otp_service
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import OutgoingEmail, otp_email, queue_email, send_and_record
from app.services.reports import create_report, get_report, to_track_out
from app.services.storage import delete_image, save_image
from app.utils import mask_email

router = APIRouter(prefix="/api", tags=["reports"])


def report_form(
    item_name: str = Form(...),
    description: str = Form(""),
    category_id: int = Form(...),
    color: str | None = Form(None),
    brand: str | None = Form(None),
    location: str = Form(...),
    event_date: date = Form(...),
    reporter_name: str = Form(...),
    reporter_email: str = Form(...),
    reporter_phone: str | None = Form(None),
) -> ReportCreate:
    try:
        return ReportCreate(
            item_name=item_name, description=description, category_id=category_id, color=color,
            brand=brand, location=location, event_date=event_date, reporter_name=reporter_name,
            reporter_email=reporter_email, reporter_phone=reporter_phone,
        )
    except ValidationError as e:
        raise AppError(422, "Invalid report data.", errors=json.loads(e.json()))


def _otp_email(db: Session, report, code: str) -> OutgoingEmail:
    minutes = get_settings().otp_expire_minutes
    subject, body, stored = otp_email(report, code, minutes)
    return queue_email(db, to=report.reporter_email, subject=subject, body=body,
                       report_id=report.id, stored_body=stored)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.post("/reports/lost", response_model=LostReportCreated, status_code=201)
def create_lost_report(
    background: BackgroundTasks,
    data: ReportCreate = Depends(report_form),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    mailer: Mailer = Depends(get_mailer),
):
    """Lost reports need email OTP verification before they reach admin review."""
    image_name = save_image(image) if image and image.filename else None
    try:
        report = create_report(db, data, ReportType.LOST, image_name)
        code = otp_service.issue_otp(db, report, enforce_cooldown=False)
        email = _otp_email(db, report, code)
        db.commit()
    except Exception:
        db.rollback()
        delete_image(image_name)
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    s = get_settings()
    return LostReportCreated(
        tracking_code=report.tracking_code, status=report.status,
        otp_sent_to=mask_email(report.reporter_email),
        otp_expires_in_seconds=s.otp_expire_minutes * 60,
        message="OTP sent. Verify it to submit your lost report.",
    )


@router.post("/reports/lost/{tracking_code}/otp/verify", response_model=ReportTrackOut)
def verify_lost_report_otp(tracking_code: str, body: OtpVerifyIn, db: Session = Depends(get_db)):
    report = get_report(db, tracking_code, ReportType.LOST)
    otp_service.verify_otp(db, report, body.code)
    return to_track_out(report)


@router.post("/reports/lost/{tracking_code}/otp/resend", response_model=OtpSentOut)
def resend_lost_report_otp(
    tracking_code: str,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    mailer: Mailer = Depends(get_mailer),
):
    from app.enums import ReportStatus
    report = get_report(db, tracking_code, ReportType.LOST)
    if report.status != ReportStatus.PENDING_OTP:
        raise AppError(409, "This report does not need OTP verification.")
    try:
        code = otp_service.issue_otp(db, report, enforce_cooldown=True)
        email = _otp_email(db, report, code)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return OtpSentOut(
        otp_sent_to=mask_email(report.reporter_email),
        otp_expires_in_seconds=get_settings().otp_expire_minutes * 60,
        message="A new OTP has been sent. Older codes no longer work.",
    )


@router.post("/reports/found", response_model=FoundReportCreated, status_code=201)
def create_found_report(
    data: ReportCreate = Depends(report_form),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    """Found reports need no OTP; they go straight to admin review."""
    image_name = save_image(image) if image and image.filename else None
    try:
        report = create_report(db, data, ReportType.FOUND, image_name)
        db.commit()
    except Exception:
        db.rollback()
        delete_image(image_name)
        raise
    return FoundReportCreated(
        tracking_code=report.tracking_code, status=report.status,
        message="Thank you! Your found report is waiting for admin review.",
    )


@router.get("/reports/track/{tracking_code}", response_model=ReportTrackOut)
def track_report(tracking_code: str, db: Session = Depends(get_db)):
    return to_track_out(get_report(db, tracking_code))
