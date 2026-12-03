"""
EvidLens Price Oracle - Suppliers
Supplier scorecard: on-time + quality + price vs market.
Buyer: "Who should I buy maize from in Nyeri?"
Answer: ranked list, not just one name.
"""
from sqlalchemy.orm import Session
from statistics import median
from typing import Optional

from .models import Supplier, PricePoint
from .units import norm_product, norm_county, price_per_kg

# FIX: Do NOT import from .service at top level - circular import
# service.py imports suppliers.py, so suppliers importing service = crash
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

def get_supplier_scorecard(db: Session, supplier_id: int) -> dict | None:
    supplier = db.query(Supplier).get(supplier_id)
    if not supplier:
        return None
    on_time = float(supplier.rating_on_time or 0)
    quality = float(supplier.rating_quality or 0)
    delta = float(supplier.avg_price_delta_pct or 0)
    # Weighted score: on-time 40%, quality 40%, price 20%
    # Price delta: 0% = 100, 10% above market = 0
    price_score = max(0, 100 - delta * 10)
    overall = round(on_time * 0.4 + quality * 0.4 + price_score * 0.2, 1)
    return {
        "id": supplier.id,
        "name": supplier.name,
        "county": supplier.county,
        "market": getattr(supplier, "market", "") or "",
        "phone": getattr(supplier, "phone", "") or "",
        "on_time_pct": on_time,
        "quality_score": quality,
        "avg_price_delta_pct": delta,
        "price_score": round(price_score, 1),
        "overall_score": overall,
        "is_verified": bool(getattr(supplier, "is_verified", False)),
        "recommendation": (
            "Preferred" if on_time >= 90 and delta <= 3
            else "Acceptable" if on_time >= 75
            else "Review - check references before large order"
        ),
    }

def rank_suppliers(db: Session, county: str, product: str | None = None, limit: int = 10) -> list[dict]:
    """Rank suppliers in a county by overall score, best first."""
    c = norm_county(county)
    q = db.query(Supplier).filter(Supplier.county == c)
    # If supplier has product field, filter it; otherwise ignore
    try:
        if product:
            q = q.filter(Supplier.product == norm_product(product))
    except Exception:
        pass
    suppliers = q.all()
    scored = []
    for s in suppliers:
        card = get_supplier_scorecard(db, s.id)
        if card:
            scored.append(card)
    return sorted(scored, key=lambda x: x["overall_score"], reverse=True)[:limit]

def best_supplier(db: Session, county: str, product: str | None = None) -> dict | None:
    ranked = rank_suppliers(db, county, product, limit=1)
    return ranked[0] if ranked else None

def supplier_vs_market(db: Session, supplier_id: int, product: str, county: str) -> dict:
    """Is this supplier cheaper or pricier than market median?"""
    supplier = db.query(Supplier).get(supplier_id)
    if not supplier:
        return {"error": "Supplier not found"}
    rows = get_latest_prices(db, product, county=county, days_back=14)
    if not rows:
        return {"supplier": supplier.name, "market_median": None, "note": "No market price to compare"}
    vals = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
    vals = [v for v in vals if v and v > 0]
    market_ppk = median(vals) if vals else None
    # Supplier price: use avg_price_delta_pct if no explicit price stored
    delta = float(supplier.avg_price_delta_pct or 0)
    supplier_ppk = round(market_ppk * (1 + delta / 100), 2) if market_ppk else None
    return {
        "supplier": supplier.name,
        "county": county,
        "product": norm_product(product),
        "market_median_per_kg": market_ppk,
        "supplier_estimate_per_kg": supplier_ppk,
        "delta_pct": delta,
        "verdict": (
            "CHEAPER than market" if delta < -2 else
            "AT market price" if abs(delta) <= 2 else
            "PRICIER than market - negotiate or compare"
        ),
    }

def register_supplier(db: Session, name: str, county: str, market: str = "",
                      phone: str = "", product: str | None = None) -> Supplier:
    """Register a new supplier. Score starts at neutral 75/75 until reviews come in."""
    s = Supplier(
        name=name.strip(), county=norm_county(county), market=market.strip(),
        phone=phone.strip(), rating_on_time=75.0, rating_quality=75.0,
        avg_price_delta_pct=0.0, is_verified=False,
    )
    try:
        if product:
            s.product = norm_product(product)
    except Exception:
        pass
    db.add(s)
    db.commit()
    db.refresh(s)
    return s

def record_supplier_review(db: Session, supplier_id: int, on_time: float, quality: float, price_delta_pct: float) -> dict | None:
    """Update supplier score from one delivery review. Weighted moving average."""
    s = db.query(Supplier).get(supplier_id)
    if not s:
        return None
    # 80% old, 20% new - prevents one bad review from killing a good supplier
    s.rating_on_time = round(float(s.rating_on_time or 75) * 0.8 + float(on_time) * 0.2, 1)
    s.rating_quality = round(float(s.rating_quality or 75) * 0.8 + float(quality) * 0.2, 1)
    s.avg_price_delta_pct = round(float(s.avg_price_delta_pct or 0) * 0.8 + float(price_delta_pct) * 0.2, 1)
    db.commit()
    return get_supplier_scorecard(db, supplier_id)
