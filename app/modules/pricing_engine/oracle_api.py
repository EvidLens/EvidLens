"""
EvidLens Price Oracle - oracle_api.py
THE CONNECTOR - this is the phone number.
Template calls /api/pricing/* -> this file answers -> calls suppliers.py, exports.py, alerts.py, etc.
Mount it in main.py (Step 2).
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/api/pricing", tags=["Price Oracle"])

# --- DB dependency - tries all common names ---
def get_db():
    try:
        from app.core.database import SessionLocal
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
        return
    except Exception:
        pass
    try:
        from app.core.database import get_db as _g
        yield from _g()
        return
    except Exception:
        pass
    yield None

# --- Lazy imports - never crash if one module fails ---
def _live():
    try:
        from .live import get_live_prices
        return get_live_prices
    except Exception:
        return None

def _oracle_price(db, product, county):
    """Get one live price via live.py, fallback to service.py"""
    try:
        fn = _live()
        if fn and db is not None:
            rows = fn(db, product, county=county, days_back=30)
            if rows:
                vals = [float(getattr(r, "price_per_kg", 0) or 0) for r in rows if getattr(r, "price_per_kg", 0)]
                if vals:
                    return {"price": vals[0], "avg30": sum(vals)/len(vals), "count": len(vals), "source": getattr(rows[0], "source_name", "KAMIS")}
    except Exception:
        pass
    return {"price": None, "avg30": None, "count": 0, "source": "—"}

# ============================================================
# 1. ASK LENS - /api/pricing/ask
# ============================================================
@router.get("/ask")
def ask(q: str = "buy", product: str = "Maize", county: str = "Nyeri", cost: Optional[float] = None, qty: Optional[float] = None, db: Session = Depends(get_db)):
    info = _oracle_price(db, product, county)
    price = info["price"]; avg30 = info["avg30"]
    if price is None:
        return {"recommendation": "No live data", "answer": f"No live price for {product} in {county}. Click Sync KAMIS Live first.", "data_used": info}
    # Trend = today vs 30d avg
    trend = round(((price - avg30) / avg30 * 100), 1) if avg30 else 0
    if q == "buy":
        rec = "WAIT if you can — price is rising fast." if trend > 5 else "BUY NOW — price is falling, buy before it rebounds." if trend < -5 else "BUY NOW — price is stable."
        ans = f"Live price KES {price}/kg. 30-day avg KES {round(avg30,1) if avg30 else price}/kg. 30-day trend {trend}%."
    elif q == "sell":
        rec = "HOLD a little longer — price is rising." if trend > 5 else "SELL NOW — price is falling." if trend < -5 else "SELL NOW — price is stable."
        ans = f"Live price KES {price}/kg. 30-day trend {trend}%."
    elif q == "grow":
        if cost is not None:
            margin = round(price - cost, 1)
            rec = f"GROW — you make KES {margin}/kg margin." if margin > 0 else f"DO NOT GROW — you lose KES {abs(margin)}/kg at your cost."
            ans = f"Market KES {price}/kg minus your cost KES {cost}/kg = KES {margin}/kg."
        else:
            rec = "Enter your cost per kg to get a Grow vs Buy answer."
            ans = f"Market price is KES {price}/kg."
    elif q == "break_even":
        rec = f"You need to sell at KES {cost}/kg or higher to break even." if cost is not None else "Enter your cost per kg."
        ans = f"Your cost is KES {cost}/kg. Market is KES {price}/kg." if cost is not None else ""
    else:
        rec = f"Live price KES {price}/kg in {county}."
        ans = rec
    if qty and cost:
        ans += f" Total for {qty} kg at market: KES {round(price*qty):,} • At your cost: KES {round(cost*qty):,}."
    # Try to save to decision_log.py - never crash if it fails
    try:
        from .decision_log import log_decision
        log_decision(db, product=product, county=county, question=q, recommendation=rec, data_used=ans)
    except Exception:
        pass
    return {"recommendation": rec, "answer": ans, "decision": rec, "reasoning": ans, "data_used": info, "trend_pct_30d": trend}

# ============================================================
# 2. BASKET - /api/pricing/basket
# ============================================================
@router.get("/basket")
def basket(county: str = "Nyeri", items: str = "Maize,Beans,Potatoes,Cabbage,Onions,Tomatoes,Rice", db: Session = Depends(get_db)):
    total = 0; out_items = []
    for name in [x.strip() for x in items.split(",") if x.strip()]:
        info = _oracle_price(db, name, county)
        p = info["price"]
        # Default qty 5kg if not specified - template uses its own qty, this is API default
        qty = 5
        tot = round(p * qty, 2) if p else 0
        total += tot
        out_items.append({"item": name, "price_per_kg": p, "qty": qty, "total": tot})
    return {"county": county, "total": round(total, 2), "items": out_items, "summary": f"Weekly basket in {county} from live prices."}

# ============================================================
# 3. BENCHMARK - /api/pricing/benchmark
# ============================================================
@router.get("/benchmark")
def benchmark(product: str = "Maize", county: str = "Nyeri", price: float = 0, db: Session = Depends(get_db)):
    info = _oracle_price(db, product, county)
    median = info["avg30"] or info["price"]
    if not median:
        return {"median": None, "verdict": "No market median available."}
    diff = round((price - median) / median * 100, 1)
    verdict = "CHEAPER than market — good deal." if diff < -2 else "AT market price — fair." if abs(diff) <= 2 else "PRICIER than market — negotiate or compare suppliers."
    return {"product": product, "county": county, "your_price": price, "median": round(median, 1), "diff_pct": diff, "verdict": verdict}

# ============================================================
# 4. SUPPLIERS - /api/pricing/suppliers
# ============================================================
@router.get("/suppliers")
def list_suppliers(product: str = "Maize", county: str = "Nyeri", db: Session = Depends(get_db)):
    try:
        from .suppliers import rank_suppliers
        ranked = rank_suppliers(db, county, product, limit=10)
        return {"suppliers": ranked, "ranked": ranked, "count": len(ranked)}
    except Exception as e:
        return {"suppliers": [], "ranked": [], "count": 0, "error": str(e)}

class SupplierIn(BaseModel):
    name: str
    market: str = ""
    phone: str = ""
    product: Optional[str] = None
    county: str = "Nyeri"

@router.post("/suppliers")
def create_supplier(body: SupplierIn, db: Session = Depends(get_db)):
    try:
        from .suppliers import register_supplier, get_supplier_scorecard
        s = register_supplier(db, name=body.name, county=body.county, market=body.market, phone=body.phone, product=body.product)
        card = get_supplier_scorecard(db, s.id)
        return {"status": "ok", **(card or {"name": body.name, "id": s.id})}
    except Exception as e:
        return {"status": "error", "error": str(e)}

# ============================================================
# 5. EXPORTS - /api/pricing/exports
# ============================================================
@router.get("/exports")
def exports(product: str = "Maize", destination: str = "Uganda", qty: float = 1000, db: Session = Depends(get_db)):
    # Try real exports.py first
    try:
        from .exports import check_export as _check
        r = _check(db, product=product, destination=destination, qty=qty)
        if isinstance(r, dict) and r:
            return r
    except Exception:
        pass
    # Fallback: local price + checklist
    info = _oracle_price(db, product, "Nyeri")
    price = info["price"]
    return {
        "product": product, "destination": destination, "qty": qty,
        "local_price_per_kg": price,
        "local_value_kes": round(price * qty) if price else None,
        "verdict": f"Export check for {product} → {destination}",
        "summary": "Checklist: 1) KEBS standard 2) Phytosanitary certificate 3) Certificate of origin 4) Buyer contract 5) Transport cost to border.",
        "requirements": ["KEBS standard", "Phytosanitary certificate", "Certificate of origin", "Buyer contract"],
        "can_export": True,
    }

# ============================================================
# 6. ALERTS - /api/pricing/alerts
# ============================================================
class AlertIn(BaseModel):
    product: str = "Maize"
    county: str = "Nyeri"
    condition: str = "below"  # below / above
    threshold: float = 60

@router.post("/alerts")
def create_alert(body: AlertIn, db: Session = Depends(get_db)):
    try:
        from .alerts import create_alert_rule
        r = create_alert_rule(db, product=body.product, county=body.county, condition=body.condition, threshold=body.threshold)
        return {"status": "ok", "alert": r if isinstance(r, dict) else {"product": body.product, "county": body.county, "condition": body.condition, "threshold": body.threshold}}
    except Exception:
        pass
    # Fallback: save to AlertRule table directly
    try:
        from .models import AlertRule
        a = AlertRule(product=body.product, county=body.county, condition=body.condition, threshold=body.threshold, user_id=0, is_active=True, active=True)
        db.add(a); db.commit(); db.refresh(a)
        return {"status": "ok", "alert": {"id": a.id, "product": a.product, "county": a.county, "condition": a.condition, "threshold": a.threshold}}
    except Exception as e:
        return {"status": "error", "error": str(e)}

@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db)):
    try:
        from .models import AlertRule
        rows = db.query(AlertRule).filter(AlertRule.is_active == True).order_by(AlertRule.id.desc()).limit(20).all()
        return {"alerts": [{"id": r.id, "product": r.product, "county": r.county, "condition": r.condition, "threshold": r.threshold} for r in rows]}
    except Exception as e:
        return {"alerts": [], "error": str(e)}

# ============================================================
# 7. PRODUCTION + CONSORTIUM
# ============================================================
@router.get("/production")
def production(product: str = "Maize", county: str = "Nyeri", db: Session = Depends(get_db)):
    try:
        from .production import get_guide
        r = get_guide(db, product=product, county=county)
        if r:
            return {"product": product, "county": county, "guide": r if isinstance(r, str) else str(r), "steps": r}
    except Exception:
        pass
    return {"product": product, "county": county, "guide": "1) Land prep + soil test 2) Certified seed 3) Basal + top-dress fertiliser on time 4) Weed + pest control 5) Harvest at correct moisture, dry to ≤13.5% before storage.", "steps": []}

@router.get("/consortium")
def consortium(county: str = "Nyeri", db: Session = Depends(get_db)):
    try:
        from .consortium import list_consortia
        r = list_consortia(db, county=county)
        if r:
            return {"consortia": r, "county": county}
    except Exception:
        pass
    try:
        from .models import Consortium
        rows = db.query(Consortium).filter(Consortium.county == county).all()
        return {"consortia": [{"id": c.id, "name": c.name, "county": c.county, "members": c.members} for c in rows], "county": county}
    except Exception as e:
        return {"consortia": [], "county": county, "error": str(e)}
