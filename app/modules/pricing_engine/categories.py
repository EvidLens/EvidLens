"""
EvidLens Price Oracle - Categories (Master Vision Section B)
CROPS = flagship, LIVESTOCK = consortium + guides, FMCG = selective agri-linked,
AGRO_INPUTS = supporting for landed cost / recipe / margin.
"""
from .units import norm_product

# ------------------------------------------------------------------
# Categories
# ------------------------------------------------------------------
CATEGORIES = {
    "CROPS": {
        "priority": "Highest",
        "depth": "Full intelligence + full Production Guide",
        "products": [
            "maize", "beans", "rice", "potato", "tomatoes", "onions",
            "cabbage", "carrots", "banana", "sorghum", "millet",
            "green grams", "groundnuts", "coffee", "tea", "wheat",
            "sukuma wiki", "kale", "cowpeas",
        ],
    },
    "LIVESTOCK": {
        "priority": "High",
        "depth": "Full intelligence + Consortium + full Production Guide",
        "products": [
            "broiler", "layers", "dairy cattle", "beef cattle",
            "goat", "sheep", "pig", "eggs", "milk",
            "beef", "mutton", "pork", "chicken",
        ],
    },
    "FMCG": {
        "priority": "Medium",
        "depth": "Selective (agriculture-linked first)",
        "products": [
            "cooking oil", "sugar", "maize flour", "wheat flour",
            "packaged rice", "tea", "salt",
        ],
    },
    "AGRO_INPUTS": {
        "priority": "Supporting",
        "depth": "High - drives Landed Cost / Recipe / Margin",
        "products": [
            "DAP", "CAN", "UREA", "seed maize", "seed beans",
            "broiler feed", "layers feed", "dairy meal",
            "pesticide", "packaging gunia", "crate", "diesel",
        ],
    },
}

# Fast reverse lookup: norm_product -> category
_PRODUCT_TO_CATEGORY = {}
for _cat, _info in CATEGORIES.items():
    for _p in _info["products"]:
        _PRODUCT_TO_CATEGORY[norm_product(_p)] = _cat
    # also map raw lower-case (e.g. "DAP" stays "DAP")
    for _p in _info["products"]:
        _PRODUCT_TO_CATEGORY[_p.lower().strip()] = _cat

# Priority rank for sorting / gating features
CATEGORY_PRIORITY = {"CROPS": 1, "LIVESTOCK": 2, "AGRO_INPUTS": 3, "FMCG": 4}

def category_of(product: str) -> str:
    """Return CROPS / LIVESTOCK / FMCG / AGRO_INPUTS. Default CROPS."""
    if not product:
        return "CROPS"
    p = norm_product(product)
    if p in _PRODUCT_TO_CATEGORY:
        return _PRODUCT_TO_CATEGORY[p]
    return _PRODUCT_TO_CATEGORY.get(product.lower().strip(), "CROPS")

def is_fmcg(product: str) -> bool:
    return category_of(product) == "FMCG"

def is_livestock(product: str) -> bool:
    return category_of(product) == "LIVESTOCK"

def is_crop(product: str) -> bool:
    return category_of(product) == "CROPS"

def is_input(product: str) -> bool:
    return category_of(product) == "AGRO_INPUTS"

def products_for(category: str) -> list[str]:
    return list(CATEGORIES.get((category or "").upper(), {}).get("products", []))

def all_products() -> list[str]:
    out: list[str] = []
    for info in CATEGORIES.values():
        out.extend(info["products"])
    return sorted(set(out))

def category_meta(product: str) -> dict:
    cat = category_of(product)
    info = CATEGORIES[cat]
    return {
        "product": norm_product(product),
        "category": cat,
        "priority": info["priority"],
        "depth": info["depth"],
    }

def plan_access(product: str, plan: str) -> bool:
    """
    Monetisation gating (Section F):
    Free = 3 products only, Basic = 10 products, Professional/Enterprise = all.
    FMCG is Professional+ in Phase 4.
    """
    plan = (plan or "free").lower()
    if plan in ("professional", "enterprise", "admin"):
        return True
    if category_of(product) == "FMCG" and plan not in ("professional", "enterprise"):
        return False
    return True
