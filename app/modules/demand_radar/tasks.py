# app/modules/demand_radar/tasks.py - FULL FINAL
try:
    from app.core.db import SessionLocal
except ImportError:
    from app.database import SessionLocal
from .service import DemandRadarService

def rebuild_all_opportunities_task(tenant_id: str = None):
    db = SessionLocal()
    try:
        service = DemandRadarService(db=db, tenant_id=tenant_id or "default")
        service.rebuild_opportunities()
    finally:
        db.close()
