import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from typing import Protocol

from app.config import get_settings

logger = logging.getLogger("mailer")


class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


class ConsoleMailer:
    """Development only: prints the email (including OTP) to the server terminal."""

    def send(self, to: str, subject: str, body: str) -> None:
        print(f"\n===== [DEV EMAIL] to={to} subject={subject} =====\n{body}\n=====\n", flush=True)


class SmtpMailer:
    def __init__(self, host: str, port: int, user: str, password: str, from_name: str):
        self.host, self.port = host, port
        self.user, self.password, self.from_name = user, password, from_name

    def send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"] = formataddr((self.from_name, self.user))
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(self.user, self.password)
            smtp.send_message(msg)


def smtp_configured() -> bool:
    s = get_settings()
    return bool(s.smtp_user and s.smtp_password)


def get_mailer() -> Mailer:
    """FastAPI dependency. Tests override this with a fake mailer."""
    s = get_settings()
    if s.email_backend == "smtp":
        if not smtp_configured():
            logger.warning("EMAIL_BACKEND=smtp but SMTP_USER/SMTP_PASSWORD missing; using console mailer")
            return ConsoleMailer()
        return SmtpMailer(s.smtp_host, s.smtp_port, s.smtp_user, s.smtp_password, s.smtp_from_name)
    return ConsoleMailer()
