from datetime import datetime, timezone
from .service import DemandRadarService
from app.database import SessionLocal

def rebuild_all_opportunities_task(tenant_id: str = None):
    """Run periodically (Celery / ARQ / FastAPI background)"""
    db = SessionLocal()
    try:
        # In real life you loop over tenants
        service = DemandRadarService(db=db, tenant_id=tenant_id or "default")
        service.rebuild_opportunities()
    finally:
        db.close()
