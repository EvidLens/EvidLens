"""API routes for EvidLens Competitive Intelligence Engine."""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from sqlalchemy.orm import Session

from sqlalchemy import select

from .database import get_db

from . import models, schemas, service

router = APIRouter(
    prefix="/api/competitive",
    tags=["Competitive Intelligence"],
)

def _actor(request: Request) -> str:
    # FIX: Was hardcoded "system" for everyone. Use the authenticated
    # user set by AuthMiddleware when available, else fall back.
    user = getattr(request.state, "user", None) or getattr(request.state, "current_user", None)
    if user is not None:
        return getattr(user, "email", None) or getattr(user, "full_name", None) or str(getattr(user, "id", "system"))
    return "system"

def _tenant(request: Request) -> str | None:
    # FIX: Tenant scoping. AuthMiddleware / workspaces set this; default to
    # None = no filter for legacy public data, so old rows still show.
    tenant = getattr(request.state, "tenant_id", None) or getattr(request.state, "tenant", None)
    if tenant is not None:
        return str(tenant)
    return None

def _user_id(request: Request) -> int | None:
    user = getattr(request.state, "user", None) or getattr(request.state, "current_user", None)
    if user is not None:
        uid = getattr(user, "id", None)
        try:
            return int(uid) if uid is not None else None
        except Exception:
            return None
    return None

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
    request: Request,
    db: Session = Depends(get_db),
):

    return service.dashboard(db, tenant_id=_tenant(request))

# ============================================================
# COMPETITORS
# ============================================================

@router.get(
    "/competitors",
    response_model=list[schemas.CompetitorOut],
)
def get_competitors(

    request: Request,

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

):

    return service.list_competitors(
        db,
        q,
        industry,
        active,
        limit,
        offset,
        tenant_id=_tenant(request),
        competitor_type=competitor_type,
    )

@router.post(
    "/competitors",
    response_model=schemas.CompetitorOut,
    status_code=201,
)
def post_competitor(

    request: Request,

    payload: schemas.CompetitorCreate,

    db: Session = Depends(get_db),

):

    return service.create_competitor(
        db,
        payload.model_dump(),
        _actor(request),
        tenant_id=_tenant(request),
        user_id=_user_id(request),
    )

@router.get(
    "/competitors/{competitor_id}",
    response_model=schemas.CompetitorOut,
)
def get_competitor(

    request: Request,

    competitor_id: int,

    db: Session = Depends(get_db),

):

    obj = service.get_competitor(
        db,
        competitor_id,
        tenant_id=_tenant(request),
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

    request: Request,

    competitor_id: int,

    payload: schemas.CompetitorUpdate,

    db: Session = Depends(get_db),

):

    obj = service.get_competitor(
        db,
        competitor_id,
        tenant_id=_tenant(request),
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
        _actor(request),
        tenant_id=_tenant(request),
    )

@router.delete(
    "/competitors/{competitor_id}"
)
def delete_competitor(

    request: Request,

    competitor_id: int,

    db: Session = Depends(get_db),

):

    obj = service.get_competitor(
        db,
        competitor_id,
        tenant_id=_tenant(request),
    )

    if not obj:

        raise HTTPException(
            404,
            "Competitor not found.",
        )

    obj.is_active = False

    service.audit(
        db,
        "deactivated",
        "competitor",
        obj.id,
        _actor(request),
        tenant_id=_tenant(request),
    )

    db.commit()

    return {
        "message": "Competitor deactivated.",
        "id": competitor_id,
    }

# ============================================================
# PRODUCTS
# ============================================================

@router.post(
    "/products",
    response_model=schemas.ProductOut,
    status_code=201,
)
def post_product(
    request: Request,
    payload: schemas.ProductCreate,
    db: Session = Depends(get_db),
):
    try:
        return service.create_product(
            db,
            payload.model_dump(),
            _actor(request),
            tenant_id=_tenant(request),
            user_id=_user_id(request),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@router.get(
    "/products",
    response_model=list[schemas.ProductOut],
)
def get_products(
    request: Request,
    competitor_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    return service.list_products(
        db,
        competitor_id,
        limit,
        offset,
        tenant_id=_tenant(request),
    )

# ============================================================
# EVIDENCE
# ============================================================

@router.post(
    "/evidence",
    response_model=schemas.EvidenceOut,
    status_code=201,
)
def post_evidence(

    request: Request,

    payload: schemas.EvidenceCreate,

    db: Session = Depends(get_db),

):

    return service.create_evidence(
        db,
        payload.model_dump(),
        _actor(request),
        tenant_id=_tenant(request),
        user_id=_user_id(request),
    )

@router.get(
    "/evidence",
    response_model=list[schemas.EvidenceOut],
)
def get_evidence(

    request: Request,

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

):

    return service.list_evidence(
        db,
        limit,
        offset,
        tenant_id=_tenant(request),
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

    request: Request,

    payload: schemas.ObservationCreate,

    db: Session = Depends(get_db),

):

    try:

        return service.create_observation(
            db,
            payload.model_dump(),
            _actor(request),
            tenant_id=_tenant(request),
            user_id=_user_id(request),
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

    request: Request,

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

):

    return service.list_observations(
        db,
        competitor_id,
        category,
        status,
        limit,
        offset,
        tenant_id=_tenant(request),
    )

@router.patch(
    "/observations/{observation_id}/status"
)
def update_observation_status(

    request: Request,

    observation_id: int,

    payload: schemas.StatusUpdate,

    db: Session = Depends(get_db),

):

    obj = service.get_observation(
        db,
        observation_id,
        tenant_id=_tenant(request),
    )

    if not obj:

        raise HTTPException(
            404,
            "Intelligence observation not found.",
        )

    # FIX: Only overwrite assigned_to when the client actually sent it
    updates = payload.model_dump(exclude_unset=True)
    obj = service.update_observation_status(
        db,
        obj,
        updates.get("status", obj.status),
        updates.get("assigned_to"),
        _actor(request),
        tenant_id=_tenant(request),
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
    response_model=schemas.PricingOut,
    status_code=201,
)
def post_pricing(

    request: Request,

    payload: schemas.PricingCreate,

    db: Session = Depends(get_db),

):

    try:

        return service.create_pricing(
            db,
            payload.model_dump(
                exclude_none=True
            ),
            _actor(request),
            tenant_id=_tenant(request),
            user_id=_user_id(request),
        )

    except ValueError as exc:

        raise HTTPException(
            400,
            str(exc),
        )

@router.get(
    "/pricing",
    response_model=list[schemas.PricingOut],
)
def get_pricing(
    request: Request,
    competitor_id: int | None = None,
    product_name: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    return service.list_pricing(
        db,
        competitor_id,
        product_name,
        limit,
        offset,
        tenant_id=_tenant(request),
    )

@router.get("/pricing/history")
def get_pricing_history(

    request: Request,

    competitor_id: int,

    product_name: str,

    db: Session = Depends(get_db),

):

    if not service.get_competitor(
        db,
        competitor_id,
        tenant_id=_tenant(request),
    ):

        raise HTTPException(
            404,
            "Competitor not found.",
        )

    return service.pricing_history(
        db,
        competitor_id,
        product_name,
        tenant_id=_tenant(request),
    )

# ============================================================
# THREATS AND OPPORTUNITIES
# ============================================================

@router.post(
    "/threats-opportunities",
    response_model=schemas.ThreatOut,
    status_code=201,
)
def post_threat(

    request: Request,

    payload: schemas.ThreatCreate,

    db: Session = Depends(get_db),

):

    try:

        return service.create_threat(
            db,
            payload.model_dump(),
            _actor(request),
            tenant_id=_tenant(request),
            user_id=_user_id(request),
        )

    except ValueError as exc:

        raise HTTPException(
            400,
            str(exc),
        )

@router.get(
    "/threats-opportunities",
    response_model=list[schemas.ThreatOut],
)
def get_threats(

    request: Request,

    item_type: str | None = None,

    status: str | None = None,

    competitor_id: int | None = None,

    limit: int = Query(100, ge=1, le=500),

    offset: int = Query(0, ge=0),

    db: Session = Depends(get_db),

):

    return service.list_threats(
        db,
        item_type,
        status,
        competitor_id,
        limit,
        offset,
        tenant_id=_tenant(request),
    )

# ============================================================
# STRATEGIC ANALYSIS
# ============================================================

@router.post(
    "/analyses",
    response_model=schemas.AnalysisOut,
    status_code=201,
)
def post_analysis(

    request: Request,

    payload: schemas.AnalysisCreate,

    db: Session = Depends(get_db),

):

    return service.create_analysis(
        db,
        payload.model_dump(),
        _actor(request),
        tenant_id=_tenant(request),
        user_id=_user_id(request),
    )

@router.get(
    "/analyses",
    response_model=list[schemas.AnalysisOut],
)
def get_analyses(

    request: Request,

    framework: str | None = None,

    limit: int = Query(100, ge=1, le=500),

    offset: int = Query(0, ge=0),

    db: Session = Depends(get_db),

):

    return service.list_analyses(
        db,
        framework,
        limit,
        offset,
        tenant_id=_tenant(request),
    )

# ============================================================
# BENCHMARKING
# ============================================================

@router.post("/benchmark")
def post_benchmark(

    request: Request,

    competitor_ids: list[int],

    db: Session = Depends(get_db),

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
            tenant_id=_tenant(request),
        )
    }

# ============================================================
# AUDIT LOG
# ============================================================

@router.get("/audit")
def get_audit(

    request: Request,

    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),

    db: Session = Depends(get_db),

):

    stmt = select(models.AuditEvent)
    tenant_id = _tenant(request)
    if tenant_id is not None:
        stmt = stmt.where(models.AuditEvent.tenant_id == tenant_id)
    stmt = (
        stmt
        .order_by(
            models.AuditEvent.created_at.desc()
        )
        .limit(limit)
    )

    rows = list(db.scalars(stmt))
    # FIX: Return plain dicts - raw SQLAlchemy objects are not JSON serializable
    return [
        {
            "id": r.id,
            "actor": r.actor,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "details": r.details,
            "tenant_id": getattr(r, "tenant_id", None),
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
