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

        # FIX: was db.get() with no tenant check - User A could
        # attach an observation to User B's competitor.
        if not get_competitor(
            db,
            competitor_id,
            tenant_id=tenant_id,
        ):

            raise ValueError(
                "Competitor does not exist."
            )

    if source_id:

        src = db.get(
            models.EvidenceSource,
            source_id,
        )

        if not src or (
            tenant_id is not None
            and getattr(src, "tenant_id", None) not in (None, tenant_id)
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

    # FIX: was db.get() with no tenant check.
    if not get_competitor(
        db,
        payload.get("competitor_id"),
        tenant_id=tenant_id,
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

    # ADDITION: competitors with at least 1 observation = "with evidence".
    # This is the number home page and Competitive page must agree on.
    with_evidence = 0
    try:
        with_evidence = _count(
            select(
                func.count(
                    func.distinct(models.IntelligenceObservation.competitor_id)
                )
            ).where(
                models.IntelligenceObservation.competitor_id.is_not(None),
                *( [models.IntelligenceObservation.tenant_id == tenant_id] if tenant_id else [] ),
            )
        )
    except Exception:
        with_evidence = 0

    return {

        "competitors_tracked": competitors,

        "competitors_with_evidence": with_evidence,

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
# COMPETITIVE BENCHMARKING
# ============================================================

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

        profile = (
            competitor.profile_data or {}
        )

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

                # FIX: prefer first-class columns. Fall back to legacy profile_data.
                "revenue": (
                    getattr(competitor, "revenue_range", None)
                    or profile.get("revenue")
                ),

                "market_share": (
                    getattr(competitor, "market_share_estimate", None)
                    if getattr(competitor, "market_share_estimate", None) is not None
                    else profile.get("market_share")
                ),

                "market_share_is_estimate": bool(
                    getattr(competitor, "is_market_share_estimated", True)
                ),

                "data_note": (
                    "Null means no value has been recorded; "
                    "it does not mean zero."
                ),

            }
        )

    return rows

def create_benchmark(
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
    if "results" not in data and data.get("competitor_ids"):
        data["results"] = {"rows": benchmark(db, data["competitor_ids"], tenant_id=tenant_id)}
    obj = models.Benchmark(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "benchmark", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_benchmarks(
    db: Session,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.Benchmark)
    stmt = _tenant_filter(stmt, models.Benchmark, tenant_id)
    stmt = stmt.order_by(models.Benchmark.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# ADDITIONS - §3 Monitoring, §7 Customer, §11 Battlecard,
# §12 Reports, §14 Alerts
# ============================================================

def create_monitoring_config(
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
    obj = models.MonitoringConfig(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "monitoring_config", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_monitoring_configs(
    db: Session,
    competitor_id: int | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.MonitoringConfig)
    stmt = _tenant_filter(stmt, models.MonitoringConfig, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.MonitoringConfig.competitor_id == competitor_id)
    stmt = stmt.order_by(models.MonitoringConfig.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def create_customer_insight(
    db: Session,
    payload: dict,
    actor=None,
    tenant_id: str | None = None,
    user_id: int | None = None,
):
    if payload.get("competitor_id") and not get_competitor(db, payload.get("competitor_id"), tenant_id=tenant_id):
        raise ValueError("Competitor does not exist.")
    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)
    obj = models.CustomerInsight(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "customer_insight", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_customer_insights(
    db: Session,
    competitor_id: int | None = None,
    insight_type: str | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.CustomerInsight)
    stmt = _tenant_filter(stmt, models.CustomerInsight, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.CustomerInsight.competitor_id == competitor_id)
    if insight_type:
        stmt = stmt.where(models.CustomerInsight.insight_type == insight_type)
    stmt = stmt.order_by(models.CustomerInsight.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def create_battlecard(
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
    obj = models.Battlecard(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "battlecard", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_battlecards(
    db: Session,
    competitor_id: int | None = None,
    card_type: str | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.Battlecard)
    stmt = _tenant_filter(stmt, models.Battlecard, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.Battlecard.competitor_id == competitor_id)
    if card_type:
        stmt = stmt.where(models.Battlecard.card_type == card_type)
    stmt = stmt.order_by(models.Battlecard.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def create_competitive_report(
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
    obj = models.CompetitiveReport(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "competitive_report", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_competitive_reports(
    db: Session,
    report_type: str | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.CompetitiveReport)
    stmt = _tenant_filter(stmt, models.CompetitiveReport, tenant_id)
    if report_type:
        stmt = stmt.where(models.CompetitiveReport.report_type == report_type)
    stmt = stmt.order_by(models.CompetitiveReport.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def create_alert(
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
    obj = models.CompetitiveAlert(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "competitive_alert", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_alerts(
    db: Session,
    status: str | None = None,
    competitor_id: int | None = None,
    limit=100,
    offset=0,
    tenant_id: str | None = None,
):
    stmt = select(models.CompetitiveAlert)
    stmt = _tenant_filter(stmt, models.CompetitiveAlert, tenant_id)
    if status:
        stmt = stmt.where(models.CompetitiveAlert.status == status)
    if competitor_id:
        stmt = stmt.where(models.CompetitiveAlert.competitor_id == competitor_id)
    stmt = stmt.order_by(models.CompetitiveAlert.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def update_alert_status(
    db: Session,
    obj,
    status: str,
    actor=None,
    tenant_id: str | None = None,
):
    obj.status = status
    audit(db, "status_updated", "competitive_alert", obj.id, actor, {"status": status}, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

# ============================================================
# ADDED - CompetitiveEngineService class
# FIX: app/modules/api/service.py does:
#   from app.modules.competitive_engine.service import CompetitiveEngineService
# This class did not exist, so the whole app crashed at import.
# Thin wrapper around the module-level functions above.
# No function above was changed. Signatures match the functions
# in this file exactly.
# ============================================================

class CompetitiveEngineService:
    """Thin wrapper so api/service.py can use the engine as a class."""

    def __init__(self, db=None, tenant_id: str = "public"):
        self.db = db
        self.tenant_id = tenant_id

    def _db(self, db=None):
        return db if db is not None else self.db

    def _tenant(self, tenant_id=None):
        return tenant_id if tenant_id is not None else self.tenant_id

    # Dashboard
    def dashboard(self, db=None, tenant_id=None):
        return dashboard(self._db(db), tenant_id=self._tenant(tenant_id))

    def get_dashboard(self, db=None, tenant_id=None):
        return self.dashboard(db, tenant_id)

    # Competitors
    def list_competitors(self, db=None, q=None, industry=None, active=True, limit=100, offset=0, tenant_id=None, competitor_type=None):
        return list_competitors(self._db(db), q, industry, active, limit, offset, tenant_id=self._tenant(tenant_id), competitor_type=competitor_type)

    def get_competitor(self, db=None, competitor_id=None, tenant_id=None):
        return get_competitor(self._db(db), competitor_id, tenant_id=self._tenant(tenant_id))

    def create_competitor(self, db=None, data=None, actor="system", tenant_id=None):
        return create_competitor(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def update_competitor(self, db=None, obj=None, data=None, actor="system", tenant_id=None):
        return update_competitor(self._db(db), obj, data or {}, actor, tenant_id=self._tenant(tenant_id))

    def delete_competitor(self, db=None, obj=None, actor="system", tenant_id=None):
        return delete_competitor(self._db(db), obj, actor, tenant_id=self._tenant(tenant_id))

    # Products / Evidence / Observations
    def list_products(self, db=None, competitor_id=None, limit=100, offset=0, tenant_id=None):
        return list_products(self._db(db), competitor_id=competitor_id, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_product(self, db=None, data=None, actor="system", tenant_id=None):
        return create_product(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_evidence(self, db=None, limit=100, offset=0, tenant_id=None):
        return list_evidence(self._db(db), limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_evidence(self, db=None, data=None, actor="system", tenant_id=None):
        return create_evidence(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_observations(self, db=None, competitor_id=None, category=None, status=None, limit=100, offset=0, tenant_id=None):
        return list_observations(self._db(db), competitor_id, category, status, limit, offset, tenant_id=self._tenant(tenant_id))

    def get_observation(self, db=None, observation_id=None, tenant_id=None):
        return get_observation(self._db(db), observation_id, tenant_id=self._tenant(tenant_id))

    def create_observation(self, db=None, data=None, actor="system", tenant_id=None):
        return create_observation(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def update_observation_status(self, db=None, obj=None, status=None, assigned_to=None, actor="system", tenant_id=None):
        return update_observation_status(self._db(db), obj, status, assigned_to, actor, tenant_id=self._tenant(tenant_id))

    # Pricing
    def list_pricing(self, db=None, competitor_id=None, product_name=None, limit=100, offset=0, tenant_id=None):
        return list_pricing(self._db(db), competitor_id=competitor_id, product_name=product_name, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_pricing(self, db=None, data=None, actor="system", tenant_id=None):
        return create_pricing(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def pricing_history(self, db=None, competitor_id=None, product_name=None, tenant_id=None):
        return pricing_history(self._db(db), competitor_id, product_name, tenant_id=self._tenant(tenant_id))

    # Threats / Analyses
    def list_threats(self, db=None, item_type=None, status=None, competitor_id=None, limit=100, offset=0, tenant_id=None):
        return list_threats(self._db(db), item_type=item_type, status=status, competitor_id=competitor_id, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_threat(self, db=None, data=None, actor="system", tenant_id=None):
        return create_threat(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def get_threat(self, db=None, threat_id=None, tenant_id=None):
        return get_threat(self._db(db), threat_id, tenant_id=self._tenant(tenant_id))

    def list_analyses(self, db=None, framework=None, limit=100, offset=0, tenant_id=None):
        return list_analyses(self._db(db), framework=framework, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_analysis(self, db=None, data=None, actor="system", tenant_id=None):
        return create_analysis(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    # Benchmark / Monitoring / Customer / Battlecard / Report / Alert
    def benchmark(self, db=None, competitor_ids=None, tenant_id=None):
        return benchmark(self._db(db), competitor_ids or [], tenant_id=self._tenant(tenant_id))

    def list_benchmarks(self, db=None, limit=100, offset=0, tenant_id=None):
        return list_benchmarks(self._db(db), limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_benchmark(self, db=None, data=None, actor="system", tenant_id=None):
        return create_benchmark(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_monitoring_configs(self, db=None, competitor_id=None, limit=100, offset=0, tenant_id=None):
        return list_monitoring_configs(self._db(db), competitor_id=competitor_id, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_monitoring_config(self, db=None, data=None, actor="system", tenant_id=None):
        return create_monitoring_config(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_customer_insights(self, db=None, competitor_id=None, insight_type=None, limit=100, offset=0, tenant_id=None):
        return list_customer_insights(self._db(db), competitor_id=competitor_id, insight_type=insight_type, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_customer_insight(self, db=None, data=None, actor="system", tenant_id=None):
        return create_customer_insight(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_battlecards(self, db=None, competitor_id=None, card_type=None, limit=100, offset=0, tenant_id=None):
        return list_battlecards(self._db(db), competitor_id=competitor_id, card_type=card_type, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_battlecard(self, db=None, data=None, actor="system", tenant_id=None):
        return create_battlecard(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_competitive_reports(self, db=None, report_type=None, limit=100, offset=0, tenant_id=None):
        return list_competitive_reports(self._db(db), report_type=report_type, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_competitive_report(self, db=None, data=None, actor="system", tenant_id=None):
        return create_competitive_report(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def list_alerts(self, db=None, status=None, competitor_id=None, limit=100, offset=0, tenant_id=None):
        return list_alerts(self._db(db), status=status, competitor_id=competitor_id, limit=limit, offset=offset, tenant_id=self._tenant(tenant_id))

    def create_alert(self, db=None, data=None, actor="system", tenant_id=None):
        return create_alert(self._db(db), data or {}, actor, tenant_id=self._tenant(tenant_id))

    def update_alert_status(self, db=None, obj=None, status=None, actor="system", tenant_id=None):
        return update_alert_status(self._db(db), obj, status, actor, tenant_id=self._tenant(tenant_id))
