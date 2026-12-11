"""Audit logging helper."""
from __future__ import annotations

import uuid

from src.storage.models import get_db_session, AuditLogModel


def log_audit(workspace_id: str, actor_id: str | None, action: str,
              resource_type: str, resource_id: str | None = None,
              detail: dict | None = None) -> str:
    session = next(get_db_session())
    try:
        record = AuditLogModel(
            id=uuid.uuid4().hex,
            workspace_id=workspace_id,
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail_json=detail or {},
        )
        session.add(record)
        session.commit()
        return record.id
    finally:
        session.close()
