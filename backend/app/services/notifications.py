import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.enums import NotificationStatus
from app.models import Notification, utcnow
from app.services.mailer import Mailer

logger = logging.getLogger("notifications")


@dataclass
class OutgoingEmail:
    notification_id: int
    to: str
    subject: str
    body: str


def queue_email(db: Session, *, to: str, subject: str, body: str,
                report_id: int | None, stored_body: str | None = None) -> OutgoingEmail:
    """Record the email in `notifications`. `stored_body` lets us hide secrets (OTP) in the DB copy."""
    n = Notification(recipient_email=to, subject=subject, body=stored_body or body, report_id=report_id)
    db.add(n)
    db.flush()
    return OutgoingEmail(n.id, to, subject, body)


def send_and_record(engine, mailer: Mailer, email: OutgoingEmail) -> None:
    """Runs in a BackgroundTask: sends the email, then updates the notification status."""
    status, sent_at = NotificationStatus.FAILED, None
    try:
        mailer.send(email.to, email.subject, email.body)
        status, sent_at = NotificationStatus.SENT, utcnow()
    except Exception:
        logger.exception("Email delivery failed for notification %s", email.notification_id)
    with Session(engine) as s:
        n = s.get(Notification, email.notification_id)
        if n:
            n.status, n.sent_at = status, sent_at
            s.commit()


def otp_email(report, code: str, minutes: int, purpose: str = "report") -> tuple[str, str, str]:
    if purpose == "claim":
        subject = f"Verification code to claim your item ({report.tracking_code})"
        intro = (f"A claim was started for your lost item ({report.item_name}) using tracking code "
                 f"{report.tracking_code}.\n\n")
        outro = "If this was not you, ignore this email and do not share the code.\n"
    else:
        subject = "Your Lost & Found verification code"
        intro = ""
        outro = (f"Tracking code for your report: {report.tracking_code}\n\n"
                 "If you did not submit a lost-item report, ignore this email.\n")
    body = (f"Hello {report.reporter_name},\n\n{intro}"
            f"Your verification code is {code}\n\n"
            f"It is valid for {minutes} minutes. Do not share it with anyone.\n{outro}")
    return subject, body, body.replace(code, "******")


def collection_otp_email(name: str, item_name: str, reference: str, code: str, minutes: int):
    subject = f"Verification code for collection request {reference}"
    body = (f"Hello {name},\n\nA request to collect an item ({item_name}) was made with this email address.\n\n"
            f"Your verification code is {code}\n\n"
            f"It is valid for {minutes} minutes. Do not share it with anyone.\n"
            f"Request reference: {reference}\n\nIf this was not you, ignore this email.\n")
    return subject, body, body.replace(code, "******")
