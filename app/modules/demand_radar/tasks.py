# app/modules/demand_radar/tasks.py - FULL FINAL - REAL / PRODUCTION - NO DEFAULT TENANT
import time
import logging

try:
    from app.core.db import SessionLocal
except ImportError:
    from app.database import SessionLocal

from .service import DemandRadarService
from .ingestion import ingest_all_feeds

logger = logging.getLogger(__name__)

def _get_all_tenant_ids(db) -> list:
    """Get real tenant_ids from existing signals. No hardcoded tenant, no 'default'."""
    try:
        from .models import DemandSignal
        rows = db.query(DemandSignal.tenant_id).distinct().all()
        return [r[0] for r in rows if r[0]]
    except Exception as e:
        logger.warning(f"Could not list tenants: {e}")
        return []

def rebuild_all_opportunities_task(tenant_id: str = None):
    """Backwards-compatible: rebuild one tenant. tenant_id is REQUIRED in production."""
    if not tenant_id:
        raise ValueError("tenant_id is required - no default tenant")
    db = SessionLocal()
    try:
        service = DemandRadarService(db=db, tenant_id=tenant_id, user={"id": "system", "role": "admin"})
        service.rebuild_opportunities()
        logger.info(f"Rebuilt opportunities for tenant={tenant_id}")
        return {"status": "rebuilt", "tenant_id": tenant_id}
    finally:
        db.close()

def rebuild_all_tenants_task():
    """Rebuild for every real tenant in DB."""
    db = SessionLocal()
    try:
        tenant_ids = _get_all_tenant_ids(db)
    finally:
        db.close()

    results = []
    for tid in tenant_ids:
        try:
            results.append(rebuild_all_opportunities_task(tid))
        except Exception as e:
            logger.error(f"Rebuild failed for tenant={tid}: {e}")
            results.append({"status": "error", "tenant_id": tid, "error": str(e)})
    return {"rebuilt": len(results), "results": results}

def ingest_all_tenants_task():
    """Ingest real RSS for every real tenant."""
    db = SessionLocal()
    try:
        tenant_ids = _get_all_tenant_ids(db)
    finally:
        db.close()

    # If no tenants yet, nothing to ingest into - do NOT create a 'default' tenant
    if not tenant_ids:
        logger.info("No tenants found - skipping ingest, no default tenant created")
        return {"created": 0, "skipped": 0, "reason": "no tenants"}

    total_created = 0
    total_skipped = 0
    for tid in tenant_ids:
        db2 = SessionLocal()
        try:
            result = ingest_all_feeds(db2, tenant_id=tid, user={"id": "system", "role": "admin"})
            total_created += result.get("created", 0)
            total_skipped += result.get("skipped", 0)
            logger.info(f"Ingest tenant={tid}: {result}")
        except Exception as e:
            logger.error(f"Ingest failed for tenant={tid}: {e}")
        finally:
            db2.close()
    return {"created": total_created, "skipped": total_skipped, "tenants": len(tenant_ids)}

def run_scheduler(interval_seconds: int = 3600):
    """
    Simple scheduler for Render worker:
    python -m app.modules.demand_radar.tasks
    Runs ingest + rebuild every interval_seconds (default 1 hour).
    """
    logger.info(f"DemandRadar scheduler started, interval={interval_seconds}s")
    while True:
        try:
            ingest_all_tenants_task()
        except Exception as e:
            logger.error(f"Scheduler ingest error: {e}")
        try:
            rebuild_all_tenants_task()
        except Exception as e:
            logger.error(f"Scheduler rebuild error: {e}")
        time.sleep(interval_seconds)

if __name__ == "__main__":
    run_scheduler()
