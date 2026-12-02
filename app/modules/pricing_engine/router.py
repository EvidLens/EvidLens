from fastapi import APIRouter, Depends, Query, Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlmodel import Session, select
from typing import Optional

from app.modules.database import get_session
from app.modules.pricing_engine.service import (
    get_price_oracle_data, search_market, get_dashboard_stats,
    get_forecast, get_compare, calc_margin, check_plan, create_alert, check_alerts,
)
from app.modules.pricing_engine.models import ProductPrice

router = APIRouter(prefix="/market/prices", tags=["Price Oracle"])
templates = Jinja2Templates(directory="app/templates")

# Dashboard links to /market/prices, not /market/prices/page
@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def price_oracle_home(request: Request):
    return templates.TemplateResponse("price_oracle.html", {"request": request, "current_plan": "TRIAL"})

@router.get("/page", response_class=HTMLResponse)
def price_oracle_page(request: Request):
    return templates.TemplateResponse("price_oracle.html", {"request": request, "current_plan": "TRIAL"})

@router.get("/api/search")
def api_search(q: str = Query(""), sector: str = Query(""), county: str = Query(""), db: Session = Depends(get_session)):
    return search_market(db, q, sector, county)

@router.get("/api/oracle")
def api_oracle(product: str, county: Optional[str] = None, subcounty: Optional[str] = None, db: Session = Depends(get_session)):
    # NEVER return HTML 500. Auto-migrate + retry once, else return JSON no_live_data
    try:
        return get_price_oracle_data(db, product, county, subcounty)
    except Exception as e:
        err = str(e)
        if "does not exist" in err or "UndefinedColumn" in err or "column" in err.lower():
            try:
                from app.modules.pricing_engine.live import migrate_product_price_table
                migrate_product_price_table()
                db2 = next(get_session())
                try:
                    return get_price_oracle_data(db2, product, county, subcounty)
                finally:
                    try: db2.close()
                    except Exception: pass
            except Exception as e2:
                return {"status": "no_live_data", "product": product, "county": county or "Kenya", "warning": f"DB migrating, try again in 10s. ({e2})", "freshness": "none"}
        return {"status": "no_live_data", "product": product, "county": county or "Kenya", "warning": f"Could not load price: {err}", "freshness": "none"}

@router.get("/api/stats")
def api_stats(db: Session = Depends(get_session)):
    return get_dashboard_stats(db)

@router.get("/price")
def price(product: str = Query(...), county: str = Query("Kenya"), subcounty: Optional[str] = Query(None), db: Session = Depends(get_session)):
    try:
        return get_price_oracle_data(db, product, county, subcounty)
    except Exception as e:
        return {"status": "no_live_data", "product": product, "county": county, "warning": str(e), "freshness": "none"}

@router.get("/price-gated")
def price_gated(product: str = Query(...), county: str = Query("Kenya"), plan: str = Query("TRIAL"), db: Session = Depends(get_session)):
    try:
        base = get_price_oracle_data(db, product, county)
    except Exception as e:
        return {"status": "no_live_data", "product": product, "county": county, "warning": str(e)}
    if plan.upper() == "TRIAL":
        return {"product": base.get("product"), "county": base.get("county"), "today_price_kes": base.get("today_price_kes"), "status": base.get("status"), "warning": base.get("warning"), "freshness": base.get("freshness"), "observed_date": base.get("observed_date"), "source": base.get("source"), "upgrade": "BASIC for 30-day avg, PRO for forecast + compare + margin"}
    return base

@router.get("/forecast")
def forecast(product: str = Query(...), county: str = Query("Kenya"), plan: str = Query("TRIAL"), db: Session = Depends(get_session)):
    if not check_plan(plan, "can_forecast"):
        return {"error": "Forecast needs PRO", "required_plan": "PRO", "your_plan": plan}
    return get_forecast(db, product, county)

@router.get("/compare")
def compare(product: str = Query(...), counties: str = Query("Nairobi,Kiambu,Kirinyaga,Nyeri,Kenya"), plan: str = Query("TRIAL"), db: Session = Depends(get_session)):
    if not check_plan(plan, "can_compare"):
        return {"error": "Compare needs PRO", "required_plan": "PRO", "your_plan": plan}
    return get_compare(db, product, counties)

@router.get("/margin")
def margin(
    product: str = Query(...),
    county: str = Query("Kenya"),
    buy_price_kes: float = Query(...),
    sell_price_kes: float = Query(...),
    quantity: float = Query(1),
    transport_kes: float = Query(0),
    other_cost_kes: float = Query(0),
    plan: str = Query("TRIAL"),
    db: Session = Depends(get_session),
):
    if not check_plan(plan, "can_margin"):
        return {"error": "Margin calculator needs PRO", "required_plan": "PRO", "your_plan": plan}
    return calc_margin(product, county, buy_price_kes, sell_price_kes, quantity, transport_kes, other_cost_kes)

@router.post("/alert")
def create_price_alert(product: str = Query(...), county: str = Query("Kenya"), target_price_kes: float = Query(...), direction: str = Query("below"), plan: str = Query("TRIAL"), db: Session = Depends(get_session)):
    if not check_plan(plan, "can_alert"):
        return {"error": "Price Alerts need ENTERPRISE", "required_plan": "ENTERPRISE", "your_plan": plan}
    return create_alert(db, product, county, target_price_kes, direction)

@router.get("/alerts/check")
def check_price_alerts(product: str = Query(...), county: str = Query("Kenya"), db: Session = Depends(get_session)):
    return {"triggered": check_alerts(db, product, county)}

@router.get("/sync-kamis")
def sync_kamis_route():
    from app.modules.pricing_engine.live import sync_kamis, migrate_product_price_table
    migrate_product_price_table()
    return sync_kamis()

@router.get("/delete-fake")
def delete_fake_route():
    from app.modules.pricing_engine.live import delete_fake_seed
    return delete_fake_seed()

@router.get("/migrate")
def migrate_route():
    from app.modules.pricing_engine.live import migrate_product_price_table
    return migrate_product_price_table()

@router.get("/refresh-freshness")
def refresh_freshness_route():
    from app.modules.pricing_engine.live import refresh_freshness
    return refresh_freshness()

@router.get("/sync-real")
def sync_real(db: Session = Depends(get_session)):
    from app.core.models import MarketMetric, KenyaLensBusiness
    from app.modules.pricing_engine.models import Competitor
    metrics = db.exec(select(MarketMetric).limit(500)).all()
    businesses = db.exec(select(KenyaLensBusiness).limit(500)).all()
    inserted_price = 0
    for m in metrics:
        if not m.product or not m.avg_price_kes:
            continue
        exists = db.exec(select(ProductPrice).where(ProductPrice.product_name == m.product, ProductPrice.county == (m.county or "Nairobi"))).first()
        if not exists:
            obs = getattr(m, "created_at", None)
            db.add(ProductPrice(
                product_name=m.product, price_kes=float(m.avg_price_kes),
                county=m.county or "Nairobi", unit="kg", unit_qty_kg=1.0,
                source="MarketMetric", source_url=getattr(m, "source_url", None) or getattr(m, "url", None),
                observed_date=obs, freshness="old",
            ))
            inserted_price += 1
    inserted_comp = 0
    for b in businesses:
        exists = db.exec(select(Competitor).where(Competitor.name == b.name)).first()
        if not exists:
            db.add(Competitor(name=b.name, sector=getattr(b, "sector", None) or "General", county=getattr(b, "county", None) or "Nairobi", lat=getattr(b, "lat", None) or 0, lng=getattr(b, "lng", None) or 0))
            inserted_comp += 1
    try:
        db.commit()
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        return {"error": str(e), "product_price_inserted": 0, "competitor_inserted": 0}
    return {"product_price_inserted": inserted_price, "competitor_inserted": inserted_comp}
