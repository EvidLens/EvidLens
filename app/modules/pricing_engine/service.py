"""
EvidLens Price Oracle - Service
One entry point for router / WhatsApp / CLI.
Wires: calculators, live, forecast, basket, alerts, suppliers,
production, consortium, peer_benchmark, decision_log, audit.
"""
from datetime import date
from sqlalchemy.orm import Session

from . import calculators, live, forecast, basket, alerts, suppliers
from .schemas import FairPriceRequest, LandedCostRequest
from .audit import log_action

class PriceOracleService:
    def __init__(self, db: Session, user_id: int | None = None, tenant_id: str = "public"):
        self.db = db
        self.user_id = user_id
        self.tenant_id = tenant_id

    # --- Core price ---
    def fair_price(self, req: FairPriceRequest):
        result = calculators.calculate_fair_price(
            self.db,
            commodity_code=req.commodity_code,
            market_code=req.market_code,
            county=req.county,
            grade_code=req.grade_code,
            on_date=req.on_date,
        )
        log_action(self.db, user_id=self.user_id, action="fair_price_query", details=req.dict() if hasattr(req, "dict") else str(req))
        return result

    def get_price_quote(self, product: str, county: str, market: str | None = None, qty: float = 1.0) -> dict:
        """Simple quote for WhatsApp / router: product + county -> price, range, verdict."""
        try:
            from .service_helpers import get_price_quote as _q
            return _q(self.db, product, county, market=market, qty=qty)
        except Exception:
            pass
        # Fallback: use calculators + live
        try:
            rows = live.get_latest_prices(self.db, product, county=county, days_back=14)
            if not rows:
                rows = live.get_latest_prices(self.db, product, days_back=30)
            if not rows:
                return {"product": product, "county": county, "price": None, "verdict": "NO_DATA", "why": "No prices found"}
            from statistics import median
            from .units import price_per_kg
            vals = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
            vals = [v for v in vals if v and v > 0]
            med = median(vals) if vals else rows[0].price
            return {
                "product": product, "county": county, "market": getattr(rows[0], "market_name", "") or market or "",
                "price": round(med, 2), "price_per_kg": round(med, 2),
                "price_range": [round(min(vals), 2), round(max(vals), 2)] if vals else [],
                "n_prices": len(vals), "confidence": "MEDIUM" if len(vals) >= 5 else "LOW",
                "recommendation": "Check Price Oracle before buying",
                "why": f"Median of {len(vals)} prices in last 14-30 days",
            }
        except Exception as e:
            return {"product": product, "county": county, "price": None, "verdict": "ERROR", "why": str(e)}

    def get_price_decision(self, product: str, county: str, offer_price: float | None = None, qty: float = 1.0) -> dict:
        """Quote + BUY / NEGOTIATE / WAIT verdict vs offer price."""
        q = self.get_price_quote(product, county, qty=qty)
        if q.get("price") is None or offer_price is None:
            return {**q, "decision": "NO_DATA", "verdict": "NO_DATA"}
        diff = round((offer_price - q["price"]) / q["price"] * 100, 1) if q["price"] else 0
        if diff > 5:
            verdict, rec = "OVERPRICED", "DO NOT PAY - negotiate down or walk away"
        elif diff < -5:
            verdict, rec = "GOOD_DEAL", "BUY - below market median"
        else:
            verdict, rec = "FAIR", "FAIR - pay if you need it now"
        return {**q, "offer_price": offer_price, "diff_pct": diff, "decision": verdict, "verdict": verdict, "recommendation": rec}

    def landed_cost(self, req: LandedCostRequest):
        return calculators.calculate_landed_cost(req)

    def arbitrage(self, commodity_code: str, min_margin_pct: float = 8.0):
        return calculators.find_arbitrage_opportunities(self.db, commodity_code, min_margin_pct)

    def forecast(self, commodity_code: str, days: int = 30):
        return forecast.simple_seasonal_forecast(self.db, commodity_code, days)

    def forecast_full(self, product: str, county: str, days: int = 30):
        try:
            return forecast.forecast_price(self.db, product, county, days)
        except Exception:
            return self.forecast(product, days)

    def basket_index(self):
        return basket.calculate_basket_index(self.db)

    def basket(self, county: str | None = None):
        try:
            return basket.basket_snapshot(self.db, county=county)
        except Exception:
            return self.basket_index()

    # --- Alerts ---
    def check_alerts(self):
        if not self.user_id:
            return []
        return alerts.check_user_alerts(self.db, self.user_id)

    def create_alert(self, product: str, county: str, condition: str, threshold: float):
        if not self.user_id:
            raise ValueError("user_id required")
        return alerts.create_alert(self.db, self.user_id, product, county, condition, threshold, tenant_id=self.tenant_id)

    def list_alerts(self):
        if not self.user_id:
            return []
        return alerts.list_alerts(self.db, self.user_id)

    # --- Suppliers ---
    def supplier_scorecard(self, supplier_id: int):
        return suppliers.get_supplier_scorecard(self.db, supplier_id)

    def rank_suppliers(self, county: str, product: str | None = None, limit: int = 10):
        return suppliers.rank_suppliers(self.db, county, product, limit)

    # --- Production ---
    def guide(self, product: str):
        from .production import get_guide
        return get_guide(product)

    def input_calc(self, product: str, qty: float):
        from .production import input_calc
        return input_calc(product, qty)

    def timeline(self, product: str):
        from .production import timeline_alerts
        return timeline_alerts(product)

    # --- Consortium / Peer ---
    def consortium_benchmark(self, product: str, county: str, member_prices: list[float]):
        from .consortium import consortium_benchmark_live
        return consortium_benchmark_live(self.db, product, county, member_prices)

    def peer_benchmark(self, product: str, county: str, your_price: float):
        from .peer_benchmark import peer_benchmark_live
        return peer_benchmark_live(self.db, product, county, your_price)

    def forward_curve(self, product: str, spot: float, months: int = 3):
        from .peer_benchmark import forward_curve_for_product
        return forward_curve_for_product(product, spot, months)

    def quality_adjusted(self, base_price: float, moisture_pct: float = 14, aflatoxin_ppb: float = 10, grade: str = "A"):
        from .peer_benchmark import quality_adjusted_price
        return quality_adjusted_price(base_price, moisture_pct, aflatoxin_ppb, grade)

    # --- Decision Log ---
    def log_decision(self, product: str, county: str, question: str, recommendation: str, data_used="", reasoning=""):
        from .decision_log import log_decision
        return log_decision(self.db, self.tenant_id, str(self.user_id or ""), product, county, question, recommendation, data_used, reasoning)

    def list_decisions(self, product: str | None = None):
        from .decision_log import list_decisions
        return list_decisions(self.db, self.tenant_id, user_id=str(self.user_id or ""), product=product)

    # --- One-call answer for WhatsApp / chat ---
    def answer(self, product: str, county: str, offer_price: float | None = None, qty: float = 1.0) -> dict:
        """Quote + decision + guide + forecast in one dict for chat."""
        dec = self.get_price_decision(product, county, offer_price, qty)
        guide = self.guide(product)
        try:
            fc = self.forecast_full(product, county, days=30)
        except Exception:
            fc = {}
        # Log it
        try:
            self.log_decision(product, county, f"Price of {product} in {county}?", dec.get("recommendation", ""), data_used=dec, reasoning=dec.get("why", ""))
        except Exception:
            pass
        return {
            "quote": dec,
            "guide": {"overview": guide.get("overview"), "market_timing": guide.get("market_timing"), "stages": guide.get("stages")},
            "forecast": fc,
            "message": self._format_answer(product, county, dec, guide),
        }

    def _format_answer(self, product: str, county: str, dec: dict, guide: dict) -> str:
        if dec.get("price") is None:
            return f"No price for {product} in {county} yet. Ask again tomorrow or check another county."
        price = dec["price"]
        unit = dec.get("unit") or "bag"
        verdict = dec.get("verdict", "")
        timing = guide.get("market_timing", "")
        return (
            f"{product.title()} in {county}: KES {price:,.0f}/{unit} "
            f"(range {dec.get('price_range')}, {dec.get('n_prices', 0)} prices, {dec.get('confidence')} confidence). "
            f"Verdict: {verdict} - {dec.get('recommendation', '')}. {timing}"
        )
