"""
EvidLens Price Oracle - Audit Log
Every price, correction, export, alert, login, decision is logged.
Corporates check this before signing (Master Vision Section G).
Never fail the main request if audit fails - log and continue.
"""
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc
from .models import AuditLog
from typing import Any, Optional

def log_action(
    db: Session,
    *,
    user_id: Optional[int] = None,
    tenant_id: Optional[str] = None,
    action: str,
    entity_type: str = None,
    entity_id: str = None,
    details: dict = None,
    ip_address: str = None,
) -> Optional[AuditLog]:
    """Write one audit entry. Returns None (never raises) on failure."""
    try:
        entry = AuditLog(
            user_id=user_id,
            tenant_id=tenant_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            details=details or {},
            ip_address=ip_address,
            created_at=datetime.utcnow(),
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return None

# ------------------------------------------------------------------
# Convenience wrappers - use these everywhere, not raw log_action
# ------------------------------------------------------------------
def log_price_view(db: Session, user_id=None, tenant_id=None, product="", county="", price=None):
    return log_action(db, user_id=user_id, tenant_id=tenant_id, action="price_view",
                      entity_type="price", details={"product": product, "county": county, "price": price})

def log_export(db: Session, user_id=None, tenant_id=None, fmt="pdf", product="", county=""):
    return log_action(db, user_id=user_id, tenant_id=tenant_id, action="export",
                      entity_type="export", details={"format": fmt, "product": product, "county": county})

def log_alert(db: Session, user_id=None, tenant_id=None, product="", condition="", threshold=None):
    return log_action(db, user_id=user_id, tenant_id=tenant_id, action="alert_created",
                      entity_type="alert", details={"product": product, "condition": condition, "threshold": threshold})

def log_decision(db: Session, user_id=None, tenant_id=None, product="", county="", recommendation=""):
    return log_action(db, user_id=user_id, tenant_id=tenant_id, action="decision_logged",
                      entity_type="decision", details={"product": product, "county": county, "recommendation": recommendation})

def log_login(db: Session, user_id=None, tenant_id=None, ip_address=None):
    return log_action(db, user_id=user_id, tenant_id=tenant_id, action="login",
                      entity_type="user", entity_id=user_id, ip_address=ip_address)

def log_correction(db: Session, user_id=None, tenant_id=None, entity_id=None, old_price=None, new_price=None):
    return log_action(db, user_id=user_id, tenant_id=tenant_id, action="price_corrected",
                      entity_type="price", entity_id=entity_id,
                      details={"old_price": old_price, "new_price": new_price})

def list_audit(db: Session, tenant_id: Optional[str] = None, limit: int = 100) -> list[AuditLog]:
    q = db.query(AuditLog)
    if tenant_id:
        q = q.filter(AuditLog.tenant_id == tenant_id)
    return q.order_by(desc(AuditLog.created_at)).limit(limit).all()

def audit_summary(db: Session, tenant_id: Optional[str] = None) -> dict:
    """Counts by action for the admin / auditor view."""
    q = db.query(AuditLog)
    if tenant_id:
        q = q.filter(AuditLog.tenant_id == tenant_id)
    rows = q.all()
    counts: dict[str, int] = {}
    for r in rows:
        counts[r.action] = counts.get(r.action, 0) + 1
    return {"total": len(rows), "by_action": counts}
