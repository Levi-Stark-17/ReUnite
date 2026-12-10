from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import CurrentAdmin
from app.enums import MatchStatus
from app.errors import AppError
from app.models import Match, Report
from app.schemas import MatchOut, MatchPage, ReasonIn, RescanOut
from app.services import match_review, matching
from app.services.mailer import Mailer, get_mailer
from app.services.notifications import send_and_record

router = APIRouter(prefix="/api/admin", tags=["matches"])


def _get_match(db: Session, match_id: int) -> Match:
    m = db.get(Match, match_id)
    if m is None:
        raise AppError(404, "Match not found.")
    return m


@router.get("/matches", response_model=MatchPage)
def list_matches(
    admin: CurrentAdmin,
    status: MatchStatus | None = None,
    min_score: float = Query(0, ge=0, le=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    conds = [Match.score >= min_score]
    if status:
        conds.append(Match.status == status)
    total = db.scalar(select(func.count()).select_from(Match).where(*conds))
    rows = db.scalars(select(Match).where(*conds).order_by(Match.score.desc(), Match.id.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    return MatchPage(items=[matching.to_match_out(m) for m in rows], total=total,
                     page=page, page_size=page_size)


@router.post("/matches/rescan", response_model=RescanOut)
def rescan(admin: CurrentAdmin, db: Session = Depends(get_db)):
    """Re-run matching for all open lost reports (e.g. after changing the threshold)."""
    return RescanOut(created=matching.rescan_all(db, admin))


@router.get("/matches/{match_id}", response_model=MatchOut)
def get_match(match_id: int, admin: CurrentAdmin, db: Session = Depends(get_db)):
    return matching.to_match_out(_get_match(db, match_id))


@router.get("/reports/{report_id}/matches", response_model=list[MatchOut])
def matches_for_report(report_id: int, admin: CurrentAdmin, db: Session = Depends(get_db)):
    if db.get(Report, report_id) is None:
        raise AppError(404, "Report not found.")
    rows = db.scalars(select(Match).where(
        or_(Match.lost_report_id == report_id, Match.found_report_id == report_id))
        .order_by(Match.score.desc())).all()
    return [matching.to_match_out(m) for m in rows]


@router.post("/matches/{match_id}/confirm", response_model=MatchOut)
def confirm(match_id: int, admin: CurrentAdmin, background: BackgroundTasks,
            db: Session = Depends(get_db), mailer: Mailer = Depends(get_mailer)):
    match = _get_match(db, match_id)
    try:
        email = match_review.confirm_match(db, match, admin)
        db.commit()
    except Exception:
        db.rollback()
        raise
    background.add_task(send_and_record, db.get_bind(), mailer, email)
    return matching.to_match_out(match)


@router.post("/matches/{match_id}/dismiss", response_model=MatchOut)
def dismiss(match_id: int, body: ReasonIn, admin: CurrentAdmin, db: Session = Depends(get_db)):
    match = _get_match(db, match_id)
    try:
        match_review.dismiss_match(db, match, admin, body.reason)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return matching.to_match_out(match)
