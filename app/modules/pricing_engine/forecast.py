"""
EvidLens Price Oracle - Forecast
Explainable baseline forecast: linear trend + seasonality + volatility band.
NOT Prophet / ML black box - buyer must understand why price is predicted to move.
service.py calls forecast() here. Router never calls this directly.
"""
from datetime import date, timedelta
from typing import List, Optional
from pydantic import BaseModel
from sqlalchemy.orm import Session
from statistics import mean, median, stdev

# FIX: Do NOT import from .service at top level - circular import
# service.py imports forecast.py, so forecast importing service = crash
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

from .units import norm_product, norm_county, detect_unit, price_per_kg, SEASONALITY
from .exceptions import InsufficientData

class ForecastPoint(BaseModel):
    date: date
    predicted: float
    low: float
    high: float
    confidence: float

# ------------------------------------------------------------------
# Core: linear trend on per-kg prices (last 90 days)
# ------------------------------------------------------------------
def _linear_trend(ppks: list[float]) -> tuple[float, float]:
    """Returns (slope_per_day, last_value). Slope on index, converted to per-day."""
    n = len(ppks)
    if n < 2:
        return 0.0, ppks[-1] if ppks else 0.0
    xs = list(range(n))
    mx, my = sum(xs) / n, sum(ppks) / n
    denom = sum((x - mx) ** 2 for x in xs) or 1
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ppks)) / denom
    return slope, ppks[-1]

def simple_seasonal_forecast(
    db: Session,
    commodity_code: str,
    days_ahead: int = 30,
    county: str | None = None,
) -> List[ForecastPoint]:
    """
    Very simple baseline forecast.
    Replace later with proper model (Prophet / custom seasonal + weather).
    """
    p = norm_product(commodity_code)
    prices = get_latest_prices(db, p, county=county, days_back=90)
    if len(prices) < 10:
        return []

    # Sort oldest -> newest, use per-kg (bags differ in kg)
    prices = sorted([x for x in prices if x.price_date], key=lambda x: x.price_date)
    ppks = [x.price_per_kg or price_per_kg(x.price, x.unit_qty_kg) for x in prices]
    ppks = [v for v in ppks if v and v > 0]
    if len(ppks) < 10:
        return []

    # Dedupe to daily median (multiple reports per day skew trend)
    by_day: dict[date, list[float]] = {}
    for x, v in zip(prices, ppks):
        by_day.setdefault(x.price_date, []).append(v)
    daily = [median(v) for _, v in sorted(by_day.items())]

    slope, last = _linear_trend(daily)
    # Cap slope: never predict > 2% per day move (prevents runaway forecast)
    slope = max(-last * 0.02, min(last * 0.02, slope))

    # Volatility = std dev of daily changes
    try:
        vol = stdev(daily) if len(daily) > 5 else (max(daily) - min(daily)) * 0.25
    except Exception:
        vol = (max(daily) - min(daily)) * 0.25
    vol = max(vol, last * 0.02)

    # Seasonality: if forecast lands in cheap/expensive month, adjust
    _, kg = detect_unit(p, prices[0].unit if prices else None)
    kg = kg or 90.0
    season = SEASONALITY.get(p)
    results: list[ForecastPoint] = []
    for i in range(1, days_ahead + 1):
        fdate = date.today() + timedelta(days=i)
        predicted_ppk = last + slope * i
        # Seasonal nudge: cheap month -5%, expensive month +5%
        if season:
            cheap_m, exp_m, _ = season
            if fdate.month == cheap_m:
                predicted_ppk *= 0.95
            elif fdate.month == exp_m:
                predicted_ppk *= 1.05
        predicted_ppk = max(predicted_ppk, last * 0.5)
        band = vol * (0.5 + 0.02 * i)
        # Confidence decays with horizon + low sample
        conf = max(0.35, 0.85 - (i / max(days_ahead, 1)) * 0.5)
        if len(daily) < 20:
            conf *= 0.8
        results.append(ForecastPoint(
            date=fdate,
            predicted=round(predicted_ppk * kg, 2),
            low=round(max((predicted_ppk - band) * kg, 0), 2),
            high=round((predicted_ppk + band) * kg, 2),
            confidence=round(conf, 2),
        ))
    return results

# ------------------------------------------------------------------
# Wrapper used by service.py / router.py - returns dict, not just list
# ------------------------------------------------------------------
def forecast(db: Session, product: str, county: str, weeks: int = 4) -> dict:
    p = norm_product(product)
    pts = simple_seasonal_forecast(db, p, days_ahead=weeks * 7, county=county)
    if not pts:
        raise InsufficientData(f"Not enough history for {p} forecast - need 10+ price points")
    # Weekly summary: pick every 7th day
    weekly = [pts[i] for i in range(6, len(pts), 7)]
    first, last_pt = pts[0], pts[-1]
    change_pct = round(((last_pt.predicted - first.predicted) / first.predicted) * 100, 1) if first.predicted else 0.0
    direction = "RISING" if change_pct > 3 else ("FALLING" if change_pct < -3 else "STABLE")
    return {
        "product": p,
        "county": norm_county(county),
        "direction": direction,
        "change_pct": change_pct,
        "current_predicted": first.predicted,
        "forecast_4w": last_pt.predicted,
        "confidence": "LOW - simple trend, not ML" if len(pts) < 30 else "MEDIUM - 90-day trend",
        "forecast": [
            {"date": x.date.isoformat(), "predicted": x.predicted, "low": x.low, "high": x.high, "confidence": x.confidence}
            for x in weekly
        ],
        "daily": [
            {"date": x.date.isoformat(), "predicted": x.predicted, "low": x.low, "high": x.high, "confidence": x.confidence}
            for x in pts
        ],
    }

def forecast_verdict(db: Session, product: str, county: str) -> str:
    """One-line verdict for buyer: BUY NOW / WAIT / STABLE."""
    try:
        f = forecast(db, product, county, weeks=4)
    except Exception:
        return "No forecast - not enough history"
    if f["direction"] == "RISING" and f["change_pct"] > 5:
        return f"WAIT if you can - price forecast to rise {f['change_pct']}% in 4 weeks, buy now if urgent"
    if f["direction"] == "FALLING" and f["change_pct"] < -5:
        return f"WAIT - price forecast to fall {abs(f['change_pct'])}% in 4 weeks, delay purchase if possible"
    return "STABLE - no strong move forecast, buy at fair price"
