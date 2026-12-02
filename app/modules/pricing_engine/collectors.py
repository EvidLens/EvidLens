"""
EvidLens Price Oracle - Collectors
Abstraction layer for external data sources.
Implement concrete collectors for KAMIS, WRSC, etc. here.
Every collector returns the SAME normalised shape, so service.py
never has to know where a price came from.
"""
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional
import hashlib
import json
import os

# ------------------------------------------------------------------
# Normalised price row - every collector must return this shape
# ------------------------------------------------------------------
# {
#   "product": "maize", "county": "Nyeri", "market": "Karatina",
#   "price": 5400, "unit": "bag", "unit_qty_kg": 90.0,
#   "price_date": "2026-12-01", "stage": "wholesale",
#   "source": "KAMIS", "source_type": "official", "confidence": 0.95,
#   "grade": "A", "freshness": "FRESH",
# }

class PriceCollector(ABC):
    name: str = "base"
    source_type: str = "official"
    confidence: float = 0.8
    timeout: int = 20

    @abstractmethod
    async def fetch(self, commodity_code: str, on_date: date | None = None) -> List[Dict[str, Any]]:
        """Return list of normalised price rows (may be empty)."""
        ...

    def normalise(self, product: str, county: str, price, unit="bag",
                  unit_qty_kg=None, market="", on_date: date | None = None,
                  stage="wholesale", grade="A", **extra) -> Dict[str, Any]:
        """Helper: build one normalised row, with price_per_kg."""
        try:
            p = float(price)
        except Exception:
            return None
        if p <= 0:
            return None
        row = {
            "product": str(product).lower().strip(),
            "county": str(county).strip(),
            "market": market or "",
            "price": round(p, 2),
            "unit": unit or "bag",
            "unit_qty_kg": unit_qty_kg,
            "price_per_kg": round(p / unit_qty_kg, 2) if unit_qty_kg else None,
            "price_date": (on_date or date.today()).isoformat(),
            "stage": stage,
            "source": self.name,
            "source_type": self.source_type,
            "confidence": self.confidence,
            "grade": grade,
            "freshness": "FRESH",
        }
        row.update(extra)
        return row

# ------------------------------------------------------------------
# KAMIS - Kenya Agricultural Market Information System (official)
# ------------------------------------------------------------------
class KAMISCollector(PriceCollector):
    name = "KAMIS"
    source_type = "official"
    confidence = 0.95
    base_url = os.getenv("KAMIS_URL", "https://kamis.example.gov.ke/api")

    async def fetch(self, commodity_code: str, on_date: date | None = None) -> List[Dict[str, Any]]:
        # TODO: real implementation - KAMIS has no stable public JSON API.
        # Until then: try HTTP, fall back to empty (service.py uses seed / crowd).
        try:
            import httpx
            async with httpx.AsyncClient(timeout=self.timeout) as c:
                r = await c.get(f"{self.base_url}/prices", params={"commodity": commodity_code, "date": (on_date or date.today()).isoformat()})
                if r.status_code != 200:
                    return []
                data = r.json()
                rows = []
                for item in data if isinstance(data, list) else data.get("data", []):
                    row = self.normalise(
                        commodity_code, item.get("county", ""), item.get("price"),
                        unit=item.get("unit", "bag"), unit_qty_kg=item.get("kg"),
                        market=item.get("market", ""), on_date=on_date,
                    )
                    if row:
                        rows.append(row)
                return rows
        except Exception:
            return []

# ------------------------------------------------------------------
# WRSC - Warehouse Receipt System Council (official)
# ------------------------------------------------------------------
class WRSCCollector(PriceCollector):
    name = "WRSC"
    source_type = "official"
    confidence = 0.95

    async def fetch(self, commodity_code: str, on_date: date | None = None) -> List[Dict[str, Any]]:
        # TODO: real implementation - WRSC publishes warehouse / receipt prices.
        return []

# ------------------------------------------------------------------
# FAO / International - import parity
# ------------------------------------------------------------------
class FAOCollector(PriceCollector):
    name = "FAO"
    source_type = "international"
    confidence = 0.70

    async def fetch(self, commodity_code: str, on_date: date | None = None) -> List[Dict[str, Any]]:
        # TODO: FAO GIEWS / FAOSTAT. Used for import parity, not county prices.
        return []

# ------------------------------------------------------------------
# Crowd - verified trader / aggregator reports (from DB submissions)
# ------------------------------------------------------------------
class CrowdCollector(PriceCollector):
    name = "CROWD"
    source_type = "crowd"
    confidence = 0.65

    def __init__(self, db=None):
        self.db = db

    async def fetch(self, commodity_code: str, on_date: date | None = None) -> List[Dict[str, Any]]:
        if self.db is None:
            return []
        try:
            from .models import PriceSubmission
            q = self.db.query(PriceSubmission).filter(
                PriceSubmission.product == commodity_code.lower()
            ).order_by(PriceSubmission.created_at.desc()).limit(50)
            rows = []
            for s in q.all():
                row = self.normalise(
                    s.product, s.county, s.price, unit=s.unit,
                    market=s.market, on_date=on_date or s.created_at.date(),
                    stage=s.stage or "wholesale",
                )
                if row:
                    row["confidence"] = 0.85 if s.is_verified else 0.65
                    row["verify_count"] = s.verify_count
                    rows.append(row)
            return rows
        except Exception:
            return []

# ------------------------------------------------------------------
# Registry + dispatcher
# ------------------------------------------------------------------
COLLECTORS: Dict[str, type] = {
    "KAMIS": KAMISCollector,
    "WRSC": WRSCCollector,
    "FAO": FAOCollector,
    "CROWD": CrowdCollector,
}

def get_collector(name: str, db=None) -> PriceCollector:
    cls = COLLECTORS.get((name or "KAMIS").upper(), KAMISCollector)
    try:
        return cls(db=db) if name and name.upper() == "CROWD" else cls()
    except TypeError:
        return cls()

async def collect_all(commodity_code: str, on_date: date | None = None, db=None) -> List[Dict[str, Any]]:
    """Run all collectors, dedupe by (county, market, source), return rows."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for name in COLLECTORS:
        try:
            rows = await get_collector(name, db=db).fetch(commodity_code, on_date)
        except Exception:
            rows = []
        for r in rows or []:
            if not r:
                continue
            key = (r.get("county"), r.get("market"), r.get("source"), r.get("price"))
            if key in seen:
                continue
            seen.add(key)
            out.append(r)
    return out

def cache_key(commodity_code: str, on_date: date | None = None) -> str:
    raw = f"{commodity_code}:{(on_date or date.today()).isoformat()}"
    return hashlib.md5(raw.encode()).hexdigest()
