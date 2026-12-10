from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.enums import CollectionStatus, ItemStatus, ReportType
from app.errors import AppError
from app.models import Item, Report
from app.schemas import (CollectionRequestCreate, CollectionRequestCreated, CollectionTrackOut, OtpSentOut,
                         OtpVerifyIn, PublicItemOut, PublicItemPage)
from app.services import collection as svc
from app.services import otp as otp_service
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import OutgoingEmail, collection_otp_email, queue_email, send_and_record
from app.utils import mask_email

router = APIRouter(prefix="/api/collection", tags=["collection"])


def _otp_email(db: Session, req, found, code: str) -> OutgoingEmail:
    subject, body, stored = collection_otp_email(req.requester_name, found.item_name, req.reference, code,
                                                 get_settings().otp_expire_minutes)
    return queue_email(db, to=req.requester_email, subject=subject, body=body, report_id=found.id,
                       stored_body=stored)


@router.get("/items", response_model=PublicItemPage)
def list_open_items(
    category_id: int | None = None,
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Public: items the admin has opened for collection by any user."""
    conds = [Report.type == ReportType.FOUND, Item.status == ItemStatus.OPEN_FOR_COLLECTION]
    if category_id:
        conds.append(Report.category_id == category_id)
    if q:
        conds.append(Report.item_name.ilike(f"%{q.strip()}%"))
    base = select(Report).join(Item, Item.report_id == Report.id).where(*conds)
    total = db.scalar(select(func.count()).select_from(base.subquery()))
    rows = db.scalars(base.order_by(Item.opened_for_collection_at.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return PublicItemPage(items=[svc.to_public_item(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/items/{tracking_code}", response_model=PublicItemOut)
def get_open_item(tracking_code: str, db: Session = Depends(get_db)):
    found, _ = svc.get_open_item(db, tracking_code)
    return svc.to_public_item(found)


@router.post("/requests", response_model=CollectionRequestCreated, status_code=201)
def create_request(data: CollectionRequestCreate, background: BackgroundTasks, db: Session = Depends(get_db),
                   mailer: Mailer = Depends(get_mailer)):
    """Anyone may request an open item. The OTP proves they control the email they gave."""
    try:
        req, found = svc.create_request(db, data)
        code = otp_service.issue_otp(db, found, enforce_cooldown=False, collection=req, email=req.requester_email)
        email = _otp_email(db, req, found, code)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return CollectionRequestCreated(
        reference=req.reference, status=req.status, otp_sent_to=mask_email(req.requester_email),
        otp_expires_in_seconds=get_settings().otp_expire_minutes * 60,
        message="OTP sent. Verify it to submit your request for admin review.")


@router.post("/requests/{reference}/otp/verify", response_model=CollectionTrackOut)
def verify_otp(reference: str, body: OtpVerifyIn, db: Session = Depends(get_db)):
    req = svc.get_request(db, reference)
    svc.verify_request(db, req, body.code)
    return svc.to_track_out(req)


@router.post("/requests/{reference}/otp/resend", response_model=OtpSentOut)
def resend_otp(reference: str, background: BackgroundTasks, db: Session = Depends(get_db),
               mailer: Mailer = Depends(get_mailer)):
    req = svc.get_request(db, reference)
    if req.status != CollectionStatus.PENDING_OTP:
        raise AppError(409, "This request does not need OTP verification.")
    found = req.item.report
    try:
        code = otp_service.issue_otp(db, found, enforce_cooldown=True, collection=req, email=req.requester_email)
        email = _otp_email(db, req, found, code)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return OtpSentOut(otp_sent_to=mask_email(req.requester_email),
                      otp_expires_in_seconds=get_settings().otp_expire_minutes * 60,
                      message="A new OTP has been sent. Older codes no longer work.")


@router.get("/requests/{reference}", response_model=CollectionTrackOut)
def track_request(reference: str, db: Session = Depends(get_db)):
    return svc.to_track_out(svc.get_request(db, reference))
