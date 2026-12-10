from sqlalchemy.orm import Session

from app.enums import ReportStatus, ReportType
from app.errors import AppError
from app.models import Admin, Item, Report, utcnow
from app.services.audit import log_action
from app.services.notifications import OutgoingEmail, queue_email


def _require(report: Report, allowed: set[ReportStatus], action: str) -> None:
    if report.status not in allowed:
        raise AppError(409, f"Cannot {action} a report that is {report.status.value}.")


def _label(report: Report) -> str:
    return "lost" if report.type == ReportType.LOST else "found"


def approve_report(db: Session, report: Report, admin: Admin,
                   storage_location: str | None) -> OutgoingEmail:
    _require(report, {ReportStatus.PENDING_REVIEW}, "approve")
    report.status = ReportStatus.APPROVED
    report.reviewed_by_id, report.reviewed_at, report.rejection_reason = admin.id, utcnow(), None

    item_id = None
    if report.type == ReportType.FOUND:  # a found report becomes a physical item in custody
        item = Item(report_id=report.id, storage_location=storage_location)
        db.add(item)
        db.flush()
        item_id = item.id

    log_action(db, admin.id, "REPORT_APPROVED", "report", report.id,
               {"tracking_code": report.tracking_code, "type": report.type.value, "item_id": item_id})
    return queue_email(
        db, to=report.reporter_email, report_id=report.id,
        subject=f"Your {_label(report)} report {report.tracking_code} was approved",
        body=(f"Hello {report.reporter_name},\n\nYour {_label(report)} report "
              f"({report.item_name}) has been approved.\nTracking code: {report.tracking_code}\n"),
    )


def reject_report(db: Session, report: Report, admin: Admin, reason: str) -> OutgoingEmail:
    _require(report, {ReportStatus.PENDING_REVIEW}, "reject")
    report.status = ReportStatus.REJECTED
    report.reviewed_by_id, report.reviewed_at, report.rejection_reason = admin.id, utcnow(), reason
    log_action(db, admin.id, "REPORT_REJECTED", "report", report.id,
               {"tracking_code": report.tracking_code, "reason": reason})
    return queue_email(
        db, to=report.reporter_email, report_id=report.id,
        subject=f"Your {_label(report)} report {report.tracking_code} was rejected",
        body=(f"Hello {report.reporter_name},\n\nYour {_label(report)} report "
              f"({report.item_name}) was not approved.\nReason: {reason}\n"),
    )


def close_lost_report(db: Session, report: Report, admin: Admin, reason: str) -> None:
    if report.type != ReportType.LOST:
        raise AppError(409, "Found reports are closed through the handover process.")
    _require(report, {ReportStatus.APPROVED, ReportStatus.MATCHED}, "close")
    report.status = ReportStatus.CLOSED
    log_action(db, admin.id, "REPORT_CLOSED", "report", report.id,
               {"tracking_code": report.tracking_code, "reason": reason})
