"""Database-backed County Mapper business services."""
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import ProgrammingError
from fastapi import HTTPException
from .models import County, Dataset, Indicator, BusinessLocation, RiskAssessment, GeoFeature
from .constants import KENYA_COUNTIES
from .analytics import risk_score

def _safe_count(db: Session, model):
    """Return COUNT(*) or 0 if the table doesn't exist yet."""
    try:
        return db.scalar(select(func.count(model.id))) or 0
    except ProgrammingError:
        db.rollback()
        return 0

def seed_counties(db: Session):
    existing = set(db.scalars(select(County.name)).all())
    for idx, name in enumerate(KENYA_COUNTIES, 1):
        if name not in existing:
            db.add(County(code=f"KE-{idx:02d}", name=name))
    db.commit()

def list_counties(db):
    try:
        return db.scalars(select(County).order_by(County.name)).all()
    except ProgrammingError:
        db.rollback()
        return []

def get_county(db, name):
    county = db.scalar(select(County).where(func.lower(County.name) == name.lower()))
    if not county:
        raise HTTPException(404, "County not found.")
    return county

def county_summary(db, county_name):
    county = get_county(db, county_name)
    indicators = db.execute(select(Indicator.indicator, func.avg(Indicator.value), func.count(Indicator.id))
        .join(Dataset, Dataset.id == Indicator.dataset_id)
        .where(Indicator.county_id == county.id, Dataset.status == "active")
        .group_by(Indicator.indicator)).all()
    return {"county": county, "indicators": [{"indicator": r[0], "value": float(r[1]) if r[1] is not None else None, "observations": r[2]} for r in indicators]}

def create_dataset(db, payload, user=None):
    ds = Dataset(**payload, created_by=str(getattr(user, "id", "")) or None,
               workspace_id=str(getattr(user, "workspace_id", "")) or None)
    db.add(ds); db.commit(); db.refresh(ds); return ds

def add_risk(db, payload, user=None):
    score = risk_score(payload["likelihood"], payload["impact"])
    obj = RiskAssessment(**payload, score=score,
        workspace_id=str(getattr(user, "workspace_id", "")) or None)
    db.add(obj); db.commit(); db.refresh(obj); return obj

def get_dashboard(db):
    # FIXED: never 500 if cm_counties / cm_datasets etc. don't exist yet
    try:
        recent = db.scalars(select(Dataset).order_by(Dataset.created_at.desc()).limit(5)).all()
    except ProgrammingError:
        db.rollback()
        recent = []

    return {
        "county_count": _safe_count(db, County),
        "dataset_count": _safe_count(db, Dataset),
        "indicator_count": _safe_count(db, Indicator),
        "business_count": _safe_count(db, BusinessLocation),
        "recent_datasets": recent,
    }

def indicator_rows(db, indicator, counties=None, category=None):
    stmt = select(Indicator, County.name, Dataset.name, Dataset.source_name).join(County, Indicator.county_id == County.id, isouter=True).join(Dataset)
    stmt = stmt.where(Indicator.indicator == indicator, Dataset.status == "active")
    if counties:
        stmt = stmt.where(County.name.in_(counties))
    if category:
        stmt = stmt.where(Indicator.category == category)
    return [{"county": c or i.geography_name or "Unspecified", "value": i.value, "unit": i.unit,
             "source": i.source or source, "dataset": dataset, "period": i.reference_period} for i, c, dataset, source in db.execute(stmt).all()]

def business_rows(db, county=None):
    stmt = select(BusinessLocation)
    if county:
        stmt = stmt.where(func.lower(BusinessLocation.county_name) == county.lower())
    return db.scalars(stmt.order_by(BusinessLocation.county_name, BusinessLocation.name)).all()
