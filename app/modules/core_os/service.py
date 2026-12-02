# app/modules/core_os/service.py
# All business logic for Funding Radar lives here.
# Router never queries DB directly. Template never queries DB.

from sqlmodel import Session, select, or_, func
from app.modules.core_os.models import Funder

def get_funders(
    db: Session,
    q: str = "",
    type_filter: str = "",
    sector: str = "",
    county: str = "",
    max_rate: float = None,
    min_amount: float = None,
    limit: int = 200,
):
    """Filtered list for page + API. Sorted best-rated first."""
    stmt = select(Funder)

    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Funder.name.ilike(like),
                Funder.sector.ilike(like),
                Funder.type.ilike(like),
                Funder.county.ilike(like),
            )
        )

    if type_filter and type_filter != "All":
        stmt = stmt.where(Funder.type.ilike(f"%{type_filter}%"))

    if sector and sector != "All":
        stmt = stmt.where(
            or_(
                Funder.sector.ilike(f"%{sector}%"),
                Funder.sector == "All Sectors",
            )
        )

    if county and county != "All":
        stmt = stmt.where(
            or_(
                Funder.county.ilike(f"%{county}%"),
                Funder.county == "All Counties",
            )
        )

    if max_rate is not None:
        # Keep Equity / Grants (rate_min = None) — they have no interest
        stmt = stmt.where(
            or_(Funder.rate_min.is_(None), Funder.rate_min <= max_rate)
        )

    if min_amount is not None:
        stmt = stmt.where(Funder.max_amount >= min_amount)

    stmt = stmt.order_by(Funder.rating.desc(), Funder.name).limit(limit)
    return db.exec(stmt).all()

def get_funder_by_id(db: Session, funder_id: int):
    return db.get(Funder, int(funder_id))

def get_stats(db: Session):
    total = db.exec(select(func.count()).select_from(Funder)).first() or 0
    rows = db.exec(select(Funder.type, func.count()).group_by(Funder.type)).all()
    by_type = {t: c for t, c in rows if t}
    return {"total": total, "by_type": by_type}

def get_filter_options(db: Session):
    """For dropdowns in template."""
    types = db.exec(select(Funder.type).distinct().order_by(Funder.type)).all()
    return {
        "types": [t for t in types if t],
        "sectors": ["All Sectors", "Agriculture", "Technology", "Retail", "Manufacturing", "Youth-led Businesses", "Women-led Businesses"],
    }

def match_funders(
    db: Session,
    amount: float,
    sector: str = "All Sectors",
    need_type: str = "All",
    county: str = "All Counties",
):
    """
    Best matches for a user:
    1. Amount must be inside min_amount - max_amount
    2. Sector / Type / County must match (or be All)
    3. If no exact match, return 10 closest by max_amount
    """
    funders = get_funders(
        db, sector=sector, type_filter=need_type, county=county, limit=500
    )
    matched = [f for f in funders if f.min_amount <= amount <= f.max_amount]
    if matched:
        return matched
    return sorted(funders, key=lambda x: abs(x.max_amount - amount))[:10]

def cheapest_loans(db: Session, limit: int = 10):
    """Lowest rate loans only — excludes Equity / Grants."""
    stmt = (
        select(Funder)
        .where(Funder.rate_min.is_not(None))
        .where(Funder.rate_type == "indicative_range")
        .order_by(Funder.rate_min.asc())
        .limit(limit)
    )
    return db.exec(stmt).all()

def free_money(db: Session, limit: int = 50):
    """Grants + 0% government — no repayment, no equity."""
    stmt = (
        select(Funder)
        .where(
            or_(
                Funder.rate_type == "grant",
                Funder.rate_type == "government_fee",
            )
        )
        .order_by(Funder.rating.desc())
        .limit(limit)
    )
    return db.exec(stmt).all()
