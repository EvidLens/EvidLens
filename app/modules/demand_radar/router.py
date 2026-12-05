# app/modules/demand_radar/router.py - FULL FINAL
from fastapi import APIRouter, Depends, Query, Request
from .dependencies import get_service
from .schemas import DemandSignalCreate
from .service import DemandRadarService

router = APIRouter(prefix="/demand-radar", tags=["Demand Radar"])

@router.get("/")
def health():
    return {"status": "ok", "module": "demand_radar"}

@router.get("/health")
def health2():
    return {"status": "ok"}

@router.get("/signals")
def list_signals(q: str = Query(""), service: DemandRadarService = Depends(get_service)):
    try:
        signals = service.get_signals(q=q)
        return {"signals": [{"id": s.id, "title": s.title, "description": s.description, "signal_type": s.signal_type.value if hasattr(s.signal_type, "value") else str(s.signal_type), "sector": s.sector.value if hasattr(s.sector, "value") else str(s.sector), "intent_score": s.intent_score, "company": s.company, "buying_stage": s.buying_stage.value if hasattr(s.buying_stage, "value") else str(s.buying_stage)} for s in signals]}
    except Exception as e:
        return {"signals": [], "error": str(e)}

@router.get("/opportunities")
def list_opps(service: DemandRadarService = Depends(get_service)):
    try:
        opps = service.get_opportunities()
        return {"opportunities": [{"id": o.id, "name": o.name, "summary": o.summary, "total_score": o.total_score, "signals_count": o.signals_count, "recommended_action": o.recommended_action} for o in opps]}
    except Exception as e:
        return {"opportunities": [], "error": str(e)}

@router.post("/signals")
def create_signal(data: DemandSignalCreate, request: Request, service: DemandRadarService = Depends(get_service)):
    s = service.create_signal(data, request=request)
    return {"status": "created", "id": s.id, "title": s.title}
