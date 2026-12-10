from fastapi import APIRouter, BackgroundTasks, Depends, Query
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentAdmin
from app.enums import ReportStatus, ReportType
from app.errors import AppError
from app.models import AuditLog, Report
from app.schemas import (AdminLoginOut, AdminOut, AdminReportOut, ApproveIn, AuditLogOut,
                         AuditPage, ReasonIn, ReportPage)
from app.security import create_access_token
from app.services import auth as auth_service
from app.services import matching, moderation
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import send_and_record
from app.services.reports import to_admin_out

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _get_report_by_id(db: Session, report_id: int) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise AppError(404, "Report not found.")
    return report


@router.post("/login", response_model=AdminLoginOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    admin = auth_service.authenticate(db, form.username, form.password)
    token, expires_in = create_access_token(admin.id)
    return AdminLoginOut(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=AdminOut)
def me(admin: CurrentAdmin):
    return admin


@router.get("/reports", response_model=ReportPage)
def list_reports(
    admin: CurrentAdmin,
    status: ReportStatus | None = None,
    report_type: ReportType | None = Query(None, alias="type"),
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    conds = []
    if status:
        conds.append(Report.status == status)
    if report_type:
        conds.append(Report.type == report_type)
    if q:
        like = f"%{q.strip()}%"
        conds.append(or_(Report.item_name.ilike(like), Report.tracking_code.ilike(like)))
    total = db.scalar(select(func.count()).select_from(Report).where(*conds))
    rows = db.scalars(
        select(Report).where(*conds).order_by(Report.created_at.desc(), Report.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return ReportPage(items=[to_admin_out(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/reports/{report_id}", response_model=AdminReportOut)
def get_report(report_id: int, admin: CurrentAdmin, db: Session = Depends(get_db)):
    return to_admin_out(_get_report_by_id(db, report_id))


@router.post("/reports/{report_id}/approve", response_model=AdminReportOut)
def approve(report_id: int, admin: CurrentAdmin, background: BackgroundTasks,
            body: ApproveIn | None = None, db: Session = Depends(get_db),
            mailer: Mailer = Depends(get_mailer)):
    report = _get_report_by_id(db, report_id)
    try:
        email = moderation.approve_report(db, report, admin, body.storage_location if body else None)
        db.commit()
    except Exception:
        db.rollback()
        raise
    matching.auto_match_after_approval(db, report, admin)  # separate commit: never undoes the approval
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return to_admin_out(report)


@router.post("/reports/{report_id}/reject", response_model=AdminReportOut)
def reject(report_id: int, body: ReasonIn, admin: CurrentAdmin, background: BackgroundTasks,
           db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    report = _get_report_by_id(db, report_id)
    try:
        email = moderation.reject_report(db, report, admin, body.reason)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return to_admin_out(report)


@router.post("/reports/{report_id}/close", response_model=AdminReportOut)
def close(report_id: int, body: ReasonIn, admin: CurrentAdmin, db: Session = Depends(get_db)):
    """Manually close a LOST report (e.g. owner found it themselves)."""
    report = _get_report_by_id(db, report_id)
    try:
        moderation.close_lost_report(db, report, admin, body.reason)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return to_admin_out(report)


@router.get("/audit-logs", response_model=AuditPage)
def audit_logs(
    admin: CurrentAdmin,
    action: str | None = Query(None, max_length=60),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    conds = [AuditLog.action == action] if action else []
    total = db.scalar(select(func.count()).select_from(AuditLog).where(*conds))
    rows = db.scalars(
        select(AuditLog).where(*conds).order_by(AuditLog.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return AuditPage(items=[AuditLogOut.model_validate(r) for r in rows],
                     total=total, page=page, page_size=page_size)
