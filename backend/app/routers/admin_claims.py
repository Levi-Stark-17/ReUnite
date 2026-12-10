from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentAdmin
from app.enums import ClaimStatus
from app.errors import AppError
from app.models import Claim, HandoverRecord
from app.schemas import (ClaimAdminOut, ClaimPage, HandoverIn, HandoverOut, HandoverPage,
                         ReasonIn, RemarksIn)
from app.services import claims as claim_service
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import send_and_record

router = APIRouter(prefix="/api/admin", tags=["admin-claims"])


def _get_claim(db: Session, claim_id: int) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise AppError(404, "Claim not found.")
    return claim


@router.get("/claims", response_model=ClaimPage)
def list_claims(admin: CurrentAdmin, status: ClaimStatus | None = None,
                page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                db: Session = Depends(get_db)):
    conds = [Claim.status == status] if status else []
    total = db.scalar(select(func.count()).select_from(Claim).where(*conds))
    rows = db.scalars(select(Claim).where(*conds).order_by(Claim.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return ClaimPage(items=[claim_service.to_claim_admin_out(c) for c in rows], total=total,
                     page=page, page_size=page_size)


@router.get("/claims/{claim_id}", response_model=ClaimAdminOut)
def get_claim(claim_id: int, admin: CurrentAdmin, db: Session = Depends(get_db)):
    return claim_service.to_claim_admin_out(_get_claim(db, claim_id))


@router.post("/claims/{claim_id}/approve", response_model=ClaimAdminOut)
def approve(claim_id: int, admin: CurrentAdmin, background: BackgroundTasks, body: RemarksIn | None = None,
            db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    claim = _get_claim(db, claim_id)
    try:
        email = claim_service.approve_claim(db, claim, admin, body.remarks if body else None)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return claim_service.to_claim_admin_out(claim)


@router.post("/claims/{claim_id}/reject", response_model=ClaimAdminOut)
def reject(claim_id: int, body: ReasonIn, admin: CurrentAdmin, background: BackgroundTasks,
           db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    claim = _get_claim(db, claim_id)
    try:
        email = claim_service.reject_claim(db, claim, admin, body.reason)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return claim_service.to_claim_admin_out(claim)


@router.post("/claims/{claim_id}/handover", response_model=ClaimAdminOut)
def handover(claim_id: int, body: HandoverIn, admin: CurrentAdmin, background: BackgroundTasks,
             db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    """Final step: item physically given to the owner. Closes both reports."""
    claim = _get_claim(db, claim_id)
    try:
        email = claim_service.record_handover(db, claim, admin, body)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return claim_service.to_claim_admin_out(claim)


@router.get("/handovers", response_model=HandoverPage)
def list_handovers(admin: CurrentAdmin, page: int = Query(1, ge=1),
                   page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(HandoverRecord))
    rows = db.scalars(select(HandoverRecord).order_by(HandoverRecord.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return HandoverPage(items=[claim_service.to_handover_out(h) for h in rows], total=total,
                        page=page, page_size=page_size)
