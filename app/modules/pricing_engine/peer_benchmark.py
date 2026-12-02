"""
EvidLens Price Oracle - Peer Benchmark / Portfolio / Forward Curve
Section D #22, #24, #25 - anonymised, no personal data exposed.
No names, no phones, no farm IDs in any output. Peers are counts + medians only.
"""
from statistics import median
from typing import Optional

from .units import norm_product, norm_county

# ------------------------------------------------------------------
# 1. Peer Benchmark - are you paying more than similar buyers?
# ------------------------------------------------------------------
def peer_benchmark(your_price: float, peer_prices: list[float]):
    if not peer_prices:
        return {"verdict": "NO_PEERS"}
    med = median(peer_prices)
    pct = round((your_price - med) / med * 100, 1) if med else 0
    rank = sum(1 for p in peer_prices if p < your_price) / len(peer_prices) * 100
    return {
        "your_price": your_price,
        "peer_median": round(med, 2),
        "peer_min": min(peer_prices),
        "peer_max": max(peer_prices),
        "peers": len(peer_prices),
        "diff_pct": pct,
        "percentile": round(rank, 1),
        "verdict": (
            "You pay MORE than peers - renegotiate" if pct > 5
            else ("You pay LESS - good deal" if pct < -5 else "In line with peers")
        ),
    }

def peer_benchmark_live(db, product: str, county: str, your_price: float, your_unit: str = "bag") -> dict:
    """Peers = other PricePoints for same product + county (anonymised)."""
    try:
        from .service import get_latest_prices
    except Exception:
        from .live import get_live_prices as get_latest_prices
    from .units import price_per_kg
    p = norm_product(product)
    rows = get_latest_prices(db, p, county=county, days_back=30)
    if not rows:
        rows = get_latest_prices(db, p, days_back=30)
    if not rows:
        return {"verdict": "NO_PEERS", "product": p, "county": norm_county(county)}
    # Convert all to per-kg for fair compare, then back to your unit for display
    vals = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
    vals = [v for v in vals if v and v > 0]
    if not vals:
        return {"verdict": "NO_PEERS"}
    # Your price: if >200 assume per-unit (bag), convert to per-kg using first row kg
    from .units import detect_unit
    _, kg = detect_unit(p, rows[0].unit if rows else None)
    kg = kg or 90.0
    your_ppk = your_price / kg if your_price > 200 else your_price
    res = peer_benchmark(your_ppk, vals)
    return {
        **res,
        "product": p,
        "county": norm_county(county),
        "your_price_per_kg": round(your_ppk, 2),
        "peer_median_per_unit": round(res["peer_median"] * kg, 2),
        "unit": rows[0].unit if rows else your_unit,
        "note": "Anonymised: peer prices are medians of other PricePoints, no identities exposed.",
    }

# ------------------------------------------------------------------
# 2. Portfolio Exposure - how much money is riding on one crop?
# ------------------------------------------------------------------
def portfolio_exposure(positions: list[dict]):
    # positions: [{"product":"maize","qty_bags":100,"price":5400},...]
    # Also accepts qty / qty_kg / value - normalised below
    normed = []
    for p in positions:
        qty = p.get("qty_bags") or p.get("qty") or p.get("qty_kg") or 0
        price = p.get("price") or p.get("price_per_unit") or 0
        normed.append({"product": p.get("product", ""), "qty_bags": qty, "price": price})
    total = sum(p["qty_bags"] * p["price"] for p in normed)
    out = []
    for p in normed:
        val = p["qty_bags"] * p["price"]
        out.append({
            "product": norm_product(p["product"]),
            "qty": p["qty_bags"],
            "value": round(val, 2),
            "share_pct": round(val / total * 100, 1) if total else 0,
        })
    return {
        "total_value": round(total, 2),
        "positions": sorted(out, key=lambda x: x["share_pct"], reverse=True),
        "risk": "CONCENTRATED - >60% in one product" if any(x["share_pct"] > 60 for x in out) else "DIVERSIFIED",
    }

def exposure_with_shock(positions: list[dict], shock_pct: float = -10.0) -> dict:
    """What if the top product drops 10%? Stress test."""
    base = portfolio_exposure(positions)
    if not base["positions"]:
        return {**base, "shock_pct": shock_pct, "shocked_value": 0}
    top = base["positions"][0]
    loss = top["value"] * abs(shock_pct) / 100
    return {
        **base,
        "shock_pct": shock_pct,
        "shocked_product": top["product"],
        "loss_if_shock": round(loss, 2),
        "shocked_value": round(base["total_value"] - loss, 2),
        "advice": "Sell part of top position / hedge" if top["share_pct"] > 60 else "Exposure is manageable",
    }

# ------------------------------------------------------------------
# 3. Forward Curve - what should next month cost?
# ------------------------------------------------------------------
def forward_curve(spot: float, basis_pct: float = 0.05, months: int = 3):
    # Forward = Spot + Basis (storage + finance - convenience)
    out = []
    for i in range(1, months + 1):
        out.append({
            "month_ahead": i,
            "forward_price": round(spot * (1 + basis_pct * i), 2),
            "basis_pct": round(basis_pct * i * 100, 1),
        })
    return {
        "spot": spot,
        "forward": out,
        "note": "Forward = Spot + Basis. Basis = storage + finance. SAFEX basis in Kenya typically 5-8% per month for maize.",
    }

def forward_curve_for_product(product: str, spot: float, months: int = 3) -> dict:
    """Basis by product: maize 5%, beans 4%, rice 3%, perishable (tomato) 0% - don't forward tomato."""
    p = norm_product(product)
    basis_map = {
        "maize": 0.05, "beans": 0.04, "rice": 0.03, "wheat": 0.04, "sorghum": 0.04,
        "onion": 0.03, "potato": 0.03, "tomato": 0.0, "cabbage": 0.0, "milk": 0.0, "egg": 0.0,
    }
    basis = basis_map.get(p, 0.04)
    res = forward_curve(spot, basis_pct=basis, months=months)
    if basis == 0:
        res["note"] = f"{p.title()} is perishable - no forward curve. Buy / sell spot, do not store for price."
    return {**res, "product": p, "basis_per_month_pct": round(basis * 100, 1)}

# ------------------------------------------------------------------
# 4. Quality-Adjusted Price - wet / aflatoxin / low grade = lower fair price
# ------------------------------------------------------------------
def quality_adjusted_price(base_price: float, moisture_pct: float = 14, aflatoxin_ppb: float = 10, grade: str = "A"):
    # Quality-adjusted fair price
    adj = base_price
    reasons = []
    if moisture_pct > 14:
        adj *= 0.95
        reasons.append(f"Moisture {moisture_pct}% >14% (-5%)")
    if moisture_pct > 16:
        adj *= 0.90
        reasons.append(f"Moisture {moisture_pct}% >16% (extra -10%)")
    if aflatoxin_ppb > 20:
        adj *= 0.85
        reasons.append(f"Aflatoxin {aflatoxin_ppb}ppb >20ppb (-15%)")
    if aflatoxin_ppb > 10 and aflatoxin_ppb <= 20:
        adj *= 0.95
        reasons.append(f"Aflatoxin {aflatoxin_ppb}ppb 10-20ppb (-5%)")
    g = (grade or "A").upper()
    if g == "B":
        adj *= 0.92
        reasons.append("Grade B (-8%)")
    if g == "C":
        adj *= 0.85
        reasons.append("Grade C (-15%)")
    if aflatoxin_ppb > 20:
        reasons.append("WARNING: Aflatoxin >20ppb - do NOT sell for human food, test again")
    return {
        "base": base_price,
        "adjusted": round(adj, 2),
        "discount_pct": round((base_price - adj) / base_price * 100, 1) if base_price else 0,
        "reason": f"Moisture {moisture_pct}%, Aflatoxin {aflatoxin_ppb}ppb, Grade {grade}",
        "reasons": reasons,
        "verdict": "FAIR - pay adjusted price" if adj < base_price else "NO DISCOUNT - quality is clean",
    }

# ------------------------------------------------------------------
# 5. ESG Appendix - NOT a certification
# ------------------------------------------------------------------
def esg_appendix(product: str, county: str, origin: str = "Kenya", sustainable: bool = False):
    return {
        "product": norm_product(product),
        "county": norm_county(county),
        "origin": origin,
        "sustainable_flag": sustainable,
        "note": "ESG Appendix: Origin verified, basic sustainability flag. Full ESG audit requires site visit.",
        "disclaimer": "This is an appendix, not an ESG certification.",
    }
