from sqlmodel import Session, select, func, desc
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta, timezone
import statistics
from app.modules.pricing_engine.models import ProductPrice, RetailOutlet, Competitor, PriceAlert
from app.core.models import MarketMetric, MarketSearch

UTC = timezone.utc

PRODUCT_ALIASES = {
    "coffee": "coffee", "kahawa": "coffee", "arabica": "coffee", "robusta": "coffee",
    "tea": "tea", "chai": "tea", "maize": "maize", "corn": "maize", "mahindi": "maize",
    "avocado": "avocado", "ovacado": "avocado", "dairy": "dairy", "milk": "dairy", "maziwa": "dairy",
    "poultry": "poultry", "chicken": "poultry", "eggs": "poultry",
    "potato": "potato", "potatoes": "potato", "banana": "banana", "bananas": "banana",
    "tomato": "tomato", "tomatoes": "tomato", "nyanya": "tomato",
    "onion": "onion", "onions": "onion", "cabbage": "cabbage", "beans": "beans",
    "rice": "rice", "wheat": "wheat", "sugarcane": "sugarcane", "macadamia": "macadamia", "mango": "mango",
}

def lock_product(raw: str) -> str:
    c = (raw or "").strip().lower()
    return PRODUCT_ALIASES.get(c, c)

def _safe(v):
    try:
        return float(v) if v is not None and v != "" else None
    except Exception:
        return None

def _remove_outliers(vals: List[float]) -> List[float]:
    vals = [v for v in vals if v is not None and v > 0]
    if len(vals) < 4:
        return vals
    m = statistics.median(vals)
    if not m:
        return vals
    return [v for v in vals if m / 3 <= v <= m * 3]

def _mean(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.mean(vals), 2) if vals else None

def _median(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.median(vals), 2) if vals else None

UNIT_TO_KG = {
    "kg": 1.0, "kgs": 1.0, "kilogram": 1.0,
    "g": 0.001, "gram": 0.001,
    "bag": 90.0, "90kg bag": 90.0, "90kg": 90.0,
    "2kg tin": 2.0, "2kg": 2.0, "tin": 2.0,
    "crate": 15.0, "litre": 1.0, "liter": 1.0, "l": 1.0,
    "pcs": 1.0, "piece": 1.0, "bunch": 1.0,
}

def to_per_kg(price, unit, unit_qty_kg=None):
    if price is None:
        return None
    if unit_qty_kg and unit_qty_kg > 0:
        return round(price / unit_qty_kg, 2)
    kg = UNIT_TO_KG.get((unit or "kg").lower().strip(), 1.0)
    return round(price / kg, 2) if kg else price

def get_seasonality(history):
    if len(history) < 6:
        return None
    first = [h["price"] for h in history[:3] if h.get("price")]
    last = [h["price"] for h in history[-3:] if h.get("price")]
    if not first or not last:
        return None
    f = sum(first) / len(first)
    l = sum(last) / len(last)
    if l > f * 1.05:
        return "Peak Season - prices rising"
    if l < f * 0.95:
        return "Off Season - prices falling"
    return "Stable Season"

def _freshness_for(dt, now):
    if not dt:
        return "unknown"
    try:
        d = dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) else dt
        age = (now.replace(tzinfo=None) - d).days
    except Exception:
        return "unknown"
    if age <= 1:
        return "live"
    if age <= 7:
        return "stale"
    return "old"

PLAN_RULES = {
    "TRIAL": {"price_checks": 3, "can_forecast": False, "can_compare": False, "can_margin": False, "can_alert": False},
    "BASIC": {"price_checks": 999, "can_forecast": False, "can_compare": False, "can_margin": False, "can_alert": False},
    "PRO": {"price_checks": 999, "can_forecast": True, "can_compare": True, "can_margin": True, "can_alert": False},
    "ENTERPRISE": {"price_checks": 999, "can_forecast": True, "can_compare": True, "can_margin": True, "can_alert": True},
}

def check_plan(plan: str, feature: str):
    r = PLAN_RULES.get((plan or "TRIAL").upper(), PLAN_RULES["TRIAL"])
    return r.get(feature, False)

def search_market(db: Session, q: str, sector: str, county: str) -> Dict[str, Any]:
    try:
        db.add(MarketSearch(query=q, sector=sector, county=county))
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    stmt = select(MarketMetric)
    if sector:
        stmt = stmt.where(MarketMetric.sector.ilike(f"%{sector}%"))
    if county:
        stmt = stmt.where(MarketMetric.county.ilike(f"%{county}%"))
    metrics = db.exec(stmt).all()
    competitors = db.exec(select(Competitor).where(Competitor.sector.ilike(f"%{sector}%"), Competitor.county.ilike(f"%{county}%")).limit(10)).all()
    prices = _remove_outliers([to_per_kg(_safe(m.avg_price_kes), "kg", None) for m in metrics])
    # NO FAKE DEMAND: only return demand if source actually has it, else None
    demand_scores = [_safe(m.demand_score) for m in metrics if _safe(m.demand_score) is not None]
    avg_demand = round(sum(demand_scores) / len(demand_scores), 2) if demand_scores else None
    return {
        "query": q, "sector": sector, "county": county, "currency": "KES",
        "demand_level": "High" if avg_demand and avg_demand > 7 else "Medium" if avg_demand and avg_demand > 4 else "Low" if avg_demand is not None else None,
        "demand_score": avg_demand,  # None = no real demand data, do NOT show 72
        "price_range": {"min": round(min(prices), 2) if prices else None, "max": round(max(prices), 2) if prices else None, "avg": _mean(prices)},
        "data_points": len(metrics),
        "competitors": [{"name": c.name, "lat": c.lat, "lng": c.lng} for c in competitors],
        "competitor_count": len(competitors),
    }

def get_price_oracle_data(db: Session, product: str, county: Optional[str] = None, subcounty: Optional[str] = None) -> Dict[str, Any]:
    p = lock_product(product)
    county_norm = (county or "Kenya").strip()
    now = datetime.now(UTC)
    last_90 = now - timedelta(days=90)
    last_30 = now - timedelta(days=30)
    last_7 = now - timedelta(days=7)
    q = select(ProductPrice).where(ProductPrice.product_name.ilike(f"%{p}%"))
    if county_norm.lower() not in ("kenya", "all", ""):
        q = q.where(ProductPrice.county.ilike(f"%{county_norm}%"))
    if subcounty:
        q = q.where(ProductPrice.subcounty.ilike(f"%{subcounty}%"))
    points = db.exec(q.order_by(desc(ProductPrice.observed_date)).limit(200)).all()
    history = []
    prices_90, prices_30, prices_7 = [], [], []
    source = "ProductPrice"
    last_updated = None
    source_url = None
    original_unit = "kg"
    market = None
    wholesale_kes = None
    retail_kes = None
    freshness = "unknown"
    if points:
        original_unit = getattr(points[0], "unit", "kg") or "kg"
        source_url = getattr(points[0], "source_url", None)
        market = getattr(points[0], "market", None)
        wholesale_kes = getattr(points[0], "wholesale_kes", None)
        retail_kes = getattr(points[0], "retail_kes", None)
        source = getattr(points[0], "source", "ProductPrice") or "ProductPrice"
        for pt in points:
            pr = to_per_kg(_safe(pt.price_kes), getattr(pt, "unit", "kg"), getattr(pt, "unit_qty_kg", None))
            if pr is None:
                continue
            # FIX: use observed_date, NOT created_at
            dt = getattr(pt, "observed_date", None) or pt.created_at
            if dt:
                try:
                    dt_naive = dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) else dt
                    if dt_naive < last_90.replace(tzinfo=None):
                        continue
                    if dt_naive >= last_30.replace(tzinfo=None):
                        prices_30.append(pr)
                    if dt_naive >= last_7.replace(tzinfo=None):
                        prices_7.append(pr)
                except Exception:
                    prices_30.append(pr)
                    prices_7.append(pr)
            prices_90.append(pr)
            history.append({"price": pr, "county": pt.county, "subcounty": pt.subcounty, "market": getattr(pt, "market", None), "brand": pt.brand, "unit": pt.unit, "source": getattr(pt, "source", "ProductPrice"), "source_url": getattr(pt, "source_url", None), "date": dt.isoformat() if dt else None, "observed_date": dt.isoformat() if dt else None, "wholesale_kes": getattr(pt, "wholesale_kes", None), "retail_kes": getattr(pt, "retail_kes", None), "freshness": getattr(pt, "freshness", "unknown")})
        if points and (getattr(points[0], "observed_date", None) or points[0].created_at):
            last_dt = getattr(points[0], "observed_date", None) or points[0].created_at
            last_updated = last_dt.isoformat()
            freshness = _freshness_for(last_dt, now)
        history = list(reversed(history[-30:]))
    if not prices_90:
        source = "MarketMetric"
        m_q = select(MarketMetric).where(MarketMetric.product.ilike(f"%{p}%"))
        if county_norm.lower() not in ("kenya", "all", ""):
            m_q = m_q.where(MarketMetric.county.ilike(f"%{county_norm}%"))
        metrics = db.exec(m_q.order_by(MarketMetric.created_at.asc()).limit(200)).all()
        for m in metrics:
            pr = to_per_kg(_safe(m.avg_price_kes), "kg", None)
            if pr is None:
                continue
            dt = getattr(m, "created_at", None)
            if dt:
                try:
                    dt_naive = dt.replace(tzinfo=None) if getattr(dt, "tzinfo", None) else dt
                    if dt_naive < last_90.replace(tzinfo=None):
                        continue
                    if dt_naive >= last_30.replace(tzinfo=None):
                        prices_30.append(pr)
                    if dt_naive >= last_7.replace(tzinfo=None):
                        prices_7.append(pr)
                except Exception:
                    prices_30.append(pr)
                    prices_7.append(pr)
            prices_90.append(pr)
            history.append({"price": pr, "county": m.county, "source": "MarketMetric", "source_url": getattr(m, "source_url", None) or getattr(m, "url", None), "date": dt.isoformat() if dt else None})
        if metrics and getattr(metrics[-1], "created_at", None):
            last_updated = metrics[-1].created_at.isoformat()
            freshness = _freshness_for(metrics[-1].created_at, now)
        history = history[-30:]
        if metrics:
            source_url = getattr(metrics[-1], "source_url", None) or getattr(metrics[-1], "url", None)
    prices_90 = _remove_outliers(prices_90)
    prices_30 = _remove_outliers(prices_30)
    prices_7 = _remove_outliers(prices_7)
    if not prices_90:
        return {
            "status": "no_live_data", "product": p, "county": county_norm, "subcounty": subcounty,
            "count": 0, "avg_kes": None, "min_kes": None, "max_kes": None, "median_kes": None,
            "today_price_kes": None, "avg_7d_kes": None, "avg_30d_kes": None, "avg_90d_kes": None,
            "trend": None, "trend_pct_30d": None, "volatility": None, "seasonality": None,
            "confidence": "None", "source": source, "source_url": None, "last_updated": None,
            "observed_date": None, "freshness": "unknown", "market": None,
            "unit": "kg (normalized)", "original_unit": original_unit,
            "history": [],
            "recommended_price": None,
            "suggested": {"farm_gate_kes": None, "wholesale_kes": None, "retail_low_kes": None, "retail_high_kes": None},
            "warning": f"No live price for {p} in {county_norm} in last 90 days. Do NOT use an estimated price to spend money.",
        }
    today = prices_90[-1]
    avg_7 = _mean(prices_7)
    avg_30 = _mean(prices_30)
    avg_90 = _mean(prices_90)
    median = _median(prices_90)
    lo = round(min(prices_90), 2)
    hi = round(max(prices_90), 2)
    trend_pct = None
    trend = "Stable"
    if len(prices_90) >= 4 and avg_30:
        first = _mean(prices_90[:7]) or avg_90
        if first and first > 0:
            trend_pct = round(((avg_30 - first) / first) * 100, 1)
            if trend_pct > 5:
                trend = "Rising"
            elif trend_pct < -5:
                trend = "Falling"
    vol = round(statistics.pstdev(prices_90), 2) if len(prices_90) > 1 else None
    count = len(prices_90)
    confidence = "High" if count >= 10 else "Medium" if count >= 3 else "Low"
    suggested = {
        "farm_gate_kes": round(median * 0.85, 2) if median else None,
        "wholesale_kes": round(median, 2) if median else None,
        "retail_low_kes": round(median * 1.15, 2) if median else None,
        "retail_high_kes": round(median * 1.25, 2) if median else None,
    }
    return {
        "status": "success", "product": p, "county": county_norm, "subcounty": subcounty,
        "count": count, "avg_kes": avg_90, "min_kes": lo, "max_kes": hi, "median_kes": median,
        "today_price_kes": today, "avg_7d_kes": avg_7, "avg_30d_kes": avg_30, "avg_90d_kes": avg_90,
        "trend": trend, "trend_pct_30d": trend_pct, "volatility": vol, "seasonality": get_seasonality(history),
        "confidence": confidence, "source": source, "source_url": source_url, "last_updated": last_updated,
        "observed_date": last_updated, "freshness": freshness, "market": market,
        "wholesale_kes": wholesale_kes, "retail_kes": retail_kes,
        "unit": "kg (normalized)", "original_unit": original_unit,
        "history": history,
        "recommended_price": round(avg_90 * 1.2, 2) if avg_90 else None,
        "suggested": suggested,
        "warning": None,
    }

def get_forecast(db: Session, product: str, county: Optional[str] = None) -> Dict[str, Any]:
    base = get_price_oracle_data(db, product, county)
    if base.get("status") != "success":
        return {"status": "no_live_data", "product": lock_product(product), "county": county, "forecast_7d_kes": None, "forecast_30d_kes": None, "forecast_90d_kes": None, "confidence": "None", "method": "No data - no forecast", "warning": base.get("warning")}
    today = base["today_price_kes"]
    pct = base.get("trend_pct_30d") or 0
    pct_capped = max(-15, min(15, pct))
    return {
        "status": "success", "product": base["product"], "county": county,
        "today_kes": today, "trend_pct_30d": pct,
        "forecast_7d_kes": round(today * (1 + (pct_capped / 100) * 0.25), 2),
        "forecast_30d_kes": round(today * (1 + pct_capped / 100), 2),
        "forecast_90d_kes": round(today * (1 + (pct_capped / 100) * 2), 2),
        "confidence": base["confidence"],
        "method": f"Trend extrapolation: last 30d trend {pct}% applied, capped at +/-15%. Based on {base['count']} real records.",
        "warning": "Forecast is an estimate from past trend, not a guarantee." if base["confidence"] != "High" else None,
    }

def get_compare(db: Session, product: str, counties: str) -> Dict[str, Any]:
    out = []
    for c in [x.strip() for x in (counties or "").split(",") if x.strip()]:
        r = get_price_oracle_data(db, product, c)
        out.append({"county": c, "today_price_kes": r.get("today_price_kes"), "avg_30d_kes": r.get("avg_30d_kes"), "trend": r.get("trend"), "records": r.get("count"), "status": r.get("status"), "freshness": r.get("freshness"), "observed_date": r.get("observed_date"), "source": r.get("source")})
    return {"product": lock_product(product), "comparison": out}

def calc_margin(product: str, county: str, buy_price_kes: float, sell_price_kes: float, quantity: float, transport_kes: float = 0, other_cost_kes: float = 0) -> Dict[str, Any]:
    total_cost = (buy_price_kes * quantity) + transport_kes + other_cost_kes
    revenue = sell_price_kes * quantity
    profit = revenue - total_cost
    margin_pct = round((profit / revenue * 100), 1) if revenue else 0
    roi_pct = round((profit / total_cost * 100), 1) if total_cost else 0
    breakeven = round(total_cost / quantity, 2) if quantity else None
    return {
        "product": lock_product(product), "county": county,
        "quantity": quantity, "buy_price_kes": buy_price_kes, "sell_price_kes": sell_price_kes,
        "total_cost_kes": round(total_cost, 2), "revenue_kes": round(revenue, 2),
        "profit_kes": round(profit, 2), "margin_pct": margin_pct, "roi_pct": roi_pct,
        "breakeven_sell_price_kes": breakeven,
        "verdict": "PROFITABLE" if profit > 0 else "LOSS" if profit < 0 else "BREAKEVEN",
    }

def create_alert(db: Session, product: str, county: str, target_price_kes: float, direction: str, user_id=None, user_email=None):
    a = PriceAlert(product=lock_product(product), county=county or "Kenya", target_price_kes=target_price_kes, direction=direction or "below", user_id=user_id, user_email=user_email)
    db.add(a)
    db.commit()
    db.refresh(a)
    return {"id": a.id, "product": a.product, "county": a.county, "target_price_kes": a.target_price_kes, "direction": a.direction, "is_active": True}

def check_alerts(db: Session, product: str, county: str):
    base = get_price_oracle_data(db, product, county)
    if base.get("status") != "success":
        return []
    today = base["today_price_kes"]
    alerts = db.exec(select(PriceAlert).where(PriceAlert.product == lock_product(product), PriceAlert.county.ilike(f"%{county}%"), PriceAlert.is_active == True)).all()
    out = []
    for a in alerts:
        hit = (today <= a.target_price_kes) if a.direction == "below" else (today >= a.target_price_kes)
        if hit:
            a.triggered = True
            out.append({"alert_id": a.id, "product": a.product, "county": a.county, "target": a.target_price_kes, "today": today, "message": f"{a.product} in {a.county} is now KES {today} - {a.direction} your target KES {a.target_price_kes}"})
    db.commit()
    return out

def get_dashboard_stats(db: Session) -> Dict[str, Any]:
    price_count = db.exec(select(func.count(ProductPrice.id))).first() or 0
    outlet_count = db.exec(select(func.count(RetailOutlet.id))).first() or 0
    comp_count = db.exec(select(func.count(Competitor.id))).first() or 0
    search_count = db.exec(select(func.count(MarketSearch.id))).first() or 0
    metric_count = db.exec(select(func.count(MarketMetric.id))).first() or 0
    # Real live counts: only prices with observed_date in last 7 days
    try:
        from datetime import datetime as _dt
        live_count = db.exec(select(func.count(ProductPrice.id)).where(ProductPrice.observed_date >= _dt.now(UTC) - timedelta(days=7))).first() or 0
        live_counties = db.exec(select(func.count(func.distinct(ProductPrice.county))).where(ProductPrice.observed_date >= _dt.now(UTC) - timedelta(days=7))).first() or 0
        live_products = db.exec(select(func.count(func.distinct(ProductPrice.product_name))).where(ProductPrice.observed_date >= _dt.now(UTC) - timedelta(days=7))).first() or 0
    except Exception:
        live_count = live_counties = live_products = 0
    return {
        "price_count": price_count, "outlet_count": outlet_count,
        "competitor_count": comp_count, "search_count": search_count,
        "metric_count": metric_count, "total_records": price_count + metric_count,
        "live_price_count": live_count, "live_counties": live_counties, "live_products": live_products,
    }
