# app/modules/demand_radar/audit.py - FULL FINAL
from sqlalchemy.orm import Session
from .models import AuditLog
from .config import settings
import uuid

def write_audit(db: Session, tenant_id: str, user_id: str, action: str, resource_type: str, resource_id: str = None, details: dict = None, request=None):
    try:
        if not settings.enable_audit_log:
            return
    except Exception:
        pass
    ip = None
    if request:
        try:
            ip = request.client.host if request.client else None
        except Exception:
            ip = None
    log = AuditLog(id=str(uuid.uuid4()), tenant_id=tenant_id, user_id=user_id, action=action, resource_type=resource_type, resource_id=resource_id, details=details or {}, ip_address=ip)
    db.add(log)
    try:
        db.commit()
    except Exception:
        db.rollback()
