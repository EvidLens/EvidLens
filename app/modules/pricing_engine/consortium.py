"""
EvidLens Price Oracle - Consortium / Cooperative
Multi-member, shared benchmarks, collective buying / selling.
Co-op: "Are we buying feed cheaper together? Are we selling maize higher together?"
No DB writes here - pure math + DB read for member prices.
service.py / router.py import these.
"""
from datetime import date, datetime
from statistics import median
from sqlalchemy.orm import Session
from typing import Optional

try:
    from .service import get_latest_prices
except Exception:
    from .live import get_live_prices as get_latest_prices
from .units import norm_product, norm_county, price_per_kg
from .models import PricePoint

# ------------------------------------------------------------------
# 1. Benchmark - are members paying / getting better than market?
# ------------------------------------------------------------------
def consortium_benchmark(member_prices: list[float], market_price: float):
    if not member_prices:
        return {"verdict": "NO_DATA"}
    med = median(member_prices)
    pct = round((med - market_price) / market_price * 100, 1) if market_price else 0
    return {
        "members": len(member_prices),
        "member_median": round(med, 2),
        "market": market_price,
        "members_vs_market_pct": pct,
        "verdict": "Members ABOVE market - negotiate" if med > market_price else "Members BELOW market - good deal",
    }

def consortium_benchmark_live(db: Session, product: str, county: str, member_prices: list[float]) -> dict:
    """Same as above, but fetches market price live from Price Oracle."""
    p = norm_product(product)
    rows = get_latest_prices(db, p, county=county, days_back=14)
    if not rows:
        rows = get_latest_prices(db, p, days_back=14)
    if not rows:
        return {"verdict": "NO_DATA", "note": "No market price found"}
    vals = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
    vals = [v for v in vals if v and v > 0]
    if not vals:
        return {"verdict": "NO_DATA"}
    market_ppk = median(vals)
    # Convert member prices to per-kg if they look like per-bag (>200) - caller passes per-unit
    # Assume member_prices are per standard unit, convert using first row's kg
    from .units import detect_unit
    _, kg = detect_unit(p, rows[0].unit if rows else None)
    kg = kg or 90.0
    member_ppk = [v / kg if v > 200 else v for v in member_prices]
    res = consortium_benchmark(member_ppk, market_ppk)
    return {
        **res,
        "product": p,
        "county": norm_county(county),
        "member_median_per_unit": round(res["member_median"] * kg, 2),
        "market_per_unit": round(market_ppk * kg, 2),
        "unit": rows[0].unit if rows else "bag",
    }

# ------------------------------------------------------------------
# 2. Collective Procurement - bulk buy inputs (feed, seed, fertilizer)
# ------------------------------------------------------------------
def collective_procurement(members: int, per_member_qty: float, unit_price: float, bulk_discount_pct: float = 0.12):
    if members <= 0 or per_member_qty <= 0:
        return {"error": "members and per_member_qty must be > 0"}
    total_qty = members * per_member_qty
    total_cost = total_qty * unit_price
    saving = total_cost * bulk_discount_pct
    return {
        "members": members,
        "total_qty": round(total_qty, 2),
        "total_cost": round(total_cost, 2),
        "bulk_saving": round(saving, 2),
        "cost_per_member": round((total_cost - saving) / members, 2),
        "cost_per_member_without_bulk": round(total_cost / members, 2),
        "saving_per_member": round(saving / members, 2),
        "bulk_discount_pct": round(bulk_discount_pct * 100, 1),
    }

def procurement_tiers(members: int, per_member_qty: float, unit_price: float) -> list[dict]:
    """Show saving at 5% / 10% / 15% / 20% discount - helps co-op negotiate."""
    return [collective_procurement(members, per_member_qty, unit_price, d) for d in [0.05, 0.10, 0.15, 0.20]]

# ------------------------------------------------------------------
# 3. Collective Marketing - bulk sell (maize, milk, eggs) for higher price
# ------------------------------------------------------------------
def collective_marketing(members: int, per_member_qty: float, individual_price: float, collective_price: float):
    if members <= 0:
        return {"error": "members must be > 0"}
    indiv = members * per_member_qty * individual_price
    coll = members * per_member_qty * collective_price
    return {
        "individual_total": round(indiv, 2),
        "collective_total": round(coll, 2),
        "extra_gain": round(coll - indiv, 2),
        "gain_per_member": round((coll - indiv) / members, 2) if members else 0,
        "gain_pct": round(((collective_price - individual_price) / individual_price) * 100, 1) if individual_price else 0,
        "verdict": "COLLECTIVE WINS - sell together" if coll > indiv else "INDIVIDUAL WINS - sell alone",
    }

def shared_transport(members: int, per_member_qty: float, individual_transport_per_unit: float,
                     shared_transport_total: float) -> dict:
    """One truck for all members vs each hiring alone."""
    total_qty = members * per_member_qty
    indiv_total = total_qty * individual_transport_per_unit
    saving = indiv_total - shared_transport_total
    return {
        "members": members,
        "total_qty": round(total_qty, 2),
        "individual_transport_total": round(indiv_total, 2),
        "shared_transport_total": round(shared_transport_total, 2),
        "saving": round(saving, 2),
        "saving_per_member": round(saving / members, 2) if members else 0,
        "shared_cost_per_member": round(shared_transport_total / members, 2) if members else 0,
    }

# ------------------------------------------------------------------
# 4. Member Scorecard - who is pulling weight, who is free-riding?
# ------------------------------------------------------------------
def member_scorecard(member_name: str, on_time_pct: float, quality: float, volume: float, price_vs_market_pct: float):
    # quality is 0-10, on_time 0-100, price_vs_market: negative = cheaper than market (good for buyer)
    score = round(on_time_pct * 0.4 + quality * 10 * 0.3 + max(0, 100 - abs(price_vs_market_pct) * 2) * 0.3, 1)
    return {
        "member": member_name,
        "on_time": on_time_pct,
        "quality": quality,
        "volume": volume,
        "vs_market_pct": price_vs_market_pct,
        "score": score,
        "tier": "GOLD" if score >= 85 else ("SILVER" if score >= 70 else "BRONZE"),
    }

def rank_members(members: list[dict]) -> list[dict]:
    """members: [{member_name, on_time_pct, quality, volume, price_vs_market_pct}]"""
    scored = [member_scorecard(
        m.get("member_name") or m.get("name", "Member"),
        float(m.get("on_time_pct", 0)), float(m.get("quality", 0)),
        float(m.get("volume", 0)), float(m.get("price_vs_market_pct", 0)),
    ) for m in members]
    return sorted(scored, key=lambda x: x["score"], reverse=True)

def consortium_summary(db: Session, product: str, county: str, member_prices: list[float],
                       members: int, per_member_qty: float, unit_price: float) -> dict:
    """One-call summary for co-op dashboard: benchmark + procurement + marketing."""
    bench = consortium_benchmark_live(db, product, county, member_prices)
    proc = collective_procurement(members, per_member_qty, unit_price)
    # Marketing: assume collective gets +8% over individual (conservative)
    market_per_unit = bench.get("market_per_unit") or unit_price
    mkt = collective_marketing(members, per_member_qty, market_per_unit, market_per_unit * 1.08)
    return {
        "product": norm_product(product),
        "county": norm_county(county),
        "benchmark": bench,
        "procurement": proc,
        "marketing_if_plus_8pct": mkt,
        "recommendation": (
            "Buy together, sell together - bulk saves on both sides"
            if bench.get("members_vs_market_pct", 0) > 0 else
            "You are already beating market - lock in collective sale to keep it"
        ),
    }
