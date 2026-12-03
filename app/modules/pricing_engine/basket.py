"""
EvidLens Price Oracle - Basket
Food Basket Index: what a household / school actually pays per week.
Laspeyres-style: fixed weights x current price, per-kg aware.
Used by: dashboard, school feeding, county food security, tender benchmark.
"""
from datetime import date, timedelta
from sqlalchemy.orm import Session
from statistics import median
from typing import Optional

from .models import Commodity, PricePoint
from .units import norm_product, norm_county, detect_unit, price_per_kg, BASKET

# FIX: Do NOT import from .service at top level - circular import
# service.py imports basket.py, so basket importing service = crash
# Lazy loader instead - imports only when called
def get_latest_prices(db, commodity_code=None, market_code=None, county=None, days_back=10, **kwargs):
    """Lazy loader - avoids circular import with service.py"""
    try:
        from .live import get_live_prices as _fn
        return _fn(db, commodity_code=commodity_code, market_code=market_code, county=county, days_back=days_back, **kwargs)
    except Exception:
        pass
    try:
        from .service import get_latest_prices as _fn2
        return _fn2(db, commodity_code=commodity_code, market_code=market_code, county=county, days_back=days_back, **kwargs)
    except Exception:
        return []

# Example food basket definition (can be made configurable later)
# Weight = typical weekly kg per household for that item.
DEFAULT_BASKET = {
    "maize": 10.0,
    "beans": 3.0,
    "rice": 2.0,
    "cooking_oil": 1.0,
    "sugar": 1.0,
    "tomato": 2.0,
    "onion": 1.0,
    "potato": 3.0,
    "milk": 3.0,
    "egg": 1.0,
}
# Back-compat: BASKET in units.py is the canonical one, use it if present
BASKET_WEIGHTS = BASKET or DEFAULT_BASKET

def _latest_per_kg(db: Session, product: str, county: str, days: int = 14) -> float | None:
    """Latest median per-kg price for product in county (fallback: any county)."""
    rows = get_latest_prices(db, product, county=county, days_back=days)
    if not rows:
        rows = get_latest_prices(db, product, days_back=days)
    vals = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
    vals = [v for v in vals if v and v > 0]
    return round(median(vals), 2) if vals else None

def calculate_basket_index(
    db: Session,
    on_date: date | None = None,
    county: str = "Nyeri",
    basket: dict | None = None,
) -> dict:
    """
    Simple Laspeyres-style index.
    Returns current index value and MoM / YoY change when possible.
    Index = sum(price_per_kg * weekly_kg) = cost of one week's basket.
    """
    on_date = on_date or date.today()
    c = norm_county(county)
    weights = basket or BASKET_WEIGHTS
    total = 0.0
    components: dict[str, dict] = {}
    missing: list[str] = []

    for code, weight in weights.items():
        p = norm_product(code)
        ppk = _latest_per_kg(db, p, c)
        if ppk is None:
            missing.append(p)
            continue
        contribution = ppk * float(weight)
        total += contribution
        _, kg = detect_unit(p, None)
        components[p] = {
            "price_per_kg": ppk,
            "price_per_unit": round(ppk * (kg or 1.0), 2),
            "weight_kg": float(weight),
            "contribution": round(contribution, 2),
        }

    # MoM: compare to 30 days ago (same basket, old prices)
    mom_pct = None
    try:
        old_total = 0.0
        for code, weight in weights.items():
            p = norm_product(code)
            rows = db.query(PricePoint).filter(
                PricePoint.commodity_code == p,
                PricePoint.price_date >= on_date - timedelta(days=60),
                PricePoint.price_date < on_date - timedelta(days=30),
            ).all()
            vals = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
            vals = [v for v in vals if v and v > 0]
            if vals:
                old_total += median(vals) * float(weight)
        if old_total:
            mom_pct = round(((total - old_total) / old_total) * 100, 1)
    except Exception:
        mom_pct = None

    return {
        "date": on_date.isoformat() if hasattr(on_date, "isoformat") else str(on_date),
        "county": c,
        "index_value": round(total, 2),
        "weekly_basket_kes": round(total, 2),
        "monthly_estimate_kes": round(total * 4.33, 2),
        "mom_change_pct": mom_pct,
        "components": components,
        "missing": missing,
        "note": "EvidLens Food Basket Index (experimental) - cost of 1 week's basket",
    }

def basket_for_household(db: Session, county: str, household_size: int = 5) -> dict:
    """Scale basket by household size (base basket = 5 people)."""
    base = calculate_basket_index(db, county=county)
    factor = max(1, household_size) / 5.0
    return {
        **base,
        "household_size": household_size,
        "weekly_basket_kes": round(base["weekly_basket_kes"] * factor, 2),
        "monthly_estimate_kes": round(base["monthly_estimate_kes"] * factor, 2),
    }

def school_feeding_cost(db: Session, county: str, pupils: int = 500, days_per_week: int = 5) -> dict:
    """School feeding: maize + beans + oil per pupil per day (standard ration)."""
    # Per pupil per day: 0.15kg maize + 0.04kg beans + 0.01L oil
    ration = {"maize": 0.15, "beans": 0.04, "cooking_oil": 0.01}
    per_day = 0.0
    detail = {}
    for prod, kg in ration.items():
        ppk = _latest_per_kg(db, prod, county)
        if ppk:
            cost = ppk * kg
            per_day += cost
            detail[prod] = {"price_per_kg": ppk, "kg_per_pupil": kg, "cost": round(cost, 2)}
    return {
        "county": norm_county(county),
        "pupils": pupils,
        "cost_per_pupil_per_day": round(per_day, 2),
        "cost_per_day_total": round(per_day * pupils, 2),
        "cost_per_week_total": round(per_day * pupils * days_per_week, 2),
        "cost_per_month_total": round(per_day * pupils * 20, 2),
        "detail": detail,
    }
