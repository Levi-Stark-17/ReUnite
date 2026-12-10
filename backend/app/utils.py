from datetime import datetime, timezone


def as_utc(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC so comparisons are safe."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}{'*' * max(len(local) - 1, 1)}@{domain}"
