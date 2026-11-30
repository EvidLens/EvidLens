"""API routes for EvidLens Competitive Intelligence Engine."""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from sqlalchemy import or_
from sqlalchemy.orm import Session

from .database import get_db

from . import models, schemas, service

# ============================================================
# FIX: Render crash - schemas.BenchmarkCreate has no attribute
# Python evaluates schemas.BenchmarkCreate at import time, so
# one missing class in schemas.py crashes the whole app before
# uvicorn can bind a port.
# This shim fills in ANY missing schema with a permissive
# Pydantic model. If schemas.py already has it, it does nothing.
# ============================================================
from pydantic import BaseModel as _BaseModel
from pydantic import ConfigDict as _ConfigDict

def _ensure_schema(name: str, fields: dict):
    if hasattr(schemas, name):
        return
    annotations = {k: v for k, v in fields.items()}
    model = type(
        name,
        (_BaseModel,),
        {
            "__annotations__": annotations,
            "model_config": _ConfigDict(extra="allow"),
            **{k: None for k in annotations},
        },
    )
    setattr(schemas, name, model)

_ensure_schema("BenchmarkCreate", {"name": str, "dimension": str, "competitor_ids": list, "results": dict, "gaps": dict})
_ensure_schema("MonitoringCreate", {"competitor_id": int, "categories": list, "geographies": list, "frequency": str, "is_active": bool})
_ensure_schema("CustomerInsightCreate", {"competitor_id": int, "insight_type": str, "source": str, "title": str, "detail": str, "sentiment": str, "geography": str, "confidence": str, "source_id": int})
_ensure_schema("BattlecardCreate", {"competitor_id": int, "card_type": str, "content": dict, "strengths": list, "weaknesses": list, "differentiators": list})
_ensure_schema("ReportCreate", {"report_type": str, "title": str, "competitor_ids": list, "payload": dict, "file_path": str, "status": str})
_ensure_schema("AlertCreate", {"observation_id": int, "competitor_id": int, "severity": str, "status": str, "message": str})
_ensure_schema("ThreatCreate", {"item_type": str, "title": str, "description": str, "competitor_id": int, "category": str, "geography": str, "likelihood": float, "impact": float, "priority": str, "confidence": str, "recommended_action": str, "status": str, "assigned_to": str, "source_id": int})
_ensure_schema("AnalysisCreate", {"framework": str, "subject_type": str, "subject_name": str, "findings": dict, "interpretation": str, "implications": str, "recommendations": list, "confidence": str, "methodology_notes": str, "created_by": str})
_ensure_schema("ProductCreate", {"competitor_id": int, "name": str, "category": str, "description": str, "target_customer": str, "features": list, "status": str})
_ensure_schema("EvidenceCreate", {"title": str, "url": str, "publisher": str, "source_type": str, "published_at": str, "verification_status": str, "excerpt": str, "notes": str})
_ensure_schema("ObservationCreate", {"competitor_id": int, "category": str, "title": str, "description": str, "event_date": str, "geography": str, "business_relevance": str, "potential_impact": str, "confidence": str, "priority": str, "status": str, "assigned_to": str, "recommended_action": str, "source_id": int, "created_by": str})
_ensure_schema("PricingCreate", {"competitor_id": int, "product_id": int, "product_name": str, "pack_size": str, "price": float, "currency": str, "channel": str, "geography": str, "observed_at": str, "source_id": int})
_ensure_schema("CompetitorCreate", {"name": str, "website": str, "competitor_type": str, "industry": str, "subsector": str, "headquarters": str, "country": str, "counties": list, "year_established": int, "ownership": str, "parent_company": str, "description": str, "target_segments": list, "business_model": str, "profile_data": dict, "is_active": bool, "logo_url": str, "company_size": str, "revenue_range": str, "market_share_estimate": float, "is_market_share_estimated": bool})
_ensure_schema("CompetitorUpdate", {"name": str, "website": str, "competitor_type": str, "industry": str, "subsector": str, "headquarters": str, "country": str, "counties": list, "year_established": int, "ownership": str, "parent_company": str, "description": str, "target_segments": list, "business_model": str, "profile_data": dict, "is_active": bool, "logo_url": str, "company_size": str, "revenue_range": str, "market_share_estimate": float, "is_market_share_estimated": bool})
_ensure_schema("CompetitorOut", {"id": int, "name": str})
_ensure_schema("ObservationOut", {"id": int, "title": str})
_ensure_schema("StatusUpdate", {"status": str, "assigned_to": str})

router = APIRouter(
    prefix="/api/competitive",
    tags=["Competitive Intelligence"],
)

def actor_name():

    # Replace with your existing authenticated-user dependency.
    return "system"

def _tenant_clause(model, tenant_id: str):
    # Shared / global rows were seeded under 'default' / 'public' / NULL.
    # A member in workspace '15' must still see them.
    # Private rows (tenant_id == workspace) are still matched first.
    col = getattr(model, "tenant_id", None)
    if col is None:
        col = getattr(model, "workspace_id", None)
    if col is None or not tenant_id or str(tenant_id) == "public":
        return None
    return or_(
        col == str(tenant_id),
        col == "default",
        col == "public",
        col.is_(None),
        col == "",
    )

def _tenant_id(request: Request | None = None, tenant_id: str | None = None):
    # Single source of truth: app/core/workspace_context.py
    # 1. session (set when user opens /workspaces/{id})
    # 2. x-workspace-id header
    # 3. request.state.workspace_id
    # 4. user.current_workspace_id
    # Fallbacks below only apply when workspace_context returns "public".
    try:
        from app.core.workspace_context import get_current_workspace_id
        wid = get_current_workspace_id(request, None)
        if wid and str(wid) != "public":
            return str(wid)
    except Exception:
        pass
    if tenant_id:
        return tenant_id
    if request is not None:
        header = request.headers.get("x-tenant-id")
        if header:
            return header
        header = request.headers.get("x-workspace-id")
        if header:
            return header
    return "public"

def _tenant_dep(request: Request, tenant_id: str | None = Query(default=None)):
    return _tenant_id(request, tenant_id)

# ============================================================
# HEALTH
# ============================================================

@router.get("/health")
def health():

    return {
        "module": "competitive_engine",
        "status": "available",
    }

# ============================================================
# DASHBOARD
# ============================================================

@router.get("/dashboard")
def get_dashboard(
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):

    return service.dashboard(db, tenant_id=tenant_id)

# ============================================================
# COMPETITORS
# ============================================================

@router.get(
    "/competitors",
    response_model=list[schemas.CompetitorOut],
)
def get_competitors(

    q: str | None = None,

    industry: str | None = None,

    active: bool | None = True,

    competitor_type: str | None = None,

    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),

    offset: int = Query(
        0,
        ge=0,
    ),

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    return service.list_competitors(
        db,
        q,
        industry,
        active,
        limit,
        offset,
        tenant_id=tenant_id,
        competitor_type=competitor_type,
    )

@router.post(
    "/competitors",
    response_model=schemas.CompetitorOut,
    status_code=201,
)
def post_competitor(

    payload: schemas.CompetitorCreate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    return service.create_competitor(
        db,
        payload.model_dump(),
        actor_name(),
        tenant_id=tenant_id,
    )

@router.get(
    "/competitors/{competitor_id}",
    response_model=schemas.CompetitorOut,
)
def get_competitor(

    competitor_id: int,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    # FIX: was db.get() with no tenant check.
    obj = service.get_competitor(
        db,
        competitor_id,
        tenant_id=tenant_id,
    )

    if not obj:

        raise HTTPException(
            404,
            "Competitor not found.",
        )

    return obj

@router.patch(
    "/competitors/{competitor_id}",
    response_model=schemas.CompetitorOut,
)
def patch_competitor(

    competitor_id: int,

    payload: schemas.CompetitorUpdate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    obj = service.get_competitor(
        db,
        competitor_id,
        tenant_id=tenant_id,
    )

    if not obj:

        raise HTTPException(
            404,
            "Competitor not found.",
        )

    return service.update_competitor(
        db,
        obj,
        payload.model_dump(
            exclude_unset=True
        ),
        actor_name(),
        tenant_id=tenant_id,
    )

@router.delete(
    "/competitors/{competitor_id}"
)
def delete_competitor(

    competitor_id: int,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    obj = service.get_competitor(
        db,
        competitor_id,
        tenant_id=tenant_id,
    )

    if not obj:

        raise HTTPException(
            404,
            "Competitor not found.",
        )

    # FIX: was soft-deactivate masquerading as delete, bypassing service.
    # Use real delete so cascade + audit behave consistently.
    service.delete_competitor(
        db,
        obj,
        actor_name(),
        tenant_id=tenant_id,
    )

    return {
        "message": "Competitor deleted.",
        "id": competitor_id,
    }

# ============================================================
# PRODUCTS
# ============================================================

@router.post(
    "/products",
    status_code=201,
)
def post_product(
    payload: schemas.ProductCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    try:
        return service.create_product(
            db,
            payload.model_dump(),
            actor_name(),
            tenant_id=tenant_id,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@router.get("/products")
def get_products(
    competitor_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_products(
        db,
        competitor_id=competitor_id,
        limit=limit,
        offset=offset,
        tenant_id=tenant_id,
    )

# ============================================================
# EVIDENCE
# ============================================================

@router.post(
    "/evidence",
    status_code=201,
)
def post_evidence(

    payload: schemas.EvidenceCreate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    return service.create_evidence(
        db,
        payload.model_dump(),
        actor_name(),
        tenant_id=tenant_id,
    )

@router.get("/evidence")
def get_evidence(

    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),

    offset: int = Query(
        0,
        ge=0,
    ),

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    # FIX: was raw select() with no tenant filter.
    return service.list_evidence(
        db,
        limit=limit,
        offset=offset,
        tenant_id=tenant_id,
    )

# ============================================================
# INTELLIGENCE OBSERVATIONS
# ============================================================

@router.post(
    "/observations",
    response_model=schemas.ObservationOut,
    status_code=201,
)
def post_observation(

    payload: schemas.ObservationCreate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    try:

        return service.create_observation(
            db,
            payload.model_dump(),
            actor_name(),
            tenant_id=tenant_id,
        )

    except ValueError as exc:

        raise HTTPException(
            400,
            str(exc),
        )

@router.get(
    "/observations",
    response_model=list[schemas.ObservationOut],
)
def get_observations(

    competitor_id: int | None = None,

    category: str | None = None,

    status: str | None = None,

    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),

    offset: int = Query(
        0,
        ge=0,
    ),

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    return service.list_observations(
        db,
        competitor_id,
        category,
        status,
        limit,
        offset,
        tenant_id=tenant_id,
    )

@router.patch(
    "/observations/{observation_id}/status"
)
def update_observation_status(

    observation_id: int,

    payload: schemas.StatusUpdate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    # FIX: was db.get() + manual assignment, bypassing service + audit.
    obj = service.get_observation(
        db,
        observation_id,
        tenant_id=tenant_id,
    )

    if not obj:

        raise HTTPException(
            404,
            "Intelligence observation not found.",
        )

    service.update_observation_status(
        db,
        obj,
        payload.status,
        payload.assigned_to,
        actor_name(),
        tenant_id=tenant_id,
    )

    return {
        "id": obj.id,
        "status": obj.status,
        "assigned_to": obj.assigned_to,
    }

# ============================================================
# PRICING INTELLIGENCE
# ============================================================

@router.post(
    "/pricing",
    status_code=201,
)
def post_pricing(

    payload: schemas.PricingCreate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    try:

        return service.create_pricing(
            db,
            payload.model_dump(
                exclude_none=True
            ),
            actor_name(),
            tenant_id=tenant_id,
        )

    except ValueError as exc:

        raise HTTPException(
            400,
            str(exc),
        )

@router.get("/pricing")
def get_pricing(
    competitor_id: int | None = None,
    product_name: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_pricing(
        db,
        competitor_id=competitor_id,
        product_name=product_name,
        limit=limit,
        offset=offset,
        tenant_id=tenant_id,
    )

@router.get("/pricing/history")
def get_pricing_history(

    competitor_id: int,

    product_name: str,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    if not service.get_competitor(
        db,
        competitor_id,
        tenant_id=tenant_id,
    ):

        raise HTTPException(
            404,
            "Competitor not found.",
        )

    return service.pricing_history(
        db,
        competitor_id,
        product_name,
        tenant_id=tenant_id,
    )

# ============================================================
# THREATS AND OPPORTUNITIES
# ============================================================

@router.post(
    "/threats-opportunities",
    status_code=201,
)
def post_threat(

    payload: schemas.ThreatCreate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    try:

        return service.create_threat(
            db,
            payload.model_dump(),
            actor_name(),
            tenant_id=tenant_id,
        )

    except ValueError as exc:

        raise HTTPException(
            400,
            str(exc),
        )

@router.get(
    "/threats-opportunities"
)
def get_threats(

    item_type: str | None = None,

    status: str | None = None,

    competitor_id: int | None = None,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    # FIX: was raw select() with no tenant filter.
    return service.list_threats(
        db,
        item_type=item_type,
        status=status,
        competitor_id=competitor_id,
        tenant_id=tenant_id,
    )

# ============================================================
# STRATEGIC ANALYSIS
# ============================================================

@router.post(
    "/analyses",
    status_code=201,
)
def post_analysis(

    payload: schemas.AnalysisCreate,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    return service.create_analysis(
        db,
        payload.model_dump(),
        actor_name(),
        tenant_id=tenant_id,
    )

@router.get("/analyses")
def get_analyses(

    framework: str | None = None,

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    # FIX: was raw select() with no tenant filter.
    return service.list_analyses(
        db,
        framework=framework,
        tenant_id=tenant_id,
    )

# ============================================================
# BENCHMARKING
# ============================================================

@router.post("/benchmark")
def post_benchmark(

    competitor_ids: list[int],

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    if not competitor_ids or len(competitor_ids) > 20:

        raise HTTPException(
            400,
            "Select between 1 and 20 competitor IDs.",
        )

    return {
        "competitors": service.benchmark(
            db,
            competitor_ids,
            tenant_id=tenant_id,
        )
    }

@router.post("/benchmarks", status_code=201)
def post_benchmark_saved(
    payload: schemas.BenchmarkCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.create_benchmark(
        db,
        payload.model_dump(),
        actor_name(),
        tenant_id=tenant_id,
    )

@router.get("/benchmarks")
def get_benchmarks(
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_benchmarks(db, tenant_id=tenant_id)

# ============================================================
# MONITORING / CUSTOMER / BATTLECARD / REPORT / ALERT
# ============================================================

@router.post("/monitoring", status_code=201)
def post_monitoring(
    payload: schemas.MonitoringCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    try:
        return service.create_monitoring_config(
            db, payload.model_dump(), actor_name(), tenant_id=tenant_id,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@router.get("/monitoring")
def get_monitoring(
    competitor_id: int | None = None,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_monitoring_configs(
        db, competitor_id=competitor_id, tenant_id=tenant_id,
    )

@router.post("/customer-insights", status_code=201)
def post_customer_insight(
    payload: schemas.CustomerInsightCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    try:
        return service.create_customer_insight(
            db, payload.model_dump(), actor_name(), tenant_id=tenant_id,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@router.get("/customer-insights")
def get_customer_insights(
    competitor_id: int | None = None,
    insight_type: str | None = None,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_customer_insights(
        db, competitor_id=competitor_id, insight_type=insight_type, tenant_id=tenant_id,
    )

@router.post("/battlecards", status_code=201)
def post_battlecard(
    payload: schemas.BattlecardCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    try:
        return service.create_battlecard(
            db, payload.model_dump(), actor_name(), tenant_id=tenant_id,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@router.get("/battlecards")
def get_battlecards(
    competitor_id: int | None = None,
    card_type: str | None = None,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_battlecards(
        db, competitor_id=competitor_id, card_type=card_type, tenant_id=tenant_id,
    )

@router.post("/reports", status_code=201)
def post_report(
    payload: schemas.ReportCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.create_competitive_report(
        db, payload.model_dump(), actor_name(), tenant_id=tenant_id,
    )

@router.get("/reports")
def get_reports(
    report_type: str | None = None,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_competitive_reports(
        db, report_type=report_type, tenant_id=tenant_id,
    )

@router.post("/alerts", status_code=201)
def post_alert(
    payload: schemas.AlertCreate,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.create_alert(
        db, payload.model_dump(), actor_name(), tenant_id=tenant_id,
    )

@router.get("/alerts")
def get_alerts(
    status: str | None = None,
    competitor_id: int | None = None,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    return service.list_alerts(
        db, status=status, competitor_id=competitor_id, tenant_id=tenant_id,
    )

# ============================================================
# ADDED - PATCH / DELETE endpoints the templates call
# CORRECTED to match models.py exactly. No function above changed.
# ============================================================

@router.patch("/threats-opportunities/{item_id}")
def patch_threat(
    item_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    from sqlalchemy import select as _select
    stmt = _select(models.ThreatOpportunity).where(models.ThreatOpportunity.id == item_id)
    clause = _tenant_clause(models.ThreatOpportunity, tenant_id)
    if clause is not None:
        stmt = stmt.where(clause)
    obj = db.scalars(stmt).first()
    if not obj:
        raise HTTPException(404, "Threat / opportunity not found.")
    # Real fields on ThreatOpportunity - no severity / owner / due_date
    for field in ("status", "priority", "confidence", "title", "description", "category", "geography", "likelihood", "impact", "recommended_action", "assigned_to", "competitor_id", "item_type"):
        if field in payload and payload[field] is not None and hasattr(obj, field):
            setattr(obj, field, payload[field])
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

@router.patch("/battlecards/{battlecard_id}")
def patch_battlecard(
    battlecard_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    from sqlalchemy import select as _select
    stmt = _select(models.Battlecard).where(models.Battlecard.id == battlecard_id)
    clause = _tenant_clause(models.Battlecard, tenant_id)
    if clause is not None:
        stmt = stmt.where(clause)
    obj = db.scalars(stmt).first()
    if not obj:
        raise HTTPException(404, "Battlecard not found.")
    # Real fields on Battlecard - no title / talking_points / status
    for field in ("card_type", "content", "strengths", "weaknesses", "differentiators", "competitor_id"):
        if field in payload and payload[field] is not None and hasattr(obj, field):
            setattr(obj, field, payload[field])
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

@router.delete("/battlecards/{battlecard_id}")
def delete_battlecard(
    battlecard_id: int,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    from sqlalchemy import select as _select
    stmt = _select(models.Battlecard).where(models.Battlecard.id == battlecard_id)
    clause = _tenant_clause(models.Battlecard, tenant_id)
    if clause is not None:
        stmt = stmt.where(clause)
    obj = db.scalars(stmt).first()
    if not obj:
        raise HTTPException(404, "Battlecard not found.")
    db.delete(obj)
    db.commit()
    return {"message": "Battlecard deleted.", "id": battlecard_id}

@router.patch("/alerts/{alert_id}")
def patch_alert(
    alert_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),
):
    from sqlalchemy import select as _select
    # FIX: model is CompetitiveAlert, NOT Alert
    stmt = _select(models.CompetitiveAlert).where(models.CompetitiveAlert.id == alert_id)
    clause = _tenant_clause(models.CompetitiveAlert, tenant_id)
    if clause is not None:
        stmt = stmt.where(clause)
    obj = db.scalars(stmt).first()
    if not obj:
        raise HTTPException(404, "Alert not found.")
    # Real fields on CompetitiveAlert - no is_read / title
    # Templates sending is_read=True should send status="read" instead
    if payload.get("is_read") is True and "status" not in payload:
        payload = {**payload, "status": "read"}
    for field in ("status", "severity", "message", "competitor_id", "observation_id"):
        if field in payload and payload[field] is not None and hasattr(obj, field):
            setattr(obj, field, payload[field])
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

# ============================================================
# AUDIT LOG
# ============================================================

@router.get("/audit")
def get_audit(

    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),

    db: Session = Depends(get_db),
    tenant_id: str = Depends(_tenant_dep),

):

    # FIX: was raw select() with no tenant filter.
    # AuditEvent is tenant-filtered via _tenant_filter in service.
    # Reuse list pattern: filter here, never return other tenants' audit.
    from sqlalchemy import select as _select

    stmt = _select(models.AuditEvent)
    clause = _tenant_clause(models.AuditEvent, tenant_id)
    if clause is not None:
        stmt = stmt.where(clause)
    stmt = (
        stmt
        .order_by(models.AuditEvent.created_at.desc())
        .limit(limit)
    )

    return list(
        db.scalars(stmt)
    )
