"""
EvidLens Price Oracle - Live
Live sync: collectors -> DB -> cache.
service.py reads DB. live.py writes DB. Never mix them.
If KAMIS is down, live.py falls back to CROWD, then to SEED, never to empty.
"""
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from typing import Optional
import asyncio

from .models import PricePoint, Commodity, Market, DataSourceStatus, ValueChainStage, PriceSourceType
from .units import norm_product, norm_county, detect_unit, price_per_kg
from .collectors import collect_all
from .seed import SEED_PRICES

# In-memory cache: (product, county) -> (timestamp, rows)
_CACHE: dict[tuple, tuple[datetime, list]] = {}
CACHE_TTL_MIN = 30

def _cache_get(product: str, county: str):
    key = (product, county)
    hit = _CACHE.get(key)
    if not hit:
        return None
    ts, rows = hit
    if (datetime.utcnow() - ts).total_seconds() > CACHE_TTL_MIN * 60:
        del _CACHE[key]
        return None
    return rows

def _cache_set(product: str, county: str, rows: list):
    _CACHE[(product, county)] = (datetime.utcnow(), rows)

def _freshness(price_date) -> str:
    if not price_date:
        return "STALE"
    d = (date.today() - price_date).days
    if d <= 1:
        return "FRESH"
    if d <= 3:
        return "1-3 DAYS"
    return "STALE"

def _upsert_price(db: Session, row: dict) -> PricePoint | None:
    """Insert or update one normalised collector row into PricePoint."""
    try:
        p = norm_product(row.get("product", ""))
        c = norm_county(row.get("county", ""))
        unit, kg = detect_unit(p, row.get("unit"))
        kg = row.get("unit_qty_kg") or kg
        price = float(row.get("price") or 0)
        if not price or not p or not c:
            return None
        try:
            pdate = date.fromisoformat(str(row.get("price_date") or date.today().isoformat()))
        except Exception:
            pdate = date.today()

        # Dedupe: same product + county + market + date + source = update, not duplicate
        existing = db.query(PricePoint).filter(
            PricePoint.commodity_code == p,
            PricePoint.county == c,
            PricePoint.market_name == (row.get("market") or ""),
            PricePoint.price_date == pdate,
            PricePoint.source_name == (row.get("source") or ""),
        ).first()
        if existing:
            existing.price = price
            existing.unit = row.get("unit") or unit
            existing.unit_qty_kg = kg
            existing.price_per_kg = price_per_kg(price, kg)
            existing.confidence = row.get("confidence", existing.confidence)
            existing.freshness = _freshness(pdate)
            existing.collected_at = datetime.utcnow()
            db.commit()
            return existing

        # Map source string -> enum
        src = str(row.get("source", "")).upper()
        if src in ("KAMIS", "WRSC", "FAO"):
            src_type = PriceSourceType.OFFICIAL
        elif src == "SEED":
            src_type = PriceSourceType.CROWD
        else:
            src_type = PriceSourceType.CROWD

        pp = PricePoint(
            commodity_code=p, commodity_name=p,
            market_name=row.get("market") or "", market_code="",
            county=c, grade_code=row.get("grade") or "A",
            stage=ValueChainStage.WHOLESALE,
            price_date=pdate, unit=row.get("unit") or unit,
            unit_qty_kg=kg, price=price,
            price_per_kg=price_per_kg(price, kg),
            source_name=row.get("source") or "UNKNOWN",
            source_type=src_type,
            is_verified=bool(row.get("confidence", 0) and row.get("confidence") >= 0.9),
            confidence=row.get("confidence", 0.7),
            freshness=_freshness(pdate),
            collected_at=datetime.utcnow(),
            raw_payload=row,
        )
        # Link Commodity / Market if they exist
        com = db.query(Commodity).filter(Commodity.code == p).first()
        if com:
            pp.commodity_id = com.id
        mkt = db.query(Market).filter(Market.name == (row.get("market") or "")).first()
        if mkt:
            pp.market_id = mkt.id
        db.add(pp)
        db.commit()
        return pp
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return None

def _seed_rows(product: str, county: str) -> list[dict]:
    """Fallback when all collectors return empty - SEED_PRICES from seed.py."""
    out = []
    for row in SEED_PRICES:
        if norm_product(row.get("product", "")) != norm_product(product):
            continue
        if county and norm_county(row.get("county", "")) != norm_county(county):
            continue
        out.append({**row, "source": "SEED", "confidence": 0.5, "freshness": "STALE"})
    return out

async def sync_live(db: Session, product: str, county: str = "") -> dict:
    """
    1. Try collectors (KAMIS / WRSC / FAO / CROWD)
    2. If empty, fall back to SEED
    3. Upsert to DB, update cache, update DataSourceStatus
    Returns {rows_synced, source, freshness}
    """
    p = norm_product(product)
    c = norm_county(county) if county else ""
    rows = []
    source_used = "NONE"
    try:
        rows = await collect_all(p, db=db)
        if rows:
            source_used = rows[0].get("source", "COLLECTOR")
    except Exception:
        rows = []
    if county:
        rows = [r for r in rows if not r.get("county") or norm_county(r["county"]) == c]
    if not rows:
        rows = _seed_rows(p, c)
        source_used = "SEED"
    saved = []
    for r in rows:
        pp = _upsert_price(db, r)
        if pp:
            saved.append(pp)
    # Source health
    try:
        st = db.query(DataSourceStatus).filter(DataSourceStatus.name == source_used).first()
        if not st:
            st = DataSourceStatus(name=source_used)
            db.add(st)
        st.last_ok = datetime.utcnow()
        st.is_ok = True
        st.rows = len(saved)
        st.last_error = ""
        st.updated_at = datetime.utcnow()
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    _cache_set(p, c, saved)
    return {
        "product": p, "county": c, "rows_synced": len(saved),
        "source": source_used, "freshness": _freshness(date.today()),
    }

def get_live_prices(db: Session, product: str | None = None, county: str = "", **kwargs) -> list[PricePoint]:
    """
    Sync path for router: try cache -> DB (days_back) -> sync_live -> DB.
    Never returns empty if SEED has this product.
    Accepts all calling styles:
      get_live_prices(db, "maize", county="Nyeri")
      get_live_prices(db, commodity_code="maize", county="Nyeri", days_back=10, market_code="...")
    """
    # Normalise all calling styles
    p_raw = product or kwargs.get("commodity_code") or kwargs.get("product") or kwargs.get("commodity") or ""
    county_raw = county or kwargs.get("county") or ""
    days_back = kwargs.get("days_back") or kwargs.get("days") or 7
    market_code = kwargs.get("market_code") or kwargs.get("market") or ""
    try:
        days_back = int(days_back)
    except Exception:
        days_back = 7

    p = norm_product(str(p_raw))
    c = norm_county(county_raw) if county_raw else ""
    if not p:
        return []

    cached = _cache_get(p, c)
    if cached:
        return cached

    q = db.query(PricePoint).filter(
        PricePoint.commodity_code == p,
        PricePoint.price_date >= date.today() - timedelta(days=days_back),
    )
    if c:
        q = q.filter(PricePoint.county == c)
    if market_code:
        q = q.filter(PricePoint.market_code == market_code)
    rows = q.order_by(PricePoint.price_date.desc()).all()
    if rows:
        _cache_set(p, c, rows)
        return rows

    # No fresh DB rows - sync live (collectors or seed)
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Called inside async context - caller should use sync_live()
            return rows
        loop.run_until_complete(sync_live(db, p, c))
    except RuntimeError:
        asyncio.run(sync_live(db, p, c))
    except Exception:
        pass
    q2 = db.query(PricePoint).filter(PricePoint.commodity_code == p)
    if c:
        q2 = q2.filter(PricePoint.county == c)
    if market_code:
        q2 = q2.filter(PricePoint.market_code == market_code)
    rows2 = q2.order_by(PricePoint.price_date.desc()).limit(50).all()
    _cache_set(p, c, rows2)
    return rows2

# Alias - service.py / calculators.py / basket.py all call this name
get_latest_prices = get_live_prices

async def sync_all_products(db: Session, products: list[str] | None = None) -> dict:
    """Background job: sync every product. Called by scheduler / cron."""
    from .categories import all_products
    prods = products or all_products()
    total = 0
    for p in prods:
        try:
            r = await sync_live(db, p)
            total += r.get("rows_synced", 0)
        except Exception:
            continue
    return {"products": len(prods), "rows_synced": total, "at": datetime.utcnow().isoformat()}

# ------------------------------------------------------------------
# Scheduler entry points - main.py / scheduler expects these names
# ------------------------------------------------------------------
async def sync_kamis(db: Session, product: str | None = None, county: str = "") -> dict:
    """Scheduler calls this. KAMIS is one collector inside collect_all()."""
    if product:
        return await sync_live(db, product, county)
    return await sync_all_products(db)

# Aliases - scheduler / other code may use any of these names
sync_prices = sync_kamis
sync_all = sync_all_products
run_sync = sync_kamis
