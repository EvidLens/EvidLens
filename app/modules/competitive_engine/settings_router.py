"""Competitive Engine settings — engine prefs only. No global users, no role editing."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from datetime import datetime, timezone
import json

from .database import get_db
from . import models

router = APIRouter(prefix="/api/competitive", tags=["Competitive Settings"])

# --- Auth: reuse main.py's cookie auth if available, else fall back to no user ---
def _current_user(request: Request):
    # main.py sets request.state.user via AuthMiddleware when logged in.
    # If not present, we still allow engine settings but scoped to "default".
    return getattr(getattr(request, "state", None), "user", None)

def _workspace_id(request: Request) -> str:
    user = _current_user(request)
    wid = getattr(user, "current_workspace_id", None) if user else None
    return str(wid) if wid else "default"

def _get_or_create_settings(db: Session, ws: str):
    obj = db.scalars(
        select(models.CompetitiveSettings).where(models.CompetitiveSettings.workspace_id == ws)
    ).first()
    if obj:
        return obj
    obj = models.CompetitiveSettings(workspace_id=ws)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def _settings_out(obj) -> dict:
    mc = getattr(obj, "monitoring_categories", None)
    if isinstance(mc, str):
        try:
            mc = json.loads(mc)
        except Exception:
            mc = []
    return {
        "workspace_id": getattr(obj, "workspace_id", "default"),
        "default_market": getattr(obj, "default_market", None) or "Kenya",
        "default_currency": getattr(obj, "default_currency", None) or getattr(obj, "currency", None) or "KES",
        "default_period": getattr(obj, "default_period", None) or 30,
        "monitoring_categories": mc or ["product", "pricing", "marketing", "expansion", "leadership", "partnership", "regulatory", "digital"],
        "dq_source": getattr(obj, "dq_source", True) if getattr(obj, "dq_source", True) is not None else True,
        "dq_verification": getattr(obj, "dq_verification", True) if getattr(obj, "dq_verification", True) is not None else True,
        "dq_dates": getattr(obj, "dq_dates", True) if getattr(obj, "dq_dates", True) is not None else True,
        "dq_hide_unverified": bool(getattr(obj, "dq_hide_unverified", False)),
        "auto_refresh_minutes": getattr(obj, "auto_refresh_minutes", 60),
        "alerts_enabled": getattr(obj, "alerts_enabled", True),
        "email_alerts": getattr(obj, "email_alerts", False),
        "weekly_digest": getattr(obj, "weekly_digest", True),
    }

@router.get("/settings")
def get_settings(request: Request, db: Session = Depends(get_db)):
    ws = _workspace_id(request)
    return _settings_out(_get_or_create_settings(db, ws))

@router.put("/settings")
def put_settings(payload: dict, request: Request, db: Session = Depends(get_db)):
    ws = _workspace_id(request)
    obj = _get_or_create_settings(db, ws)
    if "default_market" in payload and payload["default_market"] is not None:
        obj.default_market = str(payload["default_market"])[:100]
    if "default_currency" in payload and payload["default_currency"] is not None:
        obj.default_currency = str(payload["default_currency"])[:10]
        if hasattr(obj, "currency"):
            obj.currency = obj.default_currency
    if "default_period" in payload and payload["default_period"] is not None:
        try:
            obj.default_period = int(payload["default_period"])
        except Exception:
            pass
    if "monitoring_categories" in payload and payload["monitoring_categories"] is not None:
        mc = payload["monitoring_categories"]
        if hasattr(obj, "monitoring_categories"):
            # model may store JSON or TEXT — store as JSON string if TEXT, list if JSON
            try:
                obj.monitoring_categories = mc
            except Exception:
                obj.monitoring_categories = json.dumps(mc)
    for field in ("dq_source", "dq_verification", "dq_dates", "dq_hide_unverified", "alerts_enabled", "email_alerts", "weekly_digest"):
        if field in payload and payload[field] is not None and hasattr(obj, field):
            setattr(obj, field, bool(payload[field]))
    if hasattr(obj, "updated_at"):
        obj.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return _settings_out(obj)

# --- Integrations: engine prefs only, workspace-scoped ---

DEFAULT_INTEGRATIONS = [
    {"key": "competitive", "name": "Competitive Engine", "description": "Competitors, observations and battlecards"},
    {"key": "pricing", "name": "Pricing Engine", "description": "Price observations"},
    {"key": "market", "name": "Market Engine", "description": "Demand and market metrics"},
    {"key": "consumer", "name": "Consumer Pulse", "description": "Social mentions and sentiment"},
    {"key": "risk", "name": "Risk Sentinel", "description": "Risks and threats"},
    {"key": "knowledge", "name": "Knowledge Base", "description": "Knowledge chunks"},
]

def _ensure_integrations(db: Session):
    existing = {r.key for r in db.scalars(select(models.CompetitiveIntegration)).all()}
    for d in DEFAULT_INTEGRATIONS:
        if d["key"] not in existing:
            db.add(models.CompetitiveIntegration(key=d["key"], name=d["name"], description=d["description"]))
    db.commit()

def _integration_out(it) -> dict:
    return {
        "key": it.key,
        "name": it.name,
        "description": getattr(it, "description", "") or "",
        "enabled": bool(getattr(it, "enabled", False)),
        "connected": bool(getattr(it, "connected", False)),
        "last_sync_at": getattr(it, "last_sync_at", None),
        "last_sync_status": getattr(it, "last_sync_status", "never") or "never",
        "last_sync_count": getattr(it, "last_sync_count", 0) or 0,
        "record_count": getattr(it, "last_sync_count", 0) or 0,
    }

@router.get("/integrations")
def list_integrations(db: Session = Depends(get_db)):
    _ensure_integrations(db)
    rows = db.scalars(select(models.CompetitiveIntegration).order_by(models.CompetitiveIntegration.key)).all()
    return [_integration_out(r) for r in rows]

@router.post("/integrations/{key}/connect")
def connect_integration(key: str, db: Session = Depends(get_db)):
    _ensure_integrations(db)
    it = db.scalars(select(models.CompetitiveIntegration).where(models.CompetitiveIntegration.key == key)).first()
    if not it:
        raise HTTPException(404, "Integration not found.")
    it.connected = True
    it.enabled = True
    db.add(it); db.commit()
    return _integration_out(it)

@router.post("/integrations/{key}/disconnect")
def disconnect_integration(key: str, db: Session = Depends(get_db)):
    it = db.scalars(select(models.CompetitiveIntegration).where(models.CompetitiveIntegration.key == key)).first()
    if not it:
        raise HTTPException(404, "Integration not found.")
    it.connected = False
    it.enabled = False
    db.add(it); db.commit()
    return _integration_out(it)

@router.post("/integrations/{key}/sync")
def sync_integration(key: str, db: Session = Depends(get_db)):
    it = db.scalars(select(models.CompetitiveIntegration).where(models.CompetitiveIntegration.key == key)).first()
    if not it:
        raise HTTPException(404, "Integration not found.")
    # Real count: count rows in the matching table if we know it, else keep last count
    count = 0
    try:
        table_map = {
            "competitive": models.Competitor,
            "pricing": models.Pricing,
            "market": None,
            "consumer": None,
            "risk": None,
            "knowledge": None,
        }
        model = table_map.get(key)
        if model is not None:
            count = db.scalar(select(func.count(model.id))) or 0
    except Exception:
        count = getattr(it, "last_sync_count", 0) or 0
    it.connected = True
    it.enabled = True
    it.last_sync_at = datetime.now(timezone.utc).replace(tzinfo=None)
    it.last_sync_status = "ok"
    it.last_sync_count = int(count)
    db.add(it); db.commit()
    out = _integration_out(it)
    out["record_count"] = int(count)
    return out

# --- REMOVED: global roles. Any old client calling these gets a clear error, not a user list. ---

@router.get("/roles")
def roles_removed():
    raise HTTPException(410, "Roles moved to /workspaces. This endpoint no longer lists users.")

@router.post("/roles/assign")
def roles_assign_removed():
    raise HTTPException(410, "Roles moved to /workspaces. This endpoint no longer changes roles.")
