from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import Optional

# --- Adjust these 2 to your project ---
# If you don't have them, use the fallbacks below:
try:
    from app.db.session import get_db
except ImportError:
    from app.core.database import get_db  # fallback
try:
    from app.core.security import get_current_user
except ImportError:
    def get_current_user():  # dev fallback - replace in prod
        class U: id = 1; role = "admin"
        return U()
try:
    from app.core.database import get_db
except ImportError:
    try:
        from app.db.session import get_db
    except ImportError:
        from app.db.database import get_db

from .service import PriceOracleService
from .schemas import (
    FairPriceRequest, FairPriceResponse,
    LandedCostRequest, LandedCostResponse,
    ArbitrageOpportunity, AlertRuleCreate,
)
from .permissions import require_role, PriceOracleRole
from .exports import export_prices_csv, export_prices_excel, export_decisions_csv
from .live import get_latest_prices
from . import seed

router = APIRouter(prefix="/pricing", tags=["Price Oracle"])

def get_service(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
) -> PriceOracleService:
    return PriceOracleService(db, user_id=getattr(current_user, "id", None),
                              tenant_id=getattr(current_user, "tenant_id", "public"))

@router.get("/health")
def health():
    return {"status": "ok", "module": "price_oracle"}

# --- Core ---
@router.post("/fair-price", response_model=FairPriceResponse)
def fair_price(
    req: FairPriceRequest,
    service: PriceOracleService = Depends(get_service),
    _=Depends(require_role(PriceOracleRole.VIEWER, PriceOracleRole.BUYER, PriceOracleRole.ADMIN)),
):
    return service.fair_price(req)

@router.post("/landed-cost", response_model=LandedCostResponse)
def landed_cost(req: LandedCostRequest, service: PriceOracleService = Depends(get_service)):
    return service.landed_cost(req)

@router.get("/quote")
def quote(product: str, county: str, offer_price: float | None = None,
          service: PriceOracleService = Depends(get_service)):
    return service.get_price_decision(product, county, offer_price)

@router.get("/answer")
def answer(product: str, county: str, offer_price: float | None = None,
           service: PriceOracleService = Depends(get_service)):
    return service.answer(product, county, offer_price)

# --- Arbitrage / Forecast / Basket ---
@router.get("/arbitrage/{commodity_code}", response_model=list[ArbitrageOpportunity])
def arbitrage(
    commodity_code: str,
    min_margin_pct: float = Query(8.0, ge=0),
    service: PriceOracleService = Depends(get_service),
):
    res = service.arbitrage(commodity_code, min_margin_pct)
    opps = res.get("opportunities", []) if isinstance(res, dict) else res
    # Normalise to ArbitrageOpportunity shape
    out = []
    for o in opps:
        out.append({
            "commodity_code": commodity_code,
            "buy_market": o.get("buy_county", ""), "sell_market": o.get("sell_county", ""),
            "buy_price": o.get("buy_price_per_kg", 0), "sell_price": o.get("sell_price_per_kg", 0),
            "margin_pct": o.get("margin_pct", 0), "margin_per_unit": round((o.get("sell_price_per_kg", 0) - o.get("buy_price_per_kg", 0)), 2),
        })
    return out

@router.get("/forecast/{commodity_code}")
def get_forecast(
    commodity_code: str,
    days: int = Query(30, ge=7, le=90),
    county: str | None = None,
    service: PriceOracleService = Depends(get_service),
):
    return service.forecast_full(commodity_code, county or "", days)

@router.get("/basket-index")
def basket_index(service: PriceOracleService = Depends(get_service)):
    return service.basket_index()

@router.get("/basket")
def basket(county: str | None = None, service: PriceOracleService = Depends(get_service)):
    return service.basket(county)

# --- Live / Export ---
@router.get("/live/{commodity_code}")
def live_prices(
    commodity_code: str,
    market_code: Optional[str] = None,
    county: Optional[str] = None,
    db: Session = Depends(get_db),
):
    prices = get_latest_prices(db, commodity_code, county=county, market=market_code)
    return [{
        "id": p.id, "product": p.product, "market": p.market_name, "county": p.county,
        "price": p.price, "price_per_kg": p.price_per_kg, "unit": p.unit,
        "price_date": p.price_date.isoformat() if p.price_date else "", "source": p.source_name or p.source,
        "verified": p.is_verified, "confidence": p.confidence,
    } for p in prices]

@router.get("/export/csv/{commodity_code}")
def export_csv(
    commodity_code: str,
    db: Session = Depends(get_db),
    _=Depends(require_role(PriceOracleRole.BUYER, PriceOracleRole.ADMIN)),
):
    prices = get_latest_prices(db, commodity_code, days_back=30)
    return export_prices_csv(prices)

@router.get("/export/excel/{commodity_code}")
def export_excel(commodity_code: str, db: Session = Depends(get_db),
                 _=Depends(require_role(PriceOracleRole.BUYER, PriceOracleRole.ADMIN))):
    prices = get_latest_prices(db, commodity_code, days_back=30)
    return export_prices_excel(prices)

# --- Alerts / Decisions / Suppliers / Guides ---
@router.post("/alerts")
def create_alert(payload: AlertRuleCreate, service: PriceOracleService = Depends(get_service)):
    return service.create_alert(payload.product, payload.county, payload.condition, payload.threshold)

@router.get("/alerts")
def list_alerts(service: PriceOracleService = Depends(get_service)):
    return service.list_alerts()

@router.get("/alerts/check")
def check_alerts(service: PriceOracleService = Depends(get_service)):
    return service.check_alerts()

@router.get("/decisions")
def list_decisions(product: str | None = None, service: PriceOracleService = Depends(get_service)):
    return service.list_decisions(product)

@router.get("/decisions/export")
def export_decisions(service: PriceOracleService = Depends(get_service)):
    return export_decisions_csv(service.list_decisions())

@router.get("/suppliers")
def rank_suppliers(county: str, product: str | None = None, service: PriceOracleService = Depends(get_service)):
    return service.rank_suppliers(county, product)

@router.get("/guide/{product}")
def guide(product: str, service: PriceOracleService = Depends(get_service)):
    return service.guide(product)

@router.get("/peer")
def peer(product: str, county: str, your_price: float, service: PriceOracleService = Depends(get_service)):
    return service.peer_benchmark(product, county, your_price)

@router.get("/consortium")
def consortium(product: str, county: str, member_prices: str, service: PriceOracleService = Depends(get_service)):
    prices = [float(x) for x in member_prices.split(",") if x.strip()]
    return service.consortium_benchmark(product, county, prices)

# --- Seed ---
@router.post("/seed", include_in_schema=False)
def run_seed(db: Session = Depends(get_db)):
    seed.seed_core_data(db)
    return {"status": "seeded"}
