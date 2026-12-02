# app/modules/pricing_engine/live.py
# FULL FINAL — CORRECTED v3 — KAMIS + WRSC fallback + real units (bag vs kg)
# NOTE: helpers ONLY. No @router routes here.
# router.py owns /market/prices/sync-kamis and imports:
#   sync_kamis, sync_wrsc, migrate_product_price_table, sync_all
from sqlmodel import Session
from datetime import datetime, timezone, date
import re
import traceback

import requests
from bs4 import BeautifulSoup

from app.modules.pricing_engine.models import ProductPrice

# Keep router object so `from live import router` never breaks, but NO routes here
from fastapi import APIRouter
router = APIRouter()

KAMIS_URL = "https://kamis.kilimo.go.ke/site/market"
WRSC_URL = "https://wrsc.go.ke/weekly-market-analysis/"

# KAMIS is slow / blocks datacenter IPs sometimes. 12s + 1 retry, then WRSC.
KAMIS_TIMEOUT = 12
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-KE,en;q=0.9",
}

# ---------------------------------------------------------
# UNITS — THIS IS THE FIX FOR "per kg or bag?"
# KAMIS / WRSC list most staples per BAG, not per kg.
# Never assume kg. If we know the bag weight, store it.
# unit_qty_kg = how many kg in 1 unit. None = unknown.
# ---------------------------------------------------------
UNIT_DEFAULTS = {
    "maize": ("bag", 90.0),
    "maize flour": ("bag", 90.0),
    "potato": ("bag", 50.0),
    "potatoes": ("bag", 50.0),
    "irish potato": ("bag", 50.0),
    "beans": ("bag", 90.0),
    "dry beans": ("bag", 90.0),
    "rice": ("bag", 50.0),
    "wheat": ("bag", 90.0),
    "sorghum": ("bag", 90.0),
    "millet": ("bag", 90.0),
    "onion": ("bag", 50.0),
    "onions": ("bag", 50.0),
    "cabbage": ("bag", 50.0),
    "tomato": ("crate", 50.0),
    "tomatoes": ("crate", 50.0),
    "carrot": ("bag", 50.0),
    "carrots": ("bag", 50.0),
    "banana": ("bunch", None),
    "bananas": ("bunch", None),
    "sukuma wiki": ("bunch", None),
    "kale": ("bunch", None),
}

PRODUCT_ALIASES = {
    "potato": "potato",
    "potatoes": "potato",
    "irish potato": "potato",
    "maize": "maize",
    "corn": "maize",
    "beans": "beans",
    "dry beans": "beans",
    "carrot": "carrots",
    "carrots": "carrots",
    "tomato": "tomatoes",
    "tomatoes": "tomatoes",
    "onion": "onions",
    "onions": "onions",
}

def _norm_product(p: str) -> str:
    p = (p or "").strip().lower()
    p = re.sub(r"\s+", " ", p)
    return PRODUCT_ALIASES.get(p, p)

def _norm_county(c: str) -> str:
    c = (c or "").strip()
    c = re.sub(r"\s+", " ", c)
    return c.title() if c else ""

def _parse_price(raw) -> float | None:
    if raw is None:
        return None
    s = str(raw).replace(",", "").replace("KES", "").replace("Ksh", "").replace("KSh", "").strip()
    s = re.sub(r"[^\d.]", "", s)
    if not s:
        return None
    try:
        v = float(s)
        return v if v > 0 else None
    except Exception:
        return None

def _detect_unit(product: str, raw_unit: str | None) -> tuple[str, float | None]:
    """Return (unit, unit_qty_kg). Never fake 1.0 kg."""
    ru = (raw_unit or "").strip().lower()
    if "kg" in ru and "bag" not in ru and "crate" not in ru and "bunch" not in ru:
        m = re.search(r"(\d+(?:\.\d+)?)\s*kg", ru)
        if m:
            return ("kg", float(m.group(1)))
        return ("kg", 1.0)
    if "bag" in ru:
        m = re.search(r"(\d+(?:\.\d+)?)\s*kg", ru)
        if m:
            return ("bag", float(m.group(1)))
        d = UNIT_DEFAULTS.get(_norm_product(product))
        return ("bag", d[1] if d else None)
    if "crate" in ru:
        m = re.search(r"(\d+(?:\.\d+)?)\s*kg", ru)
        if m:
            return ("crate", float(m.group(1)))
        d = UNIT_DEFAULTS.get(_norm_product(product))
        return ("crate", d[1] if d else None)
    if "bunch" in ru:
        return ("bunch", None)
    if "piece" in ru or "pc" in ru:
        return ("piece", None)
    d = UNIT_DEFAULTS.get(_norm_product(product))
    if d:
        return d
    return ("as-listed", None)

def _upsert_price(db: Session, product: str, county: str, price: float, unit: str, unit_qty_kg: float | None, source: str, observed: date | None = None):
    """Insert new row. We keep history — never overwrite old price."""
    product = _norm_product(product)
    county = _norm_county(county)
    if not product or not county or not price:
        return None
    row = ProductPrice(
        product=product,
        county=county,
        price_kes=float(price),
        unit=unit,
        unit_qty_kg=unit_qty_kg,
        source=source,
        observed_at=observed or datetime.now(timezone.utc).date(),
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    return row

def _fetch_html(url: str) -> tuple[str, str | None]:
    """Returns (html, error). 1 retry on timeout."""
    last_err = None
    for attempt in range(2):
        try:
            r = requests.get(url, headers=HEADERS, timeout=KAMIS_TIMEOUT)
            if r.status_code == 200 and r.text:
                return r.text, None
            last_err = f"HTTP {r.status_code} len={len(r.text or '')}"
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
    return "", last_err

# ---------------------------------------------------------
# DB HELPER — FIX FOR router.py calling sync_kamis() with no arg
# router.py: sync_kamis()  -> we open our own session
# other code: sync_kamis(db) -> we use caller's session, don't close it
# Returns (session, own_bool)
# ---------------------------------------------------------
def _get_db_or_open(db):
    if db is not None:
        return db, False
    from app.core.db import engine
    return Session(engine), True

# ---------------------------------------------------------
# KAMIS
# ---------------------------------------------------------
def _parse_kamis(html: str) -> list[dict]:
    rows = []
    if not html:
        return rows
    soup = BeautifulSoup(html, "html.parser")
    for table in soup.find_all("table"):
        for tr in table.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            if len(cells) < 3:
                continue
            joined = " ".join(cells).lower()
            if "commodity" in joined or "market" in joined and "price" in joined:
                continue
            price = None
            price_idx = -1
            for i, c in enumerate(cells):
                v = _parse_price(c)
                if v and v >= 10:
                    price = v
                    price_idx = i
                    break
            if not price:
                continue
            product = cells[0] if cells else ""
            county = ""
            unit_raw = ""
            for i, c in enumerate(cells):
                if i == price_idx:
                    continue
                if any(k in c.lower() for k in ["bag", "crate", "kg", "bunch", "piece"]):
                    unit_raw = c
                elif not county and len(c) > 2 and not _parse_price(c):
                    if i != 0:
                        county = c
            if product and county:
                unit, qty = _detect_unit(product, unit_raw)
                rows.append({
                    "product": product,
                    "county": county,
                    "price": price,
                    "unit": unit,
                    "unit_qty_kg": qty,
                    "source": "KAMIS",
                })
    return rows

def sync_kamis(db: Session = None) -> dict:
    db, _own = _get_db_or_open(db)
    try:
        html, err = _fetch_html(KAMIS_URL)
        if err:
            return {"ok": False, "source": "KAMIS", "error": err, "html_len": 0, "inserted": 0}
        rows = _parse_kamis(html)
        inserted = 0
        for r in rows:
            if _upsert_price(db, r["product"], r["county"], r["price"], r["unit"], r["unit_qty_kg"], "KAMIS"):
                inserted += 1
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            return {"ok": False, "source": "KAMIS", "error": f"DB commit: {e}", "html_len": len(html), "inserted": 0}
        return {"ok": True, "source": "KAMIS", "inserted": inserted, "html_len": len(html), "rows_found": len(rows)}
    finally:
        if _own:
            db.close()

# ---------------------------------------------------------
# WRSC — FALLBACK when KAMIS times out / blocks Render
# ---------------------------------------------------------
def _parse_wrsc(html: str) -> list[dict]:
    rows = []
    if not html:
        return rows
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n")
    for table in soup.find_all("table"):
        for tr in table.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            if len(cells) < 3:
                continue
            price = None
            price_idx = -1
            for i, c in enumerate(cells):
                v = _parse_price(c)
                if v and v >= 10:
                    price = v
                    price_idx = i
                    break
            if not price:
                continue
            product = cells[0]
            county = ""
            unit_raw = ""
            for i, c in enumerate(cells):
                if i == price_idx:
                    continue
                if any(k in c.lower() for k in ["bag", "crate", "kg", "bunch"]):
                    unit_raw = c
                elif not county and i != 0 and len(c) > 2:
                    county = c
            if product and county:
                unit, qty = _detect_unit(product, unit_raw)
                rows.append({"product": product, "county": county, "price": price, "unit": unit, "unit_qty_kg": qty, "source": "WRSC"})
    if not rows:
        for line in text.splitlines():
            line = line.strip()
            if len(line) < 8 or len(line) > 120:
                continue
            m = re.match(r"^([A-Za-z ]+?)[\s,\-–]+([A-Za-z ]+?)[\s,\-–]+(?:KES|Ksh|KSh)?\s*([\d,]+(?:\.\d+)?)\s*(per\s+)?(bag|crate|kg|bunch)?", line, re.I)
            if not m:
                continue
            product, county, price_s, _, unit_w = m.groups()
            price = _parse_price(price_s)
            if not price:
                continue
            unit, qty = _detect_unit(product, unit_w or "")
            rows.append({"product": product.strip(), "county": county.strip(), "price": price, "unit": unit, "unit_qty_kg": qty, "source": "WRSC"})
    return rows

def sync_wrsc(db: Session = None) -> dict:
    db, _own = _get_db_or_open(db)
    try:
        html, err = _fetch_html(WRSC_URL)
        if err:
            return {"ok": False, "source": "WRSC", "error": err, "html_len": 0, "inserted": 0}
        rows = _parse_wrsc(html)
        inserted = 0
        for r in rows:
            if _upsert_price(db, r["product"], r["county"], r["price"], r["unit"], r["unit_qty_kg"], "WRSC"):
                inserted += 1
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            return {"ok": False, "source": "WRSC", "error": f"DB commit: {e}", "html_len": len(html), "inserted": 0}
        return {"ok": True, "source": "WRSC", "inserted": inserted, "html_len": len(html), "rows_found": len(rows)}
    finally:
        if _own:
            db.close()

# ---------------------------------------------------------
# MIGRATION — router.py imports this on every sync
# ---------------------------------------------------------
def migrate_product_price_table(db: Session = None):
    """Ensure ProductPrice has unit / unit_qty_kg columns. Safe to call twice."""
    try:
        from sqlalchemy import text
        from app.core.db import engine
        with engine.begin() as conn:
            for ddl in [
                "ALTER TABLE productprice ADD COLUMN IF NOT EXISTS unit VARCHAR DEFAULT 'as-listed'",
                "ALTER TABLE productprice ADD COLUMN IF NOT EXISTS unit_qty_kg FLOAT",
            ]:
                try:
                    conn.execute(text(ddl))
                except Exception:
                    pass
            try:
                conn.execute(text("""
                    UPDATE productprice
                    SET unit = 'as-listed', unit_qty_kg = NULL
                    WHERE unit = 'kg' AND (unit_qty_kg = 1.0 OR unit_qty_kg IS NULL)
                    AND LOWER(product) IN ('potato','potatoes','maize','beans','onions','carrots','tomatoes','cabbage','rice')
                """))
            except Exception:
                pass
        return {"ok": True, "migrated": True}
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": str(e)}

# ---------------------------------------------------------
# COMBINED — used by router.py sync_kamis_route
# Try KAMIS, fall back to WRSC
# ---------------------------------------------------------
def sync_all(db: Session = None) -> dict:
    """Try KAMIS, fall back to WRSC. Always returns dict — never raises."""
    db, _own = _get_db_or_open(db)
    try:
        kamis = sync_kamis(db)
        if kamis.get("ok") and kamis.get("inserted", 0) > 0:
            return {"ok": True, "source": "KAMIS", "inserted": kamis["inserted"], "html_len": kamis["html_len"], "fallback": None}
        wrsc = sync_wrsc(db)
        return {
            "ok": wrsc.get("ok", False),
            "source": "WRSC" if wrsc.get("ok") else "KAMIS+WRSC",
            "inserted": wrsc.get("inserted", 0),
            "html_len": wrsc.get("html_len", 0),
            "fallback": "KAMIS failed, tried WRSC",
            "kamis_error": kamis.get("error"),
            "wrsc_error": wrsc.get("error"),
            "error": wrsc.get("error") or kamis.get("error") or "No rows found in either source",
        }
    except Exception as e:
        traceback.print_exc()
        try:
            db.rollback()
        except Exception:
            pass
        return {"ok": False, "source": "KAMIS+WRSC", "error": str(e), "html_len": 0, "inserted": 0}
    finally:
        if _own:
            db.close()
