"""
EvidLens Price Oracle - Calculators
Pure math. No DB writes, no HTTP, no router logic.
service.py calls these. live.py does NOT.
All prices are per-kg aware - never compare a 90kg bag to a 50kg bag.
"""
from datetime import date, timedelta
from statistics import median, quantiles
from sqlalchemy.orm import Session
from typing import Optional

from .models import Market, Commodity, PricePoint
from .units import norm_product, norm_county, detect_unit, price_per_kg
from .exceptions import InsufficientData

# get_latest_prices lives in service.py, NOT live.py (live.py writes DB)
try:
    from .service import get_latest_prices
except Exception:
    from .live import get_live_prices as get_latest_prices  # fallback

try:
    from .schemas import FairPriceResponse, LandedCostRequest, LandedCostResponse, ArbitrageOpportunity
except Exception:
    # Fallback if schemas.py is not yet created - calculators still work
    from dataclasses import dataclass
    @dataclass
    class FairPriceResponse:
        commodity_code: str; market: str | None; grade: str | None; date: date
        fair_low: float; fair_high: float; median: float; unit: str
        sample_size: int; confidence: float; recommendation: str
    @dataclass
    class LandedCostRequest:
        farmgate_price: float; distance_km: float = 0; transport_rate_per_km: float = 0
        cess_per_unit: float = 0; loading_cost: float = 0
        storage_days: float = 0; storage_cost_per_day: float = 0
        loss_pct: float = 2.0; finance_cost_pct: float = 0; unit: object = None
        qty: float = 1.0
    @dataclass
    class LandedCostResponse:
        landed_cost: float; breakdown: dict; unit: str
    @dataclass
    class ArbitrageOpportunity:
        commodity_code: str; buy_market: str; sell_market: str
        buy_price: float; sell_price: float; transport_estimate: float
        net_margin: float; margin_pct: float; unit: str

# ------------------------------------------------------------------
# 1. Fair Price - median + IQR band, per-kg
# ------------------------------------------------------------------
def calculate_fair_price(
    db: Session,
    commodity_code: str,
    market_code: str | None = None,
    county: str | None = None,
    grade_code: str | None = None,
    on_date: date | None = None,
) -> FairPriceResponse:
    p = norm_product(commodity_code)
    prices = get_latest_prices(
        db, commodity_code=p, market_code=market_code, county=county, days_back=10
    )
    # Filter by grade if requested (PricePoint.grade_code)
    if grade_code:
        prices = [x for x in prices if (getattr(x, "grade_code", None) or "A") == grade_code]
    if len(prices) < 3:
        raise InsufficientData("Not enough recent price points to calculate fair price")

    # ALWAYS use price_per_kg, not raw price - bags differ in kg
    values = sorted([x.price_per_kg or price_per_kg(x.price, x.unit_qty_kg) for x in prices])
    values = [v for v in values if v and v > 0]
    if len(values) < 3:
        raise InsufficientData("Not enough per-kg prices")
    med = median(values)
    try:
        q = quantiles(values, n=4)
        low_ppk, high_ppk = q[0], q[2]  # IQR
    except Exception:
        low_ppk, high_ppk = med * 0.92, med * 1.08

    # Convert back to the product's standard unit (e.g. 90kg bag)
    _, kg = detect_unit(p, prices[0].unit if prices else None)
    kg = kg or 1.0
    unit = prices[0].unit or "bag"

    # Outlier guard: drop prices > 2x or < 0.5x median before final band
    clean = [v for v in values if 0.5 * med <= v <= 2 * med]
    if len(clean) >= 3:
        med = median(clean)
        low_ppk, high_ppk = med * 0.92, med * 1.08

    confidence = min(1.0, len(prices) / 15)
    # Freshness penalty: if newest price is >3 days old, drop confidence
    newest = max((x.price_date for x in prices if x.price_date), default=None)
    if newest and (date.today() - newest).days > 3:
        confidence *= 0.7

    if confidence < 0.4:
        recommendation = "Low confidence - verify with local suppliers before committing"
    elif high_ppk - low_ppk > med * 0.25:
        recommendation = "Wide spread - market is volatile, negotiate hard, check quality"
    else:
        recommendation = "Price is within normal range"

    return FairPriceResponse(
        commodity_code=p,
        market=market_code,
        grade=grade_code,
        date=on_date or date.today(),
        fair_low=round(low_ppk * kg, 2),
        fair_high=round(high_ppk * kg, 2),
        median=round(med * kg, 2),
        unit=unit,
        sample_size=len(prices),
        confidence=round(confidence, 2),
        recommendation=recommendation,
    )

# ------------------------------------------------------------------
# 2. Landed Cost - farmgate + transport + cess + loading + storage + loss + finance
# ------------------------------------------------------------------
def calculate_landed_cost(req: LandedCostRequest) -> LandedCostResponse:
    qty = getattr(req, "qty", 1.0) or 1.0
    farmgate = req.farmgate_price * qty
    transport = req.distance_km * req.transport_rate_per_km * qty
    storage = req.storage_days * req.storage_cost_per_day * qty
    loss_amount = farmgate * (req.loss_pct / 100)
    finance = farmgate * (req.finance_cost_pct / 100)
    cess = req.cess_per_unit * qty
    loading = req.loading_cost * qty
    total = farmgate + transport + cess + loading + storage + loss_amount + finance
    breakdown = {
        "farmgate": round(farmgate, 2),
        "transport": round(transport, 2),
        "cess": round(cess, 2),
        "loading": round(loading, 2),
        "storage": round(storage, 2),
        "loss": round(loss_amount, 2),
        "finance": round(finance, 2),
    }
    unit = req.unit.value if hasattr(req.unit, "value") else str(req.unit or "bag")
    return LandedCostResponse(
        landed_cost=round(total, 2),
        breakdown=breakdown,
        unit=unit,
    )

def landed_cost_per_kg(farmgate_per_bag: float, qty_bags: float, distance_km: float,
                       rate_per_km: float, kg_per_bag: float = 90.0, **kwargs) -> dict:
    """Quick helper for service.py / router - returns per-bag + per-kg."""
    req = LandedCostRequest(
        farmgate_price=farmgate_per_bag, distance_km=distance_km,
        transport_rate_per_km=rate_per_km, qty=qty_bags, **kwargs,
    )
    res = calculate_landed_cost(req)
    per_bag = round(res.landed_cost / qty_bags, 2) if qty_bags else 0
    return {
        "landed_total": res.landed_cost,
        "landed_per_bag": per_bag,
        "landed_per_kg": round(per_bag / kg_per_bag, 2) if kg_per_bag else per_bag,
        "breakdown": res.breakdown,
    }

# ------------------------------------------------------------------
# 3. Arbitrage - cheapest county/market -> most expensive, net of transport
# ------------------------------------------------------------------
# County-to-county transport matrix (KES per 90kg bag, one-way).
# Expand with real rates later - this is better than flat 600 for all.
TRANSPORT_MATRIX: dict[tuple[str, str], float] = {
    ("Nyeri", "Nairobi"): 350, ("Nairobi", "Nyeri"): 350,
    ("Nakuru", "Nairobi"): 400, ("Nairobi", "Nakuru"): 400,
    ("Uasin Gishu", "Nairobi"): 600, ("Nairobi", "Uasin Gishu"): 600,
    ("Kitui", "Nairobi"): 500, ("Nairobi", "Kitui"): 500,
    ("Mombasa", "Nairobi"): 800, ("Nairobi", "Mombasa"): 800,
    ("Nyeri", "Nakuru"): 450, ("Nakuru", "Nyeri"): 450,
    ("Nyeri", "Mombasa"): 900, ("Mombasa", "Nyeri"): 900,
}
DEFAULT_TRANSPORT = 600.0

def _transport(buy: str, sell: str) -> float:
    return TRANSPORT_MATRIX.get((buy, sell), TRANSPORT_MATRIX.get((sell, buy), DEFAULT_TRANSPORT))

def find_arbitrage_opportunities(
    db: Session,
    commodity_code: str,
    min_margin_pct: float = 8.0,
) -> list[ArbitrageOpportunity]:
    p = norm_product(commodity_code)
    prices = get_latest_prices(db, p, days_back=5)
    if len(prices) < 4:
        return []

    # Group by county (not market_code - county is what buyer cares about)
    by_county: dict[str, list[float]] = {}
    names: dict[str, str] = {}
    for x in prices:
        c = x.county or (x.market.county if getattr(x, "market", None) else "Unknown")
        ppk = x.price_per_kg or price_per_kg(x.price, x.unit_qty_kg)
        if ppk:
            by_county.setdefault(c, []).append(ppk)
            names[c] = x.market_name or (x.market.name if getattr(x, "market", None) else c)

    opportunities = []
    counties = list(by_county.keys())
    _, kg = detect_unit(p, prices[0].unit if prices else None)
    kg = kg or 90.0
    unit = prices[0].unit or "bag"

    for i, buy in enumerate(counties):
        for sell in counties[i + 1:]:
            buy_ppk, sell_ppk = median(by_county[buy]), median(by_county[sell])
            # Try both directions - buy low, sell high
            for b, s, bp, sp in [(buy, sell, buy_ppk, sell_ppk), (sell, buy, sell_ppk, buy_ppk)]:
                if sp <= bp:
                    continue
                transport = _transport(b, s)
                buy_price = round(bp * kg, 2)
                sell_price = round(sp * kg, 2)
                net = sell_price - buy_price - transport
                pct = (net / buy_price) * 100 if buy_price else 0
                if pct >= min_margin_pct:
                    opportunities.append(ArbitrageOpportunity(
                        commodity_code=p,
                        buy_market=f"{names.get(b, b)} ({b})",
                        sell_market=f"{names.get(s, s)} ({s})",
                        buy_price=buy_price,
                        sell_price=sell_price,
                        transport_estimate=transport,
                        net_margin=round(net, 2),
                        margin_pct=round(pct, 1),
                        unit=unit,
                    ))
    # Dedupe (same pair, both directions already handled) + top 10
    seen = set()
    uniq = []
    for o in sorted(opportunities, key=lambda x: x.margin_pct, reverse=True):
        key = (o.buy_market, o.sell_market)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(o)
    return uniq[:10]

# ------------------------------------------------------------------
# 4. Extra pure calculators used by service.py
# ------------------------------------------------------------------
def price_trend(prices: list[PricePoint]) -> dict:
    """Simple trend: last 7d median vs prior 7d median."""
    if not prices:
        return {"trend_pct": 0.0, "direction": "STABLE"}
    today = date.today()
    recent = [x.price_per_kg or price_per_kg(x.price, x.unit_qty_kg) for x in prices if x.price_date and (today - x.price_date).days <= 7]
    older = [x.price_per_kg or price_per_kg(x.price, x.unit_qty_kg) for x in prices if x.price_date and 7 < (today - x.price_date).days <= 14]
    if not recent or not older:
        return {"trend_pct": 0.0, "direction": "STABLE"}
    m_r, m_o = median(recent), median(older)
    pct = round(((m_r - m_o) / m_o) * 100, 1) if m_o else 0.0
    return {
        "trend_pct": pct,
        "direction": "RISING" if pct > 3 else ("FALLING" if pct < -3 else "STABLE"),
        "recent_median_per_kg": round(m_r, 2),
        "older_median_per_kg": round(m_o, 2),
    }

def outlier_filter(values: list[float]) -> list[float]:
    """Drop values outside 0.5x - 2x median (bad crowd reports)."""
    if len(values) < 3:
        return values
    med = median(values)
    return [v for v in values if 0.5 * med <= v <= 2 * med]
