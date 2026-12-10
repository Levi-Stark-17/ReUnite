import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.enums import ClaimStatus, CollectionStatus, ItemStatus, MatchStatus, ReportStatus
from app.errors import AppError
from app.models import Admin, Claim, CollectionRequest, Item, Match, Report, utcnow
from app.schemas import AdminItemOut, DashboardOut
from app.services.audit import log_action
from app.services.matching import _brief
from app.utils import as_utc

logger = logging.getLogger("items")


def _age_days(item: Item) -> int:
    return max((utcnow() - as_utc(item.created_at)).days, 0)


def to_item_out(item: Item) -> AdminItemOut:
    return AdminItemOut(
        id=item.id, status=item.status, storage_location=item.storage_location, age_days=_age_days(item),
        created_at=item.created_at, opened_for_collection_at=item.opened_for_collection_at,
        found=_brief(item.report))


def sweep_unclaimed(db: Session, admin: Admin | None = None) -> list[int]:
    """IN_CUSTODY items older than UNCLAIMED_AFTER_DAYS become UNCLAIMED (visible in the admin list)."""
    cutoff = utcnow() - timedelta(days=get_settings().unclaimed_after_days)
    items = db.scalars(select(Item).where(Item.status == ItemStatus.IN_CUSTODY, Item.created_at <= cutoff)).all()
    for item in items:
        age = _age_days(item)
        item.status = ItemStatus.UNCLAIMED
        log_action(db, admin.id if admin else None, "ITEM_FLAGGED_UNCLAIMED", "item", item.id,
                   {"tracking_code": item.report.tracking_code, "age_days": age,
                    "triggered_by": "admin" if admin else "scheduler"})
    db.commit()
    return [i.id for i in items]


def run_sweep() -> int:
    """Entry point for the background scheduler (own DB session)."""
    with SessionLocal() as db:
        ids = sweep_unclaimed(db, None)
    if ids:
        logger.info("Flagged %d item(s) as UNCLAIMED", len(ids))
    return len(ids)


def open_for_collection(db: Session, item: Item, admin: Admin, reason: str) -> None:
    if item.status != ItemStatus.UNCLAIMED:
        raise AppError(409, f"Only UNCLAIMED items can be opened for collection (this one is {item.status.value}).")
    item.status = ItemStatus.OPEN_FOR_COLLECTION
    item.opened_for_collection_at = utcnow()
    log_action(db, admin.id, "ITEM_OPENED_FOR_COLLECTION", "item", item.id,
               {"tracking_code": item.report.tracking_code, "reason": reason})


def dashboard(db: Session) -> DashboardOut:
    def grouped(col):
        return {k.value: n for k, n in db.execute(select(col, func.count()).group_by(col)).all()}

    def count(model, *conds):
        return db.scalar(select(func.count()).select_from(model).where(*conds))

    cutoff = utcnow() - timedelta(days=get_settings().unclaimed_after_days)
    return DashboardOut(
        reports=grouped(Report.status), items=grouped(Item.status),
        pending={
            "reports_to_review": count(Report, Report.status == ReportStatus.PENDING_REVIEW),
            "matches_to_review": count(Match, Match.status == MatchStatus.SUGGESTED),
            "claims_to_review": count(Claim, Claim.status == ClaimStatus.PENDING),
            "collection_requests_to_review": count(CollectionRequest, CollectionRequest.status == CollectionStatus.PENDING),
            "unclaimed_items": count(Item, Item.status == ItemStatus.UNCLAIMED),
            "items_due_for_flagging": count(Item, Item.status == ItemStatus.IN_CUSTODY, Item.created_at <= cutoff),
        })
