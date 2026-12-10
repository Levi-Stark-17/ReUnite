from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentAdmin
from app.enums import ItemStatus
from app.errors import AppError
from app.models import Item, utcnow
from app.schemas import AdminItemOut, DashboardOut, ItemPage, ReasonIn, SweepOut
from app.services import items as svc

router = APIRouter(prefix="/api/admin", tags=["admin-items"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(admin: CurrentAdmin, db: Session = Depends(get_db)):
    return svc.dashboard(db)


@router.get("/items", response_model=ItemPage)
def list_items(
    admin: CurrentAdmin,
    status: ItemStatus | None = None,
    min_age_days: int = Query(0, ge=0),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Oldest first, so long-unclaimed items surface at the top."""
    conds = []
    if status:
        conds.append(Item.status == status)
    if min_age_days:
        conds.append(Item.created_at <= utcnow() - timedelta(days=min_age_days))
    total = db.scalar(select(func.count()).select_from(Item).where(*conds))
    rows = db.scalars(select(Item).where(*conds).order_by(Item.created_at.asc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return ItemPage(items=[svc.to_item_out(i) for i in rows], total=total, page=page, page_size=page_size)


@router.post("/items/sweep-unclaimed", response_model=SweepOut)
def sweep(admin: CurrentAdmin, db: Session = Depends(get_db)):
    """Run the unclaimed check now (it also runs automatically in the background)."""
    ids = svc.sweep_unclaimed(db, admin)
    return SweepOut(flagged=len(ids), item_ids=ids)


@router.post("/items/{item_id}/open-for-collection", response_model=AdminItemOut)
def open_for_collection(item_id: int, body: ReasonIn, admin: CurrentAdmin, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        raise AppError(404, "Item not found.")
    try:
        svc.open_for_collection(db, item, admin, body.reason)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return svc.to_item_out(item)
