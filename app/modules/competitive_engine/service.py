"""Business logic for EvidLens Competitive Engine."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from . import models
from .constants import THREAT_TYPES

# ============================================================
# AUDIT
# ============================================================

def audit(db: Session, action: str, entity_type: str, entity_id=None, actor=None, details=None, tenant_id: str | None = None):
    event = models.AuditEvent(actor=actor, action=action, entity_type=entity_type, entity_id=entity_id, details=details or {}, tenant_id=tenant_id)
    db.add(event)
    db.flush()  # FIX: audit rows are flushed immediately, never lost on later rollback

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
# EVIDENCE COUNTS + HONEST THREAT
# Old benchmark() equated "rows typed" with "threat".
# Threat must come from real, open ThreatOpportunity rows with
# priority high/critical - NOT from product/observation counts.
# No evidence = insufficient_evidence, never High/Medium/Low.
# ============================================================

def evidence_counts_for(db: Session, competitor_id: int, tenant_id: str | None = None):
    def _count(model, col):
        stmt = select(func.count()).select_from(model).where(col == competitor_id)
        stmt = _tenant_filter(stmt, model, tenant_id)
        return db.scalar(stmt) or 0
    prices = _count(models.PricingObservation, models.PricingObservation.competitor_id)
    products = _count(models.CompetitorProduct, models.CompetitorProduct.competitor_id)
    observations = _count(models.IntelligenceObservation, models.IntelligenceObservation.competitor_id)
    threats = _count(models.ThreatOpportunity, models.ThreatOpportunity.competitor_id)
    linked = db.scalars(select(models.IntelligenceObservation.source_id).where(
        models.IntelligenceObservation.competitor_id == competitor_id,
        models.IntelligenceObservation.source_id.is_not(None))).all()
    total = prices + products + observations + threats
    return {"prices": prices, "products": products, "observations": observations,
            "threats_opportunities": threats, "evidence_sources": len(set(linked)), "total": total}

def threat_level_from_evidence(db: Session, competitor_id: int, counts: dict, tenant_id: str | None = None):
    """Only open ThreatOpportunity rows can make a competitor High threat."""
    if counts["total"] == 0:
        return "insufficient_evidence"
    stmt = select(models.ThreatOpportunity).where(
        models.ThreatOpportunity.competitor_id == competitor_id,
        models.ThreatOpportunity.item_type == "threat",
        models.ThreatOpportunity.status != "closed")
    stmt = _tenant_filter(stmt, models.ThreatOpportunity, tenant_id)
    open_threats = list(db.scalars(stmt))
    if any((t.priority or "").lower() in ("high", "critical") for t in open_threats):
        return "high"
    if open_threats:
        return "medium"
    return "low"

def _evidence_label(counts: dict) -> str:
    total = counts["total"]
    if total >= 10:
        return "Well evidenced"
    if total >= 4:
        return "Partially evidenced"
    if total >= 1:
        return "Thin evidence"
    return "No evidence yet"

# ============================================================
# COMPETITORS
# ============================================================

def get_competitor(db: Session, competitor_id: int, tenant_id: str | None = None):
    obj = db.get(models.Competitor, competitor_id)
    if obj is None:
        return None
    if tenant_id is not None and getattr(obj, "tenant_id", None) not in (None, tenant_id):
        return None
    return obj

def create_competitor(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)
    obj = models.Competitor(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "competitor", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def update_competitor(db: Session, obj, payload: dict, actor=None, tenant_id: str | None = None):
    for key in ("id", "tenant_id", "created_at"):
        payload.pop(key, None)
    for key, value in payload.items():
        if hasattr(obj, key):
            setattr(obj, key, value)
    audit(db, "updated", "competitor", obj.id, actor, {"fields": list(payload.keys())}, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def delete_competitor(db: Session, obj, actor=None, tenant_id: str | None = None):
    competitor_id = obj.id
    db.delete(obj)
    audit(db, "deleted", "competitor", competitor_id, actor, tenant_id=tenant_id)
    db.commit()
    return True

def list_competitors(db: Session, q=None, industry=None, active=True, limit=100, offset=0, tenant_id: str | None = None, competitor_type: str | None = None):
    stmt = select(models.Competitor)
    stmt = _tenant_filter(stmt, models.Competitor, tenant_id)
    if active is not None:
        stmt = stmt.where(models.Competitor.is_active.is_(active))
    if q:
        stmt = stmt.where(models.Competitor.name.ilike(f"%{q}%"))
    if industry:
        stmt = stmt.where(models.Competitor.industry.ilike(f"%{industry}%"))
    if competitor_type:
        stmt = stmt.where(models.Competitor.competitor_type == competitor_type)
    stmt = stmt.order_by(models.Competitor.name).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def competitor_profile(db: Session, competitor_id: int, tenant_id: str | None = None):
    """§2 - The hub the screenshot page was missing. Everything about ONE competitor."""
    c = get_competitor(db, competitor_id, tenant_id)
    if not c:
        return None
    counts = evidence_counts_for(db, competitor_id, tenant_id)
    products = list(db.scalars(select(models.CompetitorProduct).where(models.CompetitorProduct.competitor_id == competitor_id)))
    prices = list(db.scalars(select(models.PricingObservation).where(models.PricingObservation.competitor_id == competitor_id).order_by(models.PricingObservation.observed_at.desc()).limit(50)))
    observations = list(db.scalars(select(models.IntelligenceObservation).where(models.IntelligenceObservation.competitor_id == competitor_id).order_by(models.IntelligenceObservation.detected_at.desc()).limit(50)))
    threats = list(db.scalars(select(models.ThreatOpportunity).where(models.ThreatOpportunity.competitor_id == competitor_id).order_by(models.ThreatOpportunity.created_at.desc()).limit(50)))
    last_updated = max([c.updated_at] + [p.updated_at for p in products if getattr(p, "updated_at", None)] + [o.created_at for o in observations if getattr(o, "created_at", None)] + [p.created_at for p in prices if getattr(p, "created_at", None)], default=c.updated_at)
    return {"id": c.id, "name": c.name, "website": c.website, "competitor_type": c.competitor_type,
            "industry": c.industry, "subsector": c.subsector, "headquarters": c.headquarters,
            "country": c.country, "counties": c.counties or [], "year_established": c.year_established,
            "ownership": c.ownership, "parent_company": c.parent_company, "description": c.description,
            "target_segments": c.target_segments or [], "business_model": c.business_model,
            "profile_data": c.profile_data or {}, "is_active": c.is_active,
            "last_reviewed_at": c.last_reviewed_at.isoformat() if c.last_reviewed_at else None,
            "last_updated": last_updated.isoformat() if last_updated else None,
            "evidence_counts": counts, "threat_level": threat_level_from_evidence(db, competitor_id, counts, tenant_id),
            "evidence_label": _evidence_label(counts), "has_sufficient_evidence": counts["total"] > 0,
            "products": products, "prices": prices, "observations": observations, "threats_opportunities": threats}

# ============================================================
# PRODUCTS
# ============================================================

def create_product(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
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

def list_products(db: Session, competitor_id: int | None = None, limit=100, offset=0, tenant_id: str | None = None):
    stmt = select(models.CompetitorProduct)
    stmt = _tenant_filter(stmt, models.CompetitorProduct, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.CompetitorProduct.competitor_id == competitor_id)
    stmt = stmt.order_by(models.CompetitorProduct.name).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# EVIDENCE
# ============================================================

def create_evidence(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
    # FIX: Frontend sends source/reference/publication_date/verified - map them.
    data = dict(payload)
    data.pop("id", None)
    mapped = {"title": data.get("title") or data.get("source") or data.get("name") or "Untitled source",
              "url": data.get("url") or data.get("reference") or data.get("source_url"),
              "publisher": data.get("publisher"),
              "source_type": data.get("source_type") or data.get("type") or data.get("category") or "public_web",
              "published_at": data.get("published_at") or data.get("publication_date") or data.get("date"),
              "verification_status": data.get("verification_status") or ("verified" if data.get("verified") else "unverified"),
              "excerpt": data.get("excerpt") or data.get("description") or data.get("content"),
              "notes": data.get("notes")}
    if tenant_id is not None:
        mapped["tenant_id"] = tenant_id
    if user_id is not None:
        mapped["user_id"] = user_id
    obj = models.EvidenceSource(**mapped)
    db.add(obj)
    db.flush()
    audit(db, "created", "evidence", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_evidence(db: Session, limit=100, offset=0, tenant_id: str | None = None):
    stmt = select(models.EvidenceSource)
    stmt = _tenant_filter(stmt, models.EvidenceSource, tenant_id)
    stmt = stmt.order_by(models.EvidenceSource.created_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# INTELLIGENCE OBSERVATIONS
# ============================================================

def create_observation(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
    competitor_id = payload.get("competitor_id")
    source_id = payload.get("source_id")
    if competitor_id and not db.get(models.Competitor, competitor_id):
        raise ValueError("Competitor does not exist.")
    if source_id and not db.get(models.EvidenceSource, source_id):
        raise ValueError("Evidence source does not exist.")
    data = dict(payload)
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)
    obj = models.IntelligenceObservation(**data, created_by=actor)
    db.add(obj)
    db.flush()
    audit(db, "created", "observation", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def get_observation(db: Session, observation_id: int, tenant_id: str | None = None):
    obj = db.get(models.IntelligenceObservation, observation_id)
    if obj is None:
        return None
    if tenant_id is not None and getattr(obj, "tenant_id", None) not in (None, tenant_id):
        return None
    return obj

def update_observation_status(db: Session, obj, status: str, assigned_to: str | None = None, actor=None, tenant_id: str | None = None):
    obj.status = status
    if assigned_to is not None:
        obj.assigned_to = assigned_to
    audit(db, "status_updated", "observation", obj.id, actor, {"status": status}, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_observations(db: Session, competitor_id=None, category=None, status=None, limit=100, offset=0, tenant_id: str | None = None):
    stmt = select(models.IntelligenceObservation)
    stmt = _tenant_filter(stmt, models.IntelligenceObservation, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.IntelligenceObservation.competitor_id == competitor_id)
    if category:
        stmt = stmt.where(models.IntelligenceObservation.category == category)
    if status:
        stmt = stmt.where(models.IntelligenceObservation.status == status)
    stmt = stmt.order_by(models.IntelligenceObservation.detected_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

# ============================================================
# PRICING INTELLIGENCE
# ============================================================

def create_pricing(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
    if not db.get(models.Competitor, payload["competitor_id"]):
        raise ValueError("Competitor does not exist.")
    data = dict(payload)
    data.pop("id", None)
    # FIX: Frontend sends county/country - model has only geography.
    county = data.pop("county", None)
    country = data.pop("country", None)
    geography = data.pop("geography", None)
    if not geography and (county or country):
        geography = ", ".join([x for x in [county, country] if x])
    data["geography"] = geography
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)
    obj = models.PricingObservation(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "pricing_observation", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_pricing(db: Session, competitor_id: int | None = None, product_name: str | None = None, limit=100, offset=0, tenant_id: str | None = None):
    stmt = select(models.PricingObservation)
    stmt = _tenant_filter(stmt, models.PricingObservation, tenant_id)
    if competitor_id:
        stmt = stmt.where(models.PricingObservation.competitor_id == competitor_id)
    if product_name:
        stmt = stmt.where(models.PricingObservation.product_name.ilike(f"%{product_name}%"))
    stmt = stmt.order_by(models.PricingObservation.observed_at.desc()).offset(offset).limit(min(limit, 500))
    return list(db.scalars(stmt))

def pricing_history(db: Session, competitor_id: int, product_name: str, tenant_id: str | None = None):
    stmt = select(models.PricingObservation).where(
        models.PricingObservation.competitor_id == competitor_id,
        models.PricingObservation.product_name.ilike(product_name)).order_by(models.PricingObservation.observed_at.asc())
    stmt = _tenant_filter(stmt, models.PricingObservation, tenant_id)
    rows = list(db.scalars(stmt))
    result = []
    previous = None
    for row in rows:
        change_pct = None
        if previous not in (None, 0):
            change_pct = round(((row.price - previous) / previous) * 100, 2)
        result.append({"id": row.id, "date": row.observed_at.isoformat() if row.observed_at else None,
                       "price": row.price, "currency": row.currency, "pack_size": row.pack_size,
                       "geography": row.geography, "change_pct": change_pct, "change_percent": change_pct, "source_id": row.source_id})
        previous = row.price
    return result

# ============================================================
# THREATS AND OPPORTUNITIES
# ============================================================

def create_threat(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
    data = dict(payload)
    # FIX: Frontend sends type - map to item_type
    data["item_type"] = data.get("item_type") or data.get("type")
    data.pop("type", None)
    if data.get("item_type") not in THREAT_TYPES:
        raise ValueError("item_type must be threat or opportunity.")
    data.pop("id", None)
    if tenant_id is not None:
        data.setdefault("tenant_id", tenant_id)
    if user_id is not None:
        data.setdefault("user_id", user_id)
    obj = models.ThreatOpportunity(**data)
    db.add(obj)
    db.flush()
    audit(db, "created", "threat_opportunity", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_threats(db: Session, item_type: str | None = None, status: str | None = None, competitor_id: int | None = None, limit=100, offset=0, tenant_id: str | None = None):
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

def create_analysis(db: Session, payload: dict, actor=None, tenant_id: str | None = None, user_id: int | None = None):
    data = dict(payload)
    # FIX: Frontend sends title/content - map to subject_name/findings
    mapped = {"framework": data.get("framework"), "subject_type": data.get("subject_type") or "organisation",
              "subject_name": data.get("subject_name") or data.get("title") or data.get("framework") or "Untitled",
              "findings": data.get("findings") or {"content": data.get("content") or ""},
              "interpretation": data.get("interpretation"), "implications": data.get("implications"),
              "recommendations": data.get("recommendations") or [], "confidence": data.get("confidence") or "medium",
              "methodology_notes": data.get("methodology_notes")}
    data.pop("id", None)
    if tenant_id is not None:
        mapped["tenant_id"] = tenant_id
    if user_id is not None:
        mapped["user_id"] = user_id
    obj = models.StrategicAnalysis(**mapped, created_by=actor)
    db.add(obj)
    db.flush()
    audit(db, "created", "strategic_analysis", obj.id, actor, tenant_id=tenant_id)
    _commit(db, obj)
    return obj

def list_analyses(db: Session, framework: str | None = None, limit=100, offset=0, tenant_id: str | None = None):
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
    since = now - timedelta(days=30)

    def _count(stmt):
        return db.scalar(stmt) or 0

    def _t(model):
        return [model.tenant_id == tenant_id] if tenant_id else []

    competitors = _count(select(func.count(models.Competitor.id)).where(models.Competitor.is_active.is_(True), *_t(models.Competitor)))
    developments = _count(select(func.count(models.IntelligenceObservation.id)).where(models.IntelligenceObservation.detected_at >= since, *_t(models.IntelligenceObservation)))
    alerts = _count(select(func.count(models.IntelligenceObservation.id)).where(models.IntelligenceObservation.status == "new", *_t(models.IntelligenceObservation)))
    threats = _count(select(func.count(models.ThreatOpportunity.id)).where(models.ThreatOpportunity.item_type == "threat", models.ThreatOpportunity.status != "closed", *_t(models.ThreatOpportunity)))
    opportunities = _count(select(func.count(models.ThreatOpportunity.id)).where(models.ThreatOpportunity.item_type == "opportunity", models.ThreatOpportunity.status != "closed", *_t(models.ThreatOpportunity)))
    pricing = _count(select(func.count(models.PricingObservation.id)).where(*_t(models.PricingObservation)))
    comp_list = list_competitors(db, limit=500, tenant_id=tenant_id)
    with_evidence = 0
    high_threat = 0
    for c in comp_list:
        counts = evidence_counts_for(db, c.id, tenant_id)
        if counts["total"] > 0:
            with_evidence += 1
        if threat_level_from_evidence(db, c.id, counts, tenant_id) == "high":
            high_threat += 1
    return {"competitors_tracked": competitors, "competitors_with_evidence": with_evidence,
            "competitors_without_evidence": competitors - with_evidence, "high_threat_count": high_threat,
            "avg_rating": None, "developments_last_30_days": developments, "new_alerts": alerts,
            "threats_open": threats, "opportunities_open": opportunities, "pricing_observations": pricing,
            "as_of": now.isoformat(), "note": "Counts reflect records stored in EvidLens. They are not estimates of the external market."}

# ============================================================
# COMPETITIVE BENCHMARKING - FIXED
# Was: threat = evidence volume. Now: threat = open high/critical
# ThreatOpportunity rows only. Evidence volume = evidence_label only.
# ============================================================

def benchmark(db: Session, competitor_ids: list[int], tenant_id: str | None = None):
    competitors = list(db.scalars(select(models.Competitor).where(
        models.Competitor.id.in_(competitor_ids), *([models.Competitor.tenant_id == tenant_id] if tenant_id else []))))
    rows = []
    for competitor in competitors:
        counts = evidence_counts_for(db, competitor.id, tenant_id)
        profile = competitor.profile_data or {}
        recorded_rating = profile.get("rating") or profile.get("avg_rating")
        threat = threat_level_from_evidence(db, competitor.id, counts, tenant_id)
        rows.append({"competitor_id": competitor.id, "name": competitor.name, "industry": competitor.industry,
                     "subsector": competitor.subsector, "country": competitor.country,
                     "counties_recorded": len(competitor.counties or []),
                     "products_recorded": counts["products"], "observations_recorded": counts["observations"],
                     "pricing_observations_recorded": counts["prices"], "evidence_counts": counts,
                     "evidence_label": _evidence_label(counts), "threat_level": threat, "is_high_threat": threat == "high",
                     "rating": recorded_rating, "rating_display": recorded_rating if recorded_rating is not None else "Not recorded",
                     "avg_rating": recorded_rating, "revenue": profile.get("revenue"), "market_share": profile.get("market_share"),
                     "data_note": "Threat is derived from open high/critical ThreatOpportunity records. Evidence label is derived from stored counts. Null means not recorded; it does not mean zero."})
    return rows

# ============================================================
# CompetitiveEngineService - wraps functions above
# ============================================================

class CompetitiveEngineService:
    def __init__(self, db: Session | None = None, tenant_id: str | None = None):
        self.db = db
        self.tenant_id = tenant_id

    def _db(self, db: Session | None = None):
        resolved = db if db is not None else self.db
        if resolved is None:
            raise ValueError("CompetitiveEngineService requires a db Session.")
        return resolved

    def get_dashboard(self, db: Session | None = None, tenant_id: str | None = None):
        return dashboard(self._db(db), tenant_id=tenant_id if tenant_id is not None else self.tenant_id)

    def analyze(self, db: Session | None = None, tenant_id: str | None = None, **kwargs):
        return self.get_dashboard(db=db, tenant_id=tenant_id)

    def get_insights(self, db: Session | None = None, tenant_id: str | None = None, **kwargs):
        return self.get_dashboard(db=db, tenant_id=tenant_id)

    def get_competitor(self, db: Session | None = None, competitor_id: int | None = None, tenant_id: str | None = None, **kwargs):
        return get_competitor(self._db(db), competitor_id, tenant_id=tenant_id if tenant_id is not None else self.tenant_id)

    def get_competitors(self, db: Session | None = None, q=None, industry=None, active=True, limit=100, offset=0, tenant_id: str | None = None, competitor_type: str | None = None, **kwargs):
        return list_competitors(self._db(db), q=q, industry=industry, active=active, limit=limit, offset=offset, tenant_id=tenant_id if tenant_id is not None else self.tenant_id, competitor_type=competitor_type)

    def list_competitors(self, db: Session | None = None, **kwargs):
        return self.get_competitors(db=db, **kwargs)

    def create_competitor(self, db: Session | None = None, payload: dict | None = None, actor=None, tenant_id: str | None = None, user_id: int | None = None, **kwargs):
        return create_competitor(self._db(db), payload or kwargs, actor=actor, tenant_id=tenant_id if tenant_id is not None else self.tenant_id, user_id=user_id)

    def benchmark(self, db: Session | None = None, competitor_ids: list[int] | None = None, tenant_id: str | None = None, **kwargs):
        return benchmark(self._db(db), competitor_ids or kwargs.get("ids") or [], tenant_id=tenant_id if tenant_id is not None else self.tenant_id)

    def compare(self, db: Session | None = None, competitor_ids: list[int] | None = None, tenant_id: str | None = None, **kwargs):
        return self.benchmark(db=db, competitor_ids=competitor_ids, tenant_id=tenant_id, **kwargs)

    def competitor_profile(self, db: Session | None = None, competitor_id: int | None = None, tenant_id: str | None = None, **kwargs):
        return competitor_profile(self._db(db), competitor_id, tenant_id=tenant_id if tenant_id is not None else self.tenant_id)

CompetitiveService = CompetitiveEngineService
CompetitiveEngine = CompetitiveEngineService
__all__ = ["CompetitiveEngineService", "CompetitiveService", "CompetitiveEngine"]
