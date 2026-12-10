from sqlalchemy.orm import Session

from app.models import AuditLog


def log_action(db: Session, admin_id: int | None, action: str, entity_type: str,
               entity_id: int | None, details: dict | None = None) -> None:
    """Adds an audit row to the CURRENT transaction (caller commits), so the log
    and the change it describes succeed or fail together."""
    db.add(AuditLog(admin_id=admin_id, action=action, entity_type=entity_type,
                    entity_id=entity_id, details=details or {}))
