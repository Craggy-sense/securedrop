from typing import Any

from sqlalchemy.orm import Session

from .models import AuditLog


def record_audit(
    db: Session,
    *,
    event_type: str,
    resource_type: str,
    resource_id: int | None,
    outcome: str,
    actor_id: int | None = None,
    safe_metadata: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=outcome,
            safe_metadata=safe_metadata or {},
        )
    )
