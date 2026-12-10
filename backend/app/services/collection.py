from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import CollectionStatus, ItemStatus, ReportStatus, ReportType
from app.errors import AppError
from app.models import Admin, CollectionRequest, HandoverRecord, Item, Report, utcnow
from app.schemas import (CollectionAdminOut, CollectionRequestCreate, CollectionTrackOut, HandoverIn,
                         PublicItemOut)
from app.services import otp as otp_service
from app.services.audit import log_action
from app.services.claims import to_handover_out
from app.services.matching import _brief
from app.services.notifications import OutgoingEmail, queue_email
from app.services.reports import get_report

ACTIVE = (CollectionStatus.PENDING, CollectionStatus.APPROVED)


# ------------------------------------------------------------------ public side
def to_public_item(report: Report) -> PublicItemOut:
    return PublicItemOut(tracking_code=report.tracking_code, item_name=report.item_name,
                         category=report.category.name, color=report.color, location=report.location,
                         found_date=report.event_date, opened_at=report.item.opened_for_collection_at)


def get_open_item(db: Session, tracking_code: str) -> tuple[Report, Item]:
    found = get_report(db, tracking_code, ReportType.FOUND)
    item = found.item
    if item is None or item.status != ItemStatus.OPEN_FOR_COLLECTION:
        raise AppError(404, "This item is not open for collection.")  # same answer for every other state
    return found, item


def create_request(db: Session, data: CollectionRequestCreate) -> tuple[CollectionRequest, Report]:
    found, item = get_open_item(db, data.tracking_code)
    email = data.requester_email.lower()
    existing = list(db.scalars(select(CollectionRequest).where(CollectionRequest.item_id == item.id)))
    if any(r.status in ACTIVE for r in existing):
        raise AppError(409, "A request for this item is already under review.")
    rejected = sum(r.requester_email == email and r.status == CollectionStatus.REJECTED for r in existing)
    if rejected >= get_settings().collection_max_rejections_per_email:
        raise AppError(409, "Request limit reached for this email. Please visit the Lost & Found office.")
    for r in existing:  # this person's unverified earlier attempt is superseded
        if r.requester_email == email and r.status == CollectionStatus.PENDING_OTP:
            r.status = CollectionStatus.CANCELLED

    req = CollectionRequest(item_id=item.id, requester_name=data.requester_name, requester_email=email,
                            requester_phone=data.requester_phone, reason=data.reason,
                            status=CollectionStatus.PENDING_OTP)
    db.add(req)
    db.flush()
    return req, found


def get_request(db: Session, reference: str) -> CollectionRequest:
    req = db.scalar(select(CollectionRequest).where(CollectionRequest.reference == reference.strip().upper()))
    if req is None:
        raise AppError(404, "Collection request not found.")
    return req


def verify_request(db: Session, req: CollectionRequest, code: str) -> None:
    found = req.item.report
    if req.status == CollectionStatus.PENDING_OTP:
        if req.item.status != ItemStatus.OPEN_FOR_COLLECTION:
            raise AppError(409, "This item is no longer available for collection.")
        busy = db.scalar(select(func.count()).select_from(CollectionRequest).where(
            CollectionRequest.item_id == req.item_id, CollectionRequest.id != req.id,
            CollectionRequest.status.in_(ACTIVE)))
        if busy:
            raise AppError(409, "Another request for this item is already under review.")
    otp_service.verify_collection_otp(db, req, found, code)


def to_track_out(req: CollectionRequest) -> CollectionTrackOut:
    return CollectionTrackOut(
        reference=req.reference, status=req.status, item_name=req.item.report.item_name,
        rejection_reason=req.remarks if req.status == CollectionStatus.REJECTED else None,
        created_at=req.created_at, decided_at=req.decided_at,
        collected_at=req.handover.handed_over_at if req.handover else None)


# ------------------------------------------------------------------ admin side
def _require(req: CollectionRequest, allowed: set[CollectionStatus], action: str) -> None:
    if req.status not in allowed:
        raise AppError(409, f"Cannot {action} a request that is {req.status.value}.")


def approve_request(db: Session, req: CollectionRequest, admin: Admin, remarks: str | None) -> OutgoingEmail:
    _require(req, {CollectionStatus.PENDING}, "approve")
    req.status, req.decided_by_id, req.decided_at, req.remarks = CollectionStatus.APPROVED, admin.id, utcnow(), remarks
    found = req.item.report
    log_action(db, admin.id, "COLLECTION_APPROVED", "collection_request", req.id, {"found": found.tracking_code})
    return queue_email(
        db, to=req.requester_email, report_id=found.id,
        subject=f"Your collection request {req.reference} was approved",
        body=(f"Hello {req.requester_name},\n\nYour request to collect {found.item_name} was approved.\n"
              "Please visit the Lost & Found office with a valid photo ID.\n"))


def reject_request(db: Session, req: CollectionRequest, admin: Admin, reason: str) -> OutgoingEmail:
    _require(req, {CollectionStatus.PENDING}, "reject")
    req.status, req.decided_by_id, req.decided_at, req.remarks = CollectionStatus.REJECTED, admin.id, utcnow(), reason
    found = req.item.report
    log_action(db, admin.id, "COLLECTION_REJECTED", "collection_request", req.id,
               {"found": found.tracking_code, "reason": reason})
    return queue_email(
        db, to=req.requester_email, report_id=found.id,
        subject=f"Your collection request {req.reference} was not approved",
        body=(f"Hello {req.requester_name},\n\nWe could not approve your request for {found.item_name}.\n"
              f"Reason: {reason}\n"))


def record_handover(db: Session, req: CollectionRequest, admin: Admin, data: HandoverIn) -> OutgoingEmail:
    _require(req, {CollectionStatus.APPROVED}, "hand over")
    if req.handover is not None:
        raise AppError(409, "This item has already been handed over.")
    item = req.item
    if item.status != ItemStatus.OPEN_FOR_COLLECTION:
        raise AppError(409, f"Item is {item.status.value}; cannot hand over.")
    found = item.report

    db.add(HandoverRecord(collection_request=req, handed_by_id=admin.id, received_by_name=data.received_by_name,
                          id_proof_type=data.id_proof_type, id_proof_last4=data.id_proof_last4, notes=data.notes))
    req.status = CollectionStatus.COLLECTED
    item.status = ItemStatus.HANDED_OVER
    found.status = ReportStatus.CLOSED
    for other in db.scalars(select(CollectionRequest).where(
            CollectionRequest.item_id == item.id, CollectionRequest.id != req.id,
            CollectionRequest.status == CollectionStatus.PENDING_OTP)):
        other.status = CollectionStatus.CANCELLED
    log_action(db, admin.id, "COLLECTION_HANDOVER_RECORDED", "collection_request", req.id, {
        "found": found.tracking_code, "received_by": data.received_by_name, "id_proof_type": data.id_proof_type})
    return queue_email(
        db, to=req.requester_email, report_id=found.id,
        subject=f"Item handed over ({req.reference})",
        body=(f"Hello {req.requester_name},\n\nThis confirms that {found.item_name} was handed over to "
              f"{data.received_by_name}. This case is now closed.\n"))


def to_admin_out(req: CollectionRequest) -> CollectionAdminOut:
    return CollectionAdminOut(
        id=req.id, reference=req.reference, status=req.status, requester_name=req.requester_name,
        requester_email=req.requester_email, requester_phone=req.requester_phone, reason=req.reason,
        remarks=req.remarks, storage_location=req.item.storage_location, created_at=req.created_at,
        decided_at=req.decided_at, decided_by_id=req.decided_by_id, found=_brief(req.item.report),
        handover=to_handover_out(req.handover) if req.handover else None)
