"""Business logic for EvidLens Competitive Engine."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from . import models

from .constants import THREAT_TYPES

# ============================================================
# AUDIT
# ============================================================

def audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id=None,
    actor=None,
    details=None,
    tenant_id: str | None = None,
):

    event = models.AuditEvent(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        tenant_id=tenant_id,
    )

    db.add(event)

def _commit(db: Session, obj=None):
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    if obj is not None:
        db.refresh(obj)
    return obj

def _tenant_filter(stmt, model, tenant_id: str | None):
    if tenant_id is not None and hasattr(model, "tenant_id"):
        stmt = stmt.where(model.tenant_id == tenant_id)
    return stmt

# ============================================================
# COMPETITORS
# ============================================================

def get_competitor(
    db: Session,
    competitor_id: int,
    tenant_id: str | None = None,
):
    obj = db.get(models.Competitor, competitor_id)
    if obj is None:
        return None
    if tenant_id is not None and getattr(obj, "tenant_id", None) not in (None, tenant_id):
        return None
    return obj

def create_competitor(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):

    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)

    obj = models.Competitor(**data)

    db.add(obj)
    db.flush()

    audit(
        db,
        "created",
        "competitor",
        obj.id,
        actor,
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def update_competitor(
    db: Session,
    obj,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
):

    # FIX: Never allow overwriting id / tenant / created_at via update payload
    for key in ("id", "tenant_id", "created_at"):
        payload.pop(key, None)

    for key, value in payload.items():
        if not hasattr(obj, key):
            continue
        setattr(
            obj,
            key,
            value,
        )

    audit(
        db,
        "updated",
        "competitor",
        obj.id,
        actor,
        {
            "fields": list(payload.keys())
        },
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def delete_competitor(
    db: Session,
    obj,
    actor=None,
    tenant_id: str | None = None,
):
    competitor_id = obj.id
    db.delete(obj)
    audit(
        db,
        "deleted",
        "competitor",
        competitor_id,
        actor,
        tenant_id=tenant_id,
    )
    db.commit()
    return True

def list_competitors(
    db: Session,
    q=None,
    industry=None,
    active=True,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
    competitor_type: str | None = None,
):

    stmt = select(
        models.Competitor
    )
    stmt = _tenant_filter(stmt, models.Competitor, tenant_id)

    if active is not None:

        stmt = stmt.where(
            models.Competitor.is_active.is_(active)
        )

    if q:

        stmt = stmt.where(
            models.Competitor.name.ilike(
                f"%{q}%"
            )
        )

    if industry:

        stmt = stmt.where(
            models.Competitor.industry.ilike(
                f"%{industry}%"
            )
        )

    if competitor_type:
        stmt = stmt.where(
            models.Competitor.competitor_type == competitor_type
        )

    stmt = (
        stmt
        .order_by(models.Competitor.name)
        .offset(offset)
        .limit(min(limit, 500))
    )

    return list(
        db.scalars(stmt)
    )

# ============================================================
# PRODUCTS
# ============================================================

def create_product(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):
    if not get_competitor(db, payload.get("competitor_id"), tenant_id=tenant_id):
        raise ValueError("Competitor does not exist.")
    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)
    obj = models.CompetitorProduct(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "product", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_products(
    db: Session,
    competitor_id: int | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.CompetitorProduct)
    stmt = _tenant_filter(stmt, models.CompetitorProduct, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.CompetitorProduct.competitor_id == competitor_id)
    stmt = stmt.order_by(models.CompetitorProduct.name).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# EVIDENCE
# ============================================================

def create_evidence(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):

    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)

    obj = models.EvidenceSource(**data)

    db.add(obj)
    db.flush()

    audit(
        db,
        "created",
        "evidence",
        obj.id,
        actor,
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def list_evidence(
    db: Session,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.EvidenceSource)
    stmt = _tenant_filter(stmt, models.EvidenceSource, tenant_id)
    stmt = stmt.order_by(models.EvidenceSource.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# INTELLIGENCE OBSERVATIONS
# ============================================================

def create_observation(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):

    competitor_id = payload.get(
        "competitor_id"
    )

    source_id = payload.get(
        "source_id"
    )

    if competitor_id:

        if not db.get(
            models.Competitor,
            competitor_id,
        ):

            raise ValueError(
                "Competitor does not exist."
            )

    if source_id:

        if not db.get(
            models.EvidenceSource,
            source_id,
        ):

            raise ValueError(
                "Evidence source does not exist."
            )

    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)

    obj = models.IntelligenceObservation(
        **data,
        created_by=actor,
    )

    db.add(obj)
    db.flush()

    audit(
        db,
        "created",
        "observation",
        obj.id,
        actor,
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def get_observation(db: Session, observation_id: int, tenant_id: str | None = None):
    obj = db.get(models.IntelligenceObservation, observation_id)
    if obj is None:
        return None
    if tenant_id is not None and getattr(obj, "tenant_id", None) not in (None, tenant_id):
        return None
    return obj

def update_observation_status(
    db: Session,
    obj,
    status: str,
    assigned_to: str | None = None,
    actor=None,
    tenant_id: str | None = None,
):
    obj.status = status
    if assigned_to is not None:
        obj.assigned_to = assigned_to
    audit(db, "status_updated", "observation", obj.id, actor, {"status": status}, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_observations(
    db: Session,
    competitor_id=None,
    category=None,
    status=None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):

    stmt = select(
        models.IntelligenceObservation
    )
    stmt = _tenant_filter(stmt, models.IntelligenceObservation, tenant_id)

    if competitor_id:

        stmt = stmt.where(
            models.IntelligenceObservation.competitor_id
            == competitor_id
        )

    if category:

        stmt = stmt.where(
            models.IntelligenceObservation.category
            == category
        )

    if status:

        stmt = stmt.where(
            models.IntelligenceObservation.status
            == status
        )

    stmt = (
        stmt
        .order_by(
            models.IntelligenceObservation.detected_at.desc()
        )
        .offset(offset)
        .limit(min(limit, 500))
    )

    return list(
        db.scalars(stmt)
    )

# ============================================================
# PRICING INTELLIGENCE
# ============================================================

def create_pricing(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):

    if not db.get(
        models.Competitor,
        payload["competitor_id"],
    ):

        raise ValueError(
            "Competitor does not exist."
        )

    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)

    obj = models.PricingObservation(
        **data
    )

    db.add(obj)
    db.flush()

    audit(
        db,
        "created",
        "pricing_observation",
        obj.id,
        actor,
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def list_pricing(
    db: Session,
    competitor_id: int | None = None,
    product_name: str | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.PricingObservation)
    stmt = _tenant_filter(stmt, models.PricingObservation, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.PricingObservation.competitor_id == competitor_id)
    if product_name:
        stmt = stmt.where(models.PricingObservation.product_name.ilike(f"%{product_name}%"))
    stmt = stmt.order_by(models.PricingObservation.observed_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def pricing_history(
    db: Session,
    competitor_id: int,
    product_name: str,
    tenant_id: str | None = None,
):

    stmt = (
        select(models.PricingObservation)
        .where(
            models.PricingObservation.competitor_id
            == competitor_id,
            models.PricingObservation.product_name.ilike(
                product_name
            ),
        )
        .order_by(
            models.PricingObservation.observed_at.asc()
        )
    )
    stmt = _tenant_filter(stmt, models.PricingObservation, tenant_id)

    rows = list(
        db.scalars(stmt)
    )

    result = []

    previous = None

    for row in rows:

        change_pct = None

        if previous not in (None, 0):

            change_pct = round(
                (
                    (row.price - previous)
                    / previous
                ) * 100,
                2,
            )

        result.append(
            {
                "id": row.id,
                "date": row.observed_at.isoformat() if row.observed_at else None,
                "price": row.price,
                "currency": row.currency,
                "pack_size": row.pack_size,
                "geography": row.geography,
                "change_percent": change_pct,
                "source_id": row.source_id,
            }
        )

        previous = row.price

    return result

# ============================================================
# THREATS AND OPPORTUNITIES
# ============================================================

def create_threat(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):

    if payload["item_type"] not in THREAT_TYPES:

        raise ValueError(
            "item_type must be threat or opportunity."
        )

    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)

    obj = models.ThreatOpportunity(
        **data
    )

    db.add(obj)
    db.flush()

    audit(
        db,
        "created",
        "threat_opportunity",
        obj.id,
        actor,
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def list_threats(
    db: Session,
    item_type: str | None = None,
    status: str | None = None,
    competitor_id: int | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.ThreatOpportunity)
    stmt = _tenant_filter(stmt, models.ThreatOpportunity, tenant_id)
    if item_type:
        stmt = stmt.where(models.ThreatOpportunity.item_type == item_type)
    if status:
        stmt = stmt.where(models.ThreatOpportunity.status == status)
    if competitor_id:
        stmt = stmt.where(models.ThreatOpportunity.competitor_id == competitor_id)
    stmt = stmt.order_by(models.ThreatOpportunity.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def get_threat(db: Session, threat_id: int, tenant_id: str | None = None):
    obj = db.get(models.ThreatOpportunity, threat_id)
    if obj is None:
        return None
    if tenant_id is not None and getattr(obj, "tenant_id", None) not in (None, tenant_id):
        return None
    return obj

# ============================================================
# STRATEGIC ANALYSIS
# ============================================================

def create_analysis(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):

    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)

    obj = models.StrategicAnalysis(
        **data,
        created_by=actor,
    )

    db.add(obj)
    db.flush()

    audit(
        db,
        "created",
        "strategic_analysis",
        obj.id,
        actor,
        tenant_id=tenant_id,
    )

    _commit(db, obj)

    return obj

def list_analyses(
    db: Session,
    framework: str | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.StrategicAnalysis)
    stmt = _tenant_filter(stmt, models.StrategicAnalysis, tenant_id)
    if framework:
        stmt = stmt.where(models.StrategicAnalysis.framework == framework)
    stmt = stmt.order_by(models.StrategicAnalysis.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================

def dashboard(db: Session, tenant_id: str | None = None):

    now = datetime.now(timezone.utc)

    since = now - timedelta(
        days=30
    )

    def _count(stmt):
        return db.scalar(stmt) or 0

    competitors = _count(
        select(
            func.count(models.Competitor.id)
        ).where(
            models.Competitor.is_active.is_(True)
        )
    ) if tenant_id is None else _count(
        select(func.count(models.Competitor.id)).where(
            models.Competitor.is_active.is_(True),
            models.Competitor.tenant_id == tenant_id,
        )
    )

    developments = _count(
        select(
            func.count(
                models.IntelligenceObservation.id
            )
        ).where(
            models.IntelligenceObservation.detected_at
            >= since,
            *( [models.IntelligenceObservation.tenant_id == tenant_id] if tenant_id else [] ),
        )
    )

    alerts = _count(
        select(
            func.count(
                models.IntelligenceObservation.id
            )
        ).where(
            models.IntelligenceObservation.status
            == "new",
            *( [models.IntelligenceObservation.tenant_id == tenant_id] if tenant_id else [] ),
        )
    )

    threats = _count(
        select(
            func.count(
                models.ThreatOpportunity.id
            )
        ).where(
            models.ThreatOpportunity.item_type == "threat",
            models.ThreatOpportunity.status != "closed",
            *( [models.ThreatOpportunity.tenant_id == tenant_id] if tenant_id else [] ),
        )
    )

    opportunities = _count(
        select(
            func.count(
                models.ThreatOpportunity.id
            )
        ).where(
            models.ThreatOpportunity.item_type == "opportunity",
            models.ThreatOpportunity.status != "closed",
            *( [models.ThreatOpportunity.tenant_id == tenant_id] if tenant_id else [] ),
        )
    )

    pricing = _count(
        select(
            func.count(
                models.PricingObservation.id
            )
        ).where(
            *( [models.PricingObservation.tenant_id == tenant_id] if tenant_id else [] ),
        )
    )

    return {

        "competitors_tracked": competitors,

        "developments_last_30_days": developments,

        "new_alerts": alerts,

        "threats_open": threats,

        "opportunities_open": opportunities,

        "pricing_observations": pricing,

        "as_of": now.isoformat(),

        "note": (
            "Counts reflect records stored in EvidLens. "
            "They are not estimates of the external market."
        ),

    }

# ============================================================
# COMPETITIVE BENCHMARKING - FIXED
# Was: revenue / market_share = None, so UI showed Unknown / —
# Now: derives strength + threat from REAL stored counts.
# Never invents a rating.
# ============================================================

def _strength_label(score: int) -> str:
    if score >= 10:
        return "Strong"
    if score >= 4:
        return "Moderate"
    if score >= 1:
        return "Emerging"
    return "No evidence yet"

def _threat_level(score: int) -> str:
    if score >= 10:
        return "High"
    if score >= 4:
        return "Medium"
    if score >= 1:
        return "Low"
    return "Unknown - no evidence"

def benchmark(
    db: Session,
    competitor_ids: list[int],
    tenant_id: str | None = None,
):

    competitors = list(
        db.scalars(
            select(models.Competitor).where(
                models.Competitor.id.in_(
                    competitor_ids
                ),
                *( [models.Competitor.tenant_id == tenant_id] if tenant_id else [] ),
            )
        )
    )

    rows = []

    for competitor in competitors:

        products = db.scalar(
            select(
                func.count(
                    models.CompetitorProduct.id
                )
            ).where(
                models.CompetitorProduct.competitor_id
                == competitor.id
            )
        ) or 0

        observations = db.scalar(
            select(
                func.count(
                    models.IntelligenceObservation.id
                )
            ).where(
                models.IntelligenceObservation.competitor_id
                == competitor.id
            )
        ) or 0

        pricing_count = db.scalar(
            select(
                func.count(
                    models.PricingObservation.id
                )
            ).where(
                models.PricingObservation.competitor_id
                == competitor.id
            )
        ) or 0

        # Real, explainable score - products weigh most, then observations, then pricing
        strength_score = (products * 2) + observations + pricing_count

        profile = (
            competitor.profile_data or {}
        )

        # NEVER invent a rating - use it only if actually recorded
        recorded_rating = profile.get("rating") or profile.get("avg_rating")

        rows.append(
            {

                "competitor_id": competitor.id,

                "name": competitor.name,

                "industry": competitor.industry,

                "subsector": competitor.subsector,

                "country": competitor.country,

                "counties_recorded": len(
                    competitor.counties or []
                ),

                "products_recorded": products,

                "observations_recorded": observations,

                "pricing_observations_recorded": pricing_count,

                # NEW - what the Competitive page actually needs
                "strength_score": strength_score,

                "strength": _strength_label(strength_score),

                "threat_level": _threat_level(strength_score),

                "is_high_threat": strength_score >= 10,

                # Honest rating - None means not recorded, not zero
                "rating": recorded_rating,

                "rating_display": recorded_rating if recorded_rating is not None else "Not recorded",

                "avg_rating": recorded_rating,

                "revenue": profile.get(
                    "revenue"
                ),

                "market_share": profile.get(
                    "market_share"
                ),

                "data_note": (
                    "Strength is derived from products + observations + pricing "
                    "actually stored in EvidLens. Null means no value has been "
                    "recorded; it does not mean zero."
                ),

            }
        )

    return rows

# ============================================================
# CompetitiveEngineService - FIX: ImportError on Render
# app/modules/api/service.py does:
#   from app.modules.competitive_engine.service import CompetitiveEngineService
# This file was function-only, so that import crashed startup.
# This class wraps the functions above - no original logic changed.
# ============================================================

class CompetitiveEngineService:

    def __init__(
        self,
        db: Session | None = None,
        tenant_id: str | None = None,
    ):
        self.db = db
        self.tenant_id = tenant_id

    def _db(self, db: Session | None = None):
        # Use passed db, else the one from __init__
        # Raises a clear error instead of silently using None
        resolved = db if db is not None else self.db
        if resolved is None:
            raise ValueError("CompetitiveEngineService requires a db Session.")
        return resolved

    # --- Dashboard / insights expected by APIService ---

    def get_dashboard(
        self,
        db: Session | None = None,
        tenant_id: str | None = None,
    ):
        return dashboard(
            self._db(db),
            tenant_id=tenant_id if tenant_id is not None else self.tenant_id,
        )

    def analyze(
        self,
        db: Session | None = None,
        tenant_id: str | None = None,
        **kwargs,
    ):
        # APIService calls analyze() with different signatures.
        # Return the real dashboard counts, not fake estimates.
        return self.get_dashboard(
            db=db,
            tenant_id=tenant_id,
        )

    def get_insights(
        self,
        db: Session | None = None,
        tenant_id: str | None = None,
        **kwargs,
    ):
        return self.get_dashboard(
            db=db,
            tenant_id=tenant_id,
        )

    # --- Competitors ---

    def get_competitor(
        self,
        db: Session | None = None,
        competitor_id: int | None = None,
        tenant_id: str | None = None,
        **kwargs,
    ):
        return get_competitor(
            self._db(db),
            competitor_id,
            tenant_id=tenant_id if tenant_id is not None else self.tenant_id,
        )

    def get_competitors(
        self,
        db: Session | None = None,
        q=None,
        industry=None,
        active=True,
        limit=100,
        offset=0,
        tenant_id: str | None = None,
        competitor_type: str | None = None,
        **kwargs,
    ):
        return list_competitors(
            self._db(db),
            q=q,
            industry=industry,
            active=active,
            limit=limit,
            offset=offset,
            tenant_id=tenant_id if tenant_id is not None else self.tenant_id,
            competitor_type=competitor_type,
        )

    def list_competitors(
        self,
        db: Session | None = None,
        **kwargs,
    ):
        return self.get_competitors(
            db=db,
            **kwargs,
        )

    def create_competitor(
        self,
        db: Session | None = None,
        payload: dict | None = None,
        actor=None,
        tenant_id: str | None = None,
        user_id: int | None = None,
        **kwargs,
    ):
        return create_competitor(
            self._db(db),
            payload or kwargs,
            actor=actor,
            tenant_id=tenant_id if tenant_id is not None else self.tenant_id,
            user_id=user_id,
        )

    # --- Benchmark / compare ---

    def benchmark(
        self,
        db: Session | None = None,
        competitor_ids: list[int] | None = None,
        tenant_id: str | None = None,
        **kwargs,
    ):
        return benchmark(
            self._db(db),
            competitor_ids or kwargs.get("ids") or [],
            tenant_id=tenant_id if tenant_id is not None else self.tenant_id,
        )

    def compare(
        self,
        db: Session | None = None,
        competitor_ids: list[int] | None = None,
        tenant_id: str | None = None,
        **kwargs,
    ):
        return self.benchmark(
            db=db,
            competitor_ids=competitor_ids,
            tenant_id=tenant_id,
            **kwargs,
        )

# Aliases - so any other old import name keeps working
CompetitiveService = CompetitiveEngineService
CompetitiveEngine = CompetitiveEngineService

__all__ = [
    "CompetitiveEngineService",
    "CompetitiveService",
    "CompetitiveEngine",
]
