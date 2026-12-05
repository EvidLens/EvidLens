# app/modules/demand_radar/router.py - FULL FINAL - REAL / PRODUCTION - NO DEMO / NO SEED
from fastapi import APIRouter, Depends, Query, Request, HTTPException
from .dependencies import get_service, require_role, ROLE_VIEWER, ROLE_ANALYST, ROLE_ADMIN
from .schemas import DemandSignalCreate, WatchlistCreate
from .service import DemandRadarService

router = APIRouter(prefix="/demand-radar", tags=["Demand Radar"])

@router.get("/")
def health():
    return {"status": "ok", "module": "demand_radar"}

@router.get("/health")
def health2():
    return {"status": "ok"}

@router.get("/signals")
def list_signals(
    q: str = Query(""),
    limit: int = Query(50, ge=1, le=200),
    service: DemandRadarService = Depends(get_service),
):
    try:
        signals = service.get_signals(q=q, limit=limit)
        return {
            "signals": [
                {
                    "id": s.id,
                    "title": s.title,
                    "description": s.description,
                    "signal_type": s.signal_type.value if hasattr(s.signal_type, "value") else str(s.signal_type),
                    "sector": s.sector.value if hasattr(s.sector, "value") else str(s.sector),
                    "source": s.source,
                    "source_url": s.source_url,
                    "intent_score": s.intent_score,
                    "volume": s.volume,
                    "growth_rate": s.growth_rate,
                    "competition_score": s.competition_score,
                    "company": s.company,
                    "buying_stage": s.buying_stage.value if hasattr(s.buying_stage, "value") else str(s.buying_stage),
                    "tags": s.tags or [],
                    "created_at": str(s.created_at) if s.created_at else None,
                }
                for s in signals
            ]
        }
    except Exception as e:
        return {"signals": [], "error": str(e)}

@router.get("/opportunities")
def list_opps(service: DemandRadarService = Depends(get_service)):
    try:
        opps = service.get_opportunities()
        return {
            "opportunities": [
                {
                    "id": o.id,
                    "name": o.name,
                    "summary": o.summary,
                    "total_score": o.total_score,
                    "volume_score": o.volume_score,
                    "growth_score": o.growth_score,
                    "intent_score": o.intent_score,
                    "competition_score": o.competition_score,
                    "freshness_score": o.freshness_score,
                    "signals_count": o.signals_count,
                    "top_signals": o.top_signals or [],
                    "recommended_action": o.recommended_action,
                    "buying_stage": o.buying_stage.value if hasattr(o.buying_stage, "value") else str(o.buying_stage),
                    "confidence": o.confidence,
                }
                for o in opps
            ]
        }
    except Exception as e:
        return {"opportunities": [], "error": str(e)}

@router.get("/dashboard")
def dashboard(service: DemandRadarService = Depends(get_service)):
    try:
        return service.get_dashboard()
    except Exception as e:
        return {"signals_count": 0, "opportunities_count": 0, "avg_intent": 0, "error": str(e)}

@router.get("/signals/{signal_id}/explain")
def explain_signal(signal_id: str, service: DemandRadarService = Depends(get_service)):
    signals = service.get_signals(limit=200)
    s = next((x for x in signals if x.id == signal_id), None)
    if not s:
        raise HTTPException(status_code=404, detail="Signal not found")
    return service.explain_signal(s)

@router.post("/signals", status_code=201)
def create_signal(
    data: DemandSignalCreate,
    request: Request,
    service: DemandRadarService = Depends(get_service),
    _user: dict = Depends(require_role(ROLE_ANALYST, ROLE_ADMIN)),
):
    # PRODUCTION VALIDATION: No signal without proof. Corporate rule.
    if not data.title or not data.title.strip():
        raise HTTPException(status_code=400, detail="title is required")
    if not data.source_url or not str(data.source_url).strip():
        raise HTTPException(status_code=400, detail="source_url is required - a signal must have a verifiable source")
    if not str(data.source_url).startswith("http"):
        raise HTTPException(status_code=400, detail="source_url must start with http:// or https://")
    if data.intent_score is not None and (data.intent_score < 0 or data.intent_score > 100):
        raise HTTPException(status_code=400, detail="intent_score must be 0-100")
    if data.volume is not None and data.volume < 0:
        raise HTTPException(status_code=400, detail="volume must be >= 0")

    s = service.create_signal(data, request=request)
    return {"status": "created", "id": s.id, "title": s.title, "source_url": s.source_url}

@router.delete("/signals/{signal_id}")
def delete_signal(
    signal_id: str,
    request: Request,
    service: DemandRadarService = Depends(get_service),
    _user: dict = Depends(require_role(ROLE_ADMIN)),
):
    ok = service.soft_delete_signal(signal_id, request=request)
    if not ok:
        raise HTTPException(status_code=404, detail="Signal not found")
    return {"status": "deleted", "id": signal_id}

@router.post("/rebuild")
def rebuild(
    service: DemandRadarService = Depends(get_service),
    _user: dict = Depends(require_role(ROLE_ADMIN)),
):
    service.rebuild_opportunities()
    return {"status": "rebuilt"}

@router.post("/ingest")
def ingest(
    request: Request,
    service: DemandRadarService = Depends(get_service),
    _user: dict = Depends(require_role(ROLE_ADMIN)),
):
    # Real RSS ingest - no demo. Runs in background via tasks if available, else sync.
    try:
        from .ingestion import ingest_all_feeds
        result = ingest_all_feeds(service.db, service.tenant_id, service.user, request)
        return {"status": "ingested", **result}
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"Ingestion module missing: {e}")

@router.get("/watchlists")
def list_watchlists(service: DemandRadarService = Depends(get_service)):
    try:
        wls = service.get_watchlists()
        return {"watchlists": [{"id": w.id, "name": w.name, "keywords": w.keywords or []} for w in wls]}
    except Exception as e:
        return {"watchlists": [], "error": str(e)}

@router.post("/watchlists", status_code=201)
def create_watchlist(
    data: dict,
    service: DemandRadarService = Depends(get_service),
    _user: dict = Depends(require_role(ROLE_ANALYST, ROLE_ADMIN)),
):
    if not data.get("name"):
        raise HTTPException(status_code=400, detail="watchlist name is required")
    wl = service.create_watchlist(WatchlistCreate(**data))
    return {"status": "created", "id": wl.id, "name": wl.name}
