# app/modules/pricing_engine/live.py
# REAL sources only. No invented prices. If fetch fails -> no_live_data.
import re
import requests
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup
from sqlmodel import Session, select

try:
    from app.core.db import engine
except Exception:
    from app.modules.database import engine  # fallback

from app.modules.pricing_engine.models import ProductPrice

KAMIS_URL = "https://kamis.kilimo.go.ke/site/market"
WRSC_URL = "https://wrsc.go.ke/weekly-market-analysis/"
HEADERS = {"User-Agent": "EvidLens-PriceOracle/1.0 (+https://evidlens.app)"}

def _num(s):
    if not s:
        return None
    m = re.search(r"([\d,]+\.?\d*)", str(s))
    return float(m.group(1).replace(",", "")) if m else None

def _parse_date(s):
    if not s:
        return None
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None

def _parse_kamis(html: str):
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        tds = [t.get_text(" ", strip=True) for t in tr.find_all("td")]
        if len(tds) < 5:
            continue
        if "Commodity" in tds[0] or "Market" in tds[0]:
            continue
        try:
            if len(tds) >= 7:
                commodity, market, wholesale, retail, county, date_s = tds[0], tds[2], tds[3], tds[4], tds[5], tds[6]
            else:
                commodity, market, wholesale, retail, county, date_s = tds[0], tds[1], tds[2], tds[3], tds[4], tds[5]
            w, r = _num(wholesale), _num(retail)
            if not w and not r:
                continue
            obs = _parse_date(date_s)
            rows.append({
                "product": commodity.strip(),
                "market": market.strip(),
                "wholesale_kes": w,
                "retail_kes": r,
                "county": county.strip(),
                "observed_date": obs,
                "source": "KAMIS",
                "source_url": KAMIS_URL,
            })
        except Exception:
            continue
    return rows

def _freshness(obs, now):
    if not obs:
        return "unknown"
    age = (now - obs).days
    if age <= 1:
        return "live"
    if age <= 7:
        return "stale"
    return "old"

def sync_kamis() -> dict:
    try:
        resp = requests.get(KAMIS_URL, headers=HEADERS, timeout=12)
        resp.raise_for_status()
        html_len = len(resp.text or "")
        rows = _parse_kamis(resp.text)
        rows = rows[:500]
    except Exception as e:
        return {"status": "fetch_failed", "source": "KAMIS", "error": str(e), "inserted": 0, "updated": 0, "html_len": 0}
    if not rows:
        return {"status": "fetch_failed", "source": "KAMIS", "error": "No rows parsed - KAMIS layout may have changed or page needs JS", "inserted": 0, "updated": 0, "html_len": html_len}
    inserted = updated = 0
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        for r in rows:
            price = r["retail_kes"] or r["wholesale_kes"]
            if not price:
                continue
            q = select(ProductPrice).where(
                ProductPrice.product_name == r["product"],
                ProductPrice.market == r["market"],
                ProductPrice.county == r["county"],
            )
            if r["observed_date"]:
                q = q.where(ProductPrice.observed_date == r["observed_date"])
            existing = db.exec(q).first()
            freshness = _freshness(r["observed_date"], now)
            if existing:
                existing.wholesale_kes = r["wholesale_kes"]
                existing.retail_kes = r["retail_kes"]
                existing.price_kes = price
                existing.freshness = freshness
                existing.fetched_at = now
                existing.source = "KAMIS"
                existing.source_url = KAMIS_URL
                updated += 1
            else:
                db.add(ProductPrice(
                    product_name=r["product"], price_kes=price,
                    market=r["market"], county=r["county"],
                    wholesale_kes=r["wholesale_kes"], retail_kes=r["retail_kes"],
                    observed_date=r["observed_date"], source="KAMIS",
                    source_url=KAMIS_URL, freshness=freshness,
                    fetched_at=now, unit="kg", unit_qty_kg=1.0,
                ))
                inserted += 1
        db.commit()
    return {"status": "ok", "source": "KAMIS", "inserted": inserted, "updated": updated, "total_rows": len(rows), "html_len": html_len}

def migrate_product_price_table():
    """Add ALL columns the ProductPrice model expects. Safe to run every deploy."""
    from sqlalchemy import text
    with engine.connect() as conn:
        for col in [
            "ADD COLUMN IF NOT EXISTS product_name VARCHAR",
            "ADD COLUMN IF NOT EXISTS brand VARCHAR",
            "ADD COLUMN IF NOT EXISTS price_kes FLOAT",
            "ADD COLUMN IF NOT EXISTS unit VARCHAR",
            "ADD COLUMN IF NOT EXISTS unit_qty_kg FLOAT DEFAULT 1.0",
            "ADD COLUMN IF NOT EXISTS outlet_id INTEGER",
            "ADD COLUMN IF NOT EXISTS county VARCHAR",
            "ADD COLUMN IF NOT EXISTS subcounty VARCHAR",
            "ADD COLUMN IF NOT EXISTS market VARCHAR",
            "ADD COLUMN IF NOT EXISTS wholesale_kes FLOAT",
            "ADD COLUMN IF NOT EXISTS retail_kes FLOAT",
            "ADD COLUMN IF NOT EXISTS observed_date TIMESTAMP",
            "ADD COLUMN IF NOT EXISTS supply_volume FLOAT",
            "ADD COLUMN IF NOT EXISTS freshness VARCHAR DEFAULT 'unknown'",
            "ADD COLUMN IF NOT EXISTS is_verified BOOLEAN DEFAULT FALSE",
            "ADD COLUMN IF NOT EXISTS source VARCHAR",
            "ADD COLUMN IF NOT EXISTS source_url TEXT",
            "ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()",
            "ADD COLUMN IF NOT EXISTS fetched_at TIMESTAMP",
        ]:
            try:
                conn.execute(text(f"ALTER TABLE product_price {col}"))
                conn.commit()
            except Exception:
                conn.rollback()
    return {"migrated": True}

def delete_fake_seed():
    with Session(engine) as db:
        fake = db.exec(select(ProductPrice).where(ProductPrice.observed_date == None)).all()
        for f in fake:
            db.delete(f)
        db.commit()
        return {"deleted_fake": len(fake)}

def refresh_freshness():
    now = datetime.now(timezone.utc)
    with Session(engine) as db:
        rows = db.exec(select(ProductPrice)).all()
        for r in rows:
            r.freshness = _freshness(r.observed_date, now)
        db.commit()
        return {"refreshed": len(rows)}
