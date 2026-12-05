from sqlalchemy.orm import Session
from .models import AuditLog
from .config import settings
import uuid

def write_audit(db: Session, tenant_id: str, user_id: str, action: str,
                resource_type: str, resource_id: str = None,
                details: dict = None, request=None):
    if not settings.enable_audit_log:
        return

    ip = None
    if request:
        ip = request.client.host if request.client else None

    log = AuditLog(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        ip_address=ip
    )
    db.add(log)
    db.commit()
