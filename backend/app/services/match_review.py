from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.enums import ItemStatus, MatchStatus, ReportStatus
from app.errors import AppError
from app.models import Admin, Match
from app.services.audit import log_action
from app.services.notifications import OutgoingEmail, queue_email


def confirm_match(db: Session, match: Match, admin: Admin) -> OutgoingEmail:
    if match.status != MatchStatus.SUGGESTED:
        raise AppError(409, f"Cannot confirm a match that is {match.status.value}.")
    lost, found = match.lost_report, match.found_report
    item = found.item
    if lost.status != ReportStatus.APPROVED:
        raise AppError(409, f"The lost report is no longer open ({lost.status.value}).")
    if item is None or item.status not in (ItemStatus.IN_CUSTODY, ItemStatus.UNCLAIMED):
        raise AppError(409, "The found item is no longer in custody.")

    match.status = MatchStatus.CONFIRMED
    lost.status = ReportStatus.MATCHED
    item.status = ItemStatus.MATCHED

    competing = db.scalars(select(Match).where(
        Match.status == MatchStatus.SUGGESTED, Match.id != match.id,
        or_(Match.lost_report_id == lost.id, Match.found_report_id == found.id))).all()
    for other in competing:  # one lost report <-> one item
        other.status = MatchStatus.DISMISSED

    log_action(db, admin.id, "MATCH_CONFIRMED", "match", match.id, {
        "lost": lost.tracking_code, "found": found.tracking_code, "score": match.score,
        "auto_dismissed": [m.id for m in competing]})
    return queue_email(
        db, to=lost.reporter_email, report_id=lost.id,
        subject=f"Possible match found for your lost item {lost.tracking_code}",
        body=(f"Hello {lost.reporter_name},\n\nWe may have found your lost item ({lost.item_name}).\n"
              f"Please visit the Lost & Found office with a valid ID and quote tracking code "
              f"{lost.tracking_code}. Staff will verify ownership before handing the item over.\n"))


def dismiss_match(db: Session, match: Match, admin: Admin, reason: str) -> None:
    if match.status != MatchStatus.SUGGESTED:
        raise AppError(409, f"Cannot dismiss a match that is {match.status.value}.")
    match.status = MatchStatus.DISMISSED
    log_action(db, admin.id, "MATCH_DISMISSED", "match", match.id,
               {"lost": match.lost_report.tracking_code, "found": match.found_report.tracking_code,
                "reason": reason})
