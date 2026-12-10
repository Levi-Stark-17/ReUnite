from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentAdmin
from app.enums import CollectionStatus
from app.errors import AppError
from app.models import CollectionRequest
from app.schemas import CollectionAdminOut, CollectionPage, HandoverIn, ReasonIn, RemarksIn
from app.services import collection as svc
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import send_and_record

router = APIRouter(prefix="/api/admin", tags=["admin-collection"])


def _get(db: Session, request_id: int) -> CollectionRequest:
    req = db.get(CollectionRequest, request_id)
    if req is None:
        raise AppError(404, "Collection request not found.")
    return req


@router.get("/collection-requests", response_model=CollectionPage)
def list_requests(admin: CurrentAdmin, status: CollectionStatus | None = None,
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db)):
    conds = [CollectionRequest.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(CollectionRequest).where(*conds))
    rows = db.scalars(select(CollectionRequest).where(*conds).order_by(CollectionRequest.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return CollectionPage(items=[svc.to_admin_out(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/collection-requests/{request_id}", response_model=CollectionAdminOut)
def get_request(request_id: int, admin: CurrentAdmin, db: Session = Depends(get_db)):
    return svc.to_admin_out(_get(db, request_id))


def _decide(db, background, mailer, request_id, fn, *args):
    req = _get(db, request_id)
    try:
        email = fn(db, req, *args)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return svc.to_admin_out(req)


@router.post("/collection-requests/{request_id}/approve", response_model=CollectionAdminOut)
def approve(request_id: int, admin: CurrentAdmin, background: BackgroundTasks, body: RemarksIn | None = None,
            db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    return _decide(db, background, mailer, request_id, svc.approve_request, admin, body.remarks if body else None)


@router.post("/collection-requests/{request_id}/reject", response_model=CollectionAdminOut)
def reject(request_id: int, body: ReasonIn, admin: CurrentAdmin, background: BackgroundTasks,
           db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    return _decide(db, background, mailer, request_id, svc.reject_request, admin, body.reason)


@router.post("/collection-requests/{request_id}/handover", response_model=CollectionAdminOut)
def handover(request_id: int, body: HandoverIn, admin: CurrentAdmin, background: BackgroundTasks,
             db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    return _decide(db, background, mailer, request_id, svc.record_handover, admin, body)
