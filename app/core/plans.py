# Single source of truth for EvidLens plans.
# Must match: app/core/billing.py + main.py /pricing-data + pricing.html
# Free 1/2/50/3 | Starter 2/5/500/6 | Pro 5/15/2000/10 | Enterprise Unlimited/Unlimited/Unlimited/13

PLANS = {
    "FREE": {
        "code": "FREE", "name": "Free",
        "max_workspaces": 1, "max_members": 2, "credits_per_month": 50,
        "monthly": 0, "annual": 0,
        "engines": ["competitive", "demand", "pricing"],
        "module_names": ["Competitive Engine", "Demand Radar", "Price Oracle"],
    },
    "BASIC": {
        "code": "BASIC", "name": "Starter",
        "max_workspaces": 2, "max_members": 5, "credits_per_month": 500,
        "monthly": 500, "annual": 5000,
        "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk"],
        "module_names": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel"],
    },
    "PROFESSIONAL": {
        "code": "PROFESSIONAL", "name": "Pro",
        "max_workspaces": 5, "max_members": 15, "credits_per_month": 2000,
        "monthly": 1500, "annual": 15000,
        "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai"],
        "module_names": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel", "Policy Watch", "Knowledge Base", "Report Builder", "AI Insights"],
    },
    "ENTERPRISE": {
        "code": "ENTERPRISE", "name": "Enterprise",
        "max_workspaces": None, "max_members": None, "credits_per_month": None,
        "monthly": 5000, "annual": 50000,
        "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai", "export", "funding", "local_sales"],
        "module_names": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel", "Policy Watch", "Funding Radar", "Export Navigator", "Local Sales", "Knowledge Base", "Report Builder", "AI Insights"],
    },
}

# Home / nav route -> engine key. Used in main.py root() to filter modules.
ROUTE_TO_ENGINE = {
    "/competitive": "competitive",
    "/market/demand": "demand",
    "/market/prices": "pricing",
    "/location/counties": "location",
    "/voice": "consumer",
    "/market/risk": "risk",
    "/kb/policy": "policy",
    "/kb": "knowledge",
    "/reports": "reports",
    "/ai": "ai",
    "/market/export": "export",
    "/reports/funding": "funding",
    "/market/local-sales": "local_sales",
}

# Engine key -> display name, for error messages
ENGINE_LABELS = {
    "competitive": "Competitive Engine",
    "demand": "Demand Radar",
    "pricing": "Price Oracle",
    "location": "County Mapper",
    "consumer": "Consumer Pulse",
    "risk": "Risk Sentinel",
    "policy": "Policy Watch",
    "knowledge": "Knowledge Base",
    "reports": "Report Builder",
    "ai": "AI Insights",
    "export": "Export Navigator",
    "funding": "Funding Radar",
    "local_sales": "Local Sales",
}

def normalize_plan(code) -> str:
    if not code:
        return "FREE"
    c = str(code).strip().upper().replace("EV-", "").replace("EV_", "")
    if c in ("STARTER", "BASIC", "SME STARTER"):
        return "BASIC"
    if c in ("PRO", "PROFESSIONAL", "GROWTH", "SME PRO"):
        return "PROFESSIONAL"
    if c in ("BUSINESS", "ENTERPRISE"):
        return "ENTERPRISE"
    if c in ("FREE", "TRIAL"):
        return "FREE"
    if c in PLANS:
        return c
    return "FREE"

def get_plan(workspace) -> dict:
    code = normalize_plan(getattr(workspace, "plan", "Free") if workspace else "Free")
    return PLANS[code]

def plan_payload(code, billing: str = "monthly") -> dict:
    p = get_plan(type("W", (), {"plan": code})())
    price = p["annual"] if billing == "yearly" else p["monthly"]
    return {
        "code": p["code"], "name": p["name"], "plan": p["code"],
        "price": price, "price_kes": price, "billing": billing,
        "workspaces": p["max_workspaces"], "members": p["max_members"],
        "credits_per_month": p["credits_per_month"],
        "engines": len(p["engines"]), "engine_keys": p["engines"],
        "modules": p["module_names"], "module_names": p["module_names"],
        "limits": {"workspaces": p["max_workspaces"], "members": p["max_members"], "credits_per_month": p["credits_per_month"], "engines": len(p["engines"])},
    }

def can_access_engine(workspace, engine_key: str) -> bool:
    return engine_key in get_plan(workspace)["engines"]

def check_workspace_limit(current_plan_code, owned_count: int) -> tuple[bool, str]:
    """Before creating a workspace. Returns (allowed, error_message)."""
    p = PLANS[normalize_plan(current_plan_code)]
    max_ws = p["max_workspaces"]
    if max_ws is not None and owned_count >= max_ws:
        return False, f"Plan limit: {p['name']} allows {max_ws} workspace(s). Upgrade to create more."
    return True, ""

def check_member_limit(workspace, member_count: int) -> tuple[bool, str]:
    p = get_plan(workspace)
    max_m = p["max_members"]
    if max_m is not None and member_count >= max_m:
        return False, f"Plan limit: {p['name']} allows {max_m} members. Upgrade to invite more."
    return True, ""
