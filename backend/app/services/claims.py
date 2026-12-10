from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enums import ClaimStatus, ItemStatus, MatchStatus, ReportStatus
from app.errors import AppError
from app.models import Admin, Claim, HandoverRecord, Match, Report, utcnow
from app.schemas import ClaimAdminOut, ClaimCreate, ClaimTrackOut, HandoverIn, HandoverOut
from app.services.audit import log_action
from app.services.matching import _brief
from app.services.notifications import OutgoingEmail, queue_email
from app.services.reports import get_report
from app.enums import ReportType


# ------------------------------------------------------------------ public side
def create_claim(db: Session, data: ClaimCreate) -> tuple[Claim, Report]:
    lost = get_report(db, data.tracking_code, ReportType.LOST)
    if lost.status != ReportStatus.MATCHED:
        raise AppError(409, "No confirmed match for this report yet. You will be emailed when one is found.")
    match = db.scalar(select(Match).where(Match.lost_report_id == lost.id, Match.status == MatchStatus.CONFIRMED))
    item = match.found_report.item if match else None
    if item is None or item.status != ItemStatus.MATCHED:
        raise AppError(409, "The matched item is not available for claiming.")

    claims = list(db.scalars(select(Claim).where(Claim.item_id == item.id)))
    if any(c.status in (ClaimStatus.PENDING, ClaimStatus.APPROVED) for c in claims):
        raise AppError(409, "A claim for this item is already under review.")
    if sum(c.status == ClaimStatus.REJECTED for c in claims) >= get_settings().claim_max_rejections:
        raise AppError(409, "Claim attempt limit reached. Please visit the Lost & Found office.")
    for c in claims:  # an unverified earlier attempt is superseded
        if c.status == ClaimStatus.PENDING_OTP:
            c.status = ClaimStatus.CANCELLED

    claim = Claim(item_id=item.id, match_id=match.id, claimant_name=data.claimant_name,
                  claimant_email=lost.reporter_email,  # OTP + notifications go to the registered owner email
                  claimant_phone=data.claimant_phone, proof_description=data.proof_description,
                  status=ClaimStatus.PENDING_OTP)
    db.add(claim)
    db.flush()
    return claim, lost


def latest_claim(db: Session, lost: Report) -> Claim:
    claim = db.scalar(select(Claim).join(Match, Claim.match_id == Match.id)
                      .where(Match.lost_report_id == lost.id).order_by(Claim.id.desc()))
    if claim is None:
        raise AppError(404, "No claim found for this report.")
    return claim


def to_claim_track_out(claim: Claim, lost: Report) -> ClaimTrackOut:
    return ClaimTrackOut(
        tracking_code=lost.tracking_code, status=claim.status, item_name=lost.item_name,
        rejection_reason=claim.remarks if claim.status == ClaimStatus.REJECTED else None,
        created_at=claim.created_at, verified_at=claim.verified_at,
        handed_over_at=claim.handover.handed_over_at if claim.handover else None)


# ------------------------------------------------------------------ admin side
def _require(claim: Claim, allowed: set[ClaimStatus], action: str) -> None:
    if claim.status not in allowed:
        raise AppError(409, f"Cannot {action} a claim that is {claim.status.value}.")


def approve_claim(db: Session, claim: Claim, admin: Admin, remarks: str | None) -> OutgoingEmail:
    _require(claim, {ClaimStatus.PENDING}, "approve")
    claim.status, claim.verified_by_id, claim.verified_at, claim.remarks = (
        ClaimStatus.APPROVED, admin.id, utcnow(), remarks)
    lost = claim.match.lost_report
    log_action(db, admin.id, "CLAIM_APPROVED", "claim", claim.id, {"lost": lost.tracking_code})
    return queue_email(
        db, to=claim.claimant_email, report_id=lost.id,
        subject=f"Your claim for {lost.tracking_code} was approved",
        body=(f"Hello {claim.claimant_name},\n\nYour claim for {lost.item_name} was verified.\n"
              "Please visit the Lost & Found office with a valid photo ID to collect it.\n"))


def reject_claim(db: Session, claim: Claim, admin: Admin, reason: str) -> OutgoingEmail:
    _require(claim, {ClaimStatus.PENDING}, "reject")
    claim.status, claim.verified_by_id, claim.verified_at, claim.remarks = (
        ClaimStatus.REJECTED, admin.id, utcnow(), reason)
    lost = claim.match.lost_report
    log_action(db, admin.id, "CLAIM_REJECTED", "claim", claim.id,
               {"lost": lost.tracking_code, "reason": reason})
    return queue_email(
        db, to=claim.claimant_email, report_id=lost.id,
        subject=f"Your claim for {lost.tracking_code} was not approved",
        body=(f"Hello {claim.claimant_name},\n\nWe could not verify your claim for {lost.item_name}.\n"
              f"Reason: {reason}\nYou may submit a new claim with more detailed proof.\n"))


def record_handover(db: Session, claim: Claim, admin: Admin, data: HandoverIn) -> OutgoingEmail:
    _require(claim, {ClaimStatus.APPROVED}, "hand over")
    if claim.handover is not None:
        raise AppError(409, "This item has already been handed over.")
    item, lost, found = claim.item, claim.match.lost_report, claim.match.found_report
    if item.status != ItemStatus.MATCHED:
        raise AppError(409, f"Item is {item.status.value}; cannot hand over.")

    db.add(HandoverRecord(claim=claim, handed_by_id=admin.id, received_by_name=data.received_by_name,
                          id_proof_type=data.id_proof_type, id_proof_last4=data.id_proof_last4,
                          notes=data.notes))
    item.status = ItemStatus.HANDED_OVER
    found.status = ReportStatus.CLOSED
    lost.status = ReportStatus.CLOSED
    log_action(db, admin.id, "HANDOVER_RECORDED", "claim", claim.id, {
        "lost": lost.tracking_code, "found": found.tracking_code, "received_by": data.received_by_name,
        "id_proof_type": data.id_proof_type})
    return queue_email(
        db, to=claim.claimant_email, report_id=lost.id,
        subject=f"Item handed over ({lost.tracking_code})",
        body=(f"Hello {claim.claimant_name},\n\nThis confirms that {lost.item_name} was handed over to "
              f"{data.received_by_name}. This case is now closed.\n"))


def to_handover_out(h: HandoverRecord) -> HandoverOut:
    c, r = h.claim, h.collection_request
    if c is not None:
        kind, name = "CLAIM", c.claimant_name
        lost, found = c.match.lost_report.tracking_code, c.match.found_report.tracking_code
    else:
        kind, name = "COLLECTION", r.requester_name
        lost, found = None, r.item.report.tracking_code
    return HandoverOut(
        id=h.id, kind=kind, claim_id=c.id if c else None, collection_request_id=r.id if r else None,
        claimant_name=name, lost_tracking_code=lost, found_tracking_code=found,
        received_by_name=h.received_by_name, id_proof_type=h.id_proof_type,
        id_proof_last4=h.id_proof_last4, notes=h.notes, handed_by_id=h.handed_by_id,
        handed_over_at=h.handed_over_at)


def to_claim_admin_out(c: Claim) -> ClaimAdminOut:
    return ClaimAdminOut(
        id=c.id, status=c.status, claimant_name=c.claimant_name, claimant_email=c.claimant_email,
        claimant_phone=c.claimant_phone, proof_description=c.proof_description, remarks=c.remarks,
        match_score=c.match.score if c.match else None, storage_location=c.item.storage_location,
        created_at=c.created_at, verified_at=c.verified_at, verified_by_id=c.verified_by_id,
        lost=_brief(c.match.lost_report), found=_brief(c.match.found_report),
        handover=to_handover_out(c.handover) if c.handover else None)
