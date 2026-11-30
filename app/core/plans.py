PLANS = {
    "FREE": {"code": "FREE", "name": "Free", "max_workspaces": 1, "max_members": 2, "credits_per_month": 50,
             "engines": ["competitive", "demand", "pricing"]},
    "BASIC": {"code": "BASIC", "name": "Starter", "max_workspaces": 2, "max_members": 5, "credits_per_month": 500,
              "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk"]},
    "PROFESSIONAL": {"code": "PROFESSIONAL", "name": "Pro", "max_workspaces": 5, "max_members": 15, "credits_per_month": 2000,
                     "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai"]},
    "ENTERPRISE": {"code": "ENTERPRISE", "name": "Enterprise", "max_workspaces": None, "max_members": None, "credits_per_month": None,
                   "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai", "export", "funding", "local_sales"]},
}
ROUTE_TO_ENGINE = {
    "/competitive": "competitive", "/market/demand": "demand", "/market/prices": "pricing",
    "/location/counties": "location", "/voice": "consumer", "/market/risk": "risk",
    "/kb/policy": "policy", "/kb": "knowledge", "/reports": "reports", "/ai": "ai",
    "/market/export": "export", "/reports/funding": "funding", "/market/local-sales": "local_sales",
}
def normalize_plan(code) -> str:
    c = (code or "Free").upper().strip()
    if c in ("STARTER", "BASIC"): return "BASIC"
    if c in ("PRO", "PROFESSIONAL"): return "PROFESSIONAL"
    if c in ("FREE", "ENTERPRISE"): return c
    return "FREE"
def get_plan(workspace) -> dict:
    return PLANS[normalize_plan(getattr(workspace, "plan", "Free") if workspace else "Free")]
def can_access_engine(workspace, engine_key: str) -> bool:
    return engine_key in get_plan(workspace)["engines"]
