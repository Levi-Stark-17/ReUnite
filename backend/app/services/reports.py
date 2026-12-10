from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import ReportStatus, ReportType
from app.errors import AppError
from app.models import Category, Report
from app.schemas import AdminReportOut, ReportCreate, ReportTrackOut
from app.utils import mask_email


def create_report(db: Session, data: ReportCreate, rtype: ReportType, image_name: str | None) -> Report:
    if db.get(Category, data.category_id) is None:
        raise AppError(422, "Unknown category_id.")
    status = ReportStatus.PENDING_OTP if rtype == ReportType.LOST else ReportStatus.PENDING_REVIEW
    report = Report(type=rtype, status=status, image_path=image_name, **data.model_dump())
    db.add(report)
    db.flush()
    return report


def get_report(db: Session, tracking_code: str, rtype: ReportType | None = None) -> Report:
    q = select(Report).where(Report.tracking_code == tracking_code.strip().upper())
    if rtype:
        q = q.where(Report.type == rtype)
    report = db.scalar(q)
    if report is None:
        raise AppError(404, "Report not found.")
    return report


def to_track_out(r: Report) -> ReportTrackOut:
    return ReportTrackOut(
        tracking_code=r.tracking_code, type=r.type, status=r.status, item_name=r.item_name,
        category=r.category.name, location=r.location, event_date=r.event_date,
        image_url=f"/uploads/{r.image_path}" if r.image_path else None,
        reporter_email_masked=mask_email(r.reporter_email),
        rejection_reason=r.rejection_reason if r.status == ReportStatus.REJECTED else None,
        created_at=r.created_at, updated_at=r.updated_at,
    )


def to_admin_out(r: Report) -> AdminReportOut:
    return AdminReportOut(
        id=r.id, tracking_code=r.tracking_code, type=r.type, status=r.status, item_name=r.item_name,
        description=r.description, category=r.category.name, color=r.color, brand=r.brand,
        location=r.location, event_date=r.event_date,
        image_url=f"/uploads/{r.image_path}" if r.image_path else None,
        reporter_name=r.reporter_name, reporter_email=r.reporter_email, reporter_phone=r.reporter_phone,
        rejection_reason=r.rejection_reason, reviewed_by_id=r.reviewed_by_id, reviewed_at=r.reviewed_at,
        item_id=r.item.id if r.item else None, created_at=r.created_at, updated_at=r.updated_at,
    )
