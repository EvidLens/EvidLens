"""
EvidLens Price Oracle - Units
Single source of truth for units, conversions, markets, seasonality,
basket weights and substitutes.
Fixes the KES 5400 / KG lie forever: every price must carry its unit + kg.
"""
from enum import Enum
from typing import Dict, Optional
import re

# ------------------------------------------------------------------
# Unit enum - used by schemas.py, calculators, live.py
# ------------------------------------------------------------------
class Unit(str, Enum):
    BAG_90KG = "bag_90kg"
    BAG_50KG = "bag_50kg"
    BAG = "bag"
    KG = "kg"
    TONNE = "tonne"
    LITRE = "litre"
    PIECE = "piece"
    CRATE = "crate"
    DOZEN = "dozen"
    BUNCH = "bunch"
    JERRICAN = "jerrican"
    HEAD = "head"          # livestock
    LITRE_MILK = "litre_milk"
    AS_LISTED = "as-listed"

# Canonical conversion to KG (where applicable)
UNIT_TO_KG: Dict[Unit, float] = {
    Unit.BAG_90KG: 90.0,
    Unit.BAG_50KG: 50.0,
    Unit.BAG: 90.0,
    Unit.KG: 1.0,
    Unit.TONNE: 1000.0,
    Unit.CRATE: 50.0,      # tomatoes crate = 50kg, override per product where needed
    Unit.LITRE: 1.0,
    Unit.LITRE_MILK: 1.0,
    Unit.JERRICAN: 20.0,
}

def normalize_to_kg(value: float, unit: Unit, product_code: str | None = None) -> float:
    """Convert any supported unit to kilograms."""
    # Per-product crate override: e.g. tomatoes crate is 50kg, cabbage bag 50kg
    if product_code:
        p = norm_product(product_code)
        d = UNIT_DEFAULTS.get(p)
        if d and d[1] and unit in (Unit.CRATE, Unit.BAG, Unit.BAG_50KG, Unit.BAG_90KG):
            return value * d[1]
    factor = UNIT_TO_KG.get(unit)
    if factor is None:
        raise ValueError(f"Cannot convert unit {unit} to kg")
    return value * factor

# ------------------------------------------------------------------
# Product / county normalisation
# ------------------------------------------------------------------
PRODUCT_ALIASES = {
    "potatoes": "potato", "irish potato": "potato", "corn": "maize",
    "dry beans": "beans", "carrot": "carrots", "tomato": "tomatoes",
    "onion": "onions", "sukuma": "sukuma wiki",
}

# product -> (default unit, default kg per unit)
UNIT_DEFAULTS = {
    "maize": ("bag", 90.0), "maize flour": ("bag", 90.0), "wheat flour": ("bag", 50.0),
    "potato": ("bag", 50.0), "potatoes": ("bag", 50.0), "irish potato": ("bag", 50.0),
    "beans": ("bag", 90.0), "dry beans": ("bag", 90.0),
    "rice": ("bag", 50.0), "wheat": ("bag", 90.0),
    "sorghum": ("bag", 90.0), "millet": ("bag", 90.0),
    "onion": ("bag", 50.0), "onions": ("bag", 50.0),
    "cabbage": ("bag", 50.0),
    "tomato": ("crate", 50.0), "tomatoes": ("crate", 50.0),
    "carrot": ("bag", 50.0), "carrots": ("bag", 50.0),
    "banana": ("bunch", None), "bananas": ("bunch", None),
    "sukuma wiki": ("bunch", None), "kale": ("bunch", None),
    "green grams": ("bag", 90.0), "cowpeas": ("bag", 90.0),
    "groundnuts": ("bag", 90.0), "coffee": ("bag", 60.0), "tea": ("bag", 50.0),
    "sugar": ("bag", 50.0), "salt": ("bag", 50.0),
    "cooking oil": ("jerrican", 20.0),
    "milk": ("litre_milk", 1.0), "eggs": ("dozen", None),
    "broiler": ("head", None), "layers": ("head", None),
    "dairy cattle": ("head", None), "beef cattle": ("head", None),
    "goat": ("head", None), "sheep": ("head", None), "pig": ("head", None),
    "DAP": ("bag", 50.0), "CAN": ("bag", 50.0), "UREA": ("bag", 50.0),
    "seed maize": ("bag", 25.0), "broiler feed": ("bag", 50.0),
    "layers feed": ("bag", 50.0), "dairy meal": ("bag", 50.0),
}

def norm_product(p: str) -> str:
    p = re.sub(r"\s+", " ", (p or "").strip().lower())
    return PRODUCT_ALIASES.get(p, p)

def norm_county(c: str) -> str:
    return re.sub(r"\s+", " ", (c or "").strip()).title()

def parse_price(raw) -> Optional[float]:
    if raw is None:
        return None
    s = re.sub(r"[^\d.]", "", str(raw).replace(",", ""))
    try:
        v = float(s)
        return v if v > 0 else None
    except Exception:
        return None

def detect_unit(product: str, raw_unit: str | None):
    """Return (unit_str, kg_per_unit). Never returns bare 'kg' for a bag product."""
    ru = (raw_unit or "").strip().lower()
    if "kg" in ru and "bag" not in ru and "crate" not in ru and "bunch" not in ru:
        m = re.search(r"(\d+(?:\.\d+)?)\s*kg", ru)
        return ("kg", float(m.group(1))) if m else ("kg", 1.0)
    for kw in ["bag", "crate", "bunch", "jerrican", "piece", "dozen", "head", "litre"]:
        if kw in ru:
            m = re.search(r"(\d+(?:\.\d+)?)\s*kg", ru)
            if m:
                return (kw, float(m.group(1)))
            d = UNIT_DEFAULTS.get(norm_product(product))
            return (kw, d[1] if d else None)
    d = UNIT_DEFAULTS.get(norm_product(product))
    return d if d else ("as-listed", None)

def price_per_kg(price, unit_qty_kg):
    if not price or not unit_qty_kg:
        return None
    return round(price / unit_qty_kg, 2)

def price_per_tonne(price, unit_qty_kg):
    p = price_per_kg(price, unit_qty_kg)
    return round(p * 1000, 2) if p else None

def format_price(value: float, unit=None, unit_qty_kg: Optional[float] = None) -> str:
    """
    Backwards-compatible:
      format_price(5400, Unit.BAG_90KG)
      format_price(5400, "bag", 90.0)
      format_price(5400, "bag")
    Always shows per-kg when kg is known.
    """
    if value is None:
        return "-"
    u = unit.value if isinstance(unit, Unit) else (unit or "as-listed")
    kg = unit_qty_kg
    if kg is None and isinstance(unit, Unit):
        kg = UNIT_TO_KG.get(unit)
    base = f"KES {value:,.0f} / {u}"
    if kg:
        base += f" ({kg:g}kg)"
    ppk = price_per_kg(value, kg)
    if ppk:
        base += f" = KES {ppk:,.2f} / kg"
    return base

# ------------------------------------------------------------------
# Markets - market-level, not just county
# ------------------------------------------------------------------
MARKETS = {
    "Nairobi": ["Marikiti", "Gikomba", "Wakulima", "City Market", "Kangemi", "Kawangware"],
    "Mombasa": ["Kongowea", "Marikiti Mombasa", "Mackinnon"],
    "Nakuru": ["Nakuru Main", "Mwariki", "Top Market"],
    "Eldoret": ["Eldoret Main", "Moi's Bridge"],
    "Kisumu": ["Kibuye", "Jubilee", "Kondele"],
    "Kiambu": ["Thika", "Githurai", "Ruiru", "Limuru"],
    "Nyeri": ["Nyeri Open Air", "Karatina"],
    "Meru": ["Meru Town", "Gakoromone"],
    "Kakamega": ["Kakamega Main", "Mumias"],
    "Machakos": ["Machakos Main", "Mlolongo"],
    "Kitui": ["Kitui Main"], "Nandi": ["Kapsabet"], "Kericho": ["Kericho Main"],
    "Kisii": ["Kisii Daraja Mbili"], "Bungoma": ["Bungoma Main", "Kimilili"],
    "Uasin Gishu": ["Eldoret Main"], "Trans Nzoia": ["Kitale Main"],
}

# Seasonality: product -> (cheapest_month, expensive_month, harvest_months)
SEASONALITY = {
    "maize": (8, 4, [7, 8, 9]), "beans": (8, 3, [7, 8]), "rice": (6, 12, [5, 6]),
    "potato": (6, 2, [5, 6, 7]), "tomatoes": (5, 1, [4, 5, 6]), "onions": (7, 12, [6, 7]),
    "cabbage": (6, 1, [5, 6]), "carrots": (6, 2, [5, 6]),
    "banana": (6, 12, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]),
}

# Basket weights for EvidLens Food Basket Index
BASKET = {
    "maize": 0.30, "beans": 0.15, "rice": 0.12, "potato": 0.10,
    "tomatoes": 0.08, "onions": 0.08, "cabbage": 0.07,
    "carrots": 0.05, "banana": 0.05,
}

# Substitution: product -> list of (substitute, cost ratio vs original)
SUBSTITUTES = {
    "beans": [("cowpeas", 0.78), ("green grams", 0.85), ("groundnuts", 0.92)],
    "maize": [("sorghum", 0.90), ("millet", 0.95)],
    "rice": [("maize", 0.65), ("potato", 0.70)],
    "beef": [("beans", 0.40), ("cowpeas", 0.35)],
}
