# Single source of truth for EvidLens plans.
# Must match: app/core/billing.py + main.py /pricing-data + pricing.html
# Free 1/2/50/3 | Starter 2/5/500/6 | Pro 5/15/2000/10 | Enterprise Unlimited/Unlimited/Unlimited/13
import os

# --- ADMIN BYPASS ---
# Render env: ADMIN_EMAIL=kijjoo98@gmail.com
# Supports many: ADMIN_EMAIL=kijjoo98@gmail.com,other@gmail.com
# Also reads ADMIN_EMAILS / ADMIN if you named it that way on Render.
def _load_admin_emails() -> set:
    raw = (
        os.getenv("ADMIN_EMAIL", "")
        or os.getenv("ADMIN_EMAILS", "")
        or os.getenv("ADMIN", "")
        or ""
    )
    return {e.strip().lower() for e in raw.replace(";", ",").split(",") if e.strip()}

ADMIN_EMAILS = _load_admin_emails()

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

ALL_ENGINES = list(PLANS["ENTERPRISE"]["engines"])
ALL_MODULE_NAMES = list(PLANS["ENTERPRISE"]["module_names"])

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

def _extract_email(obj) -> str:
    """Works with: 'kijjoo98@gmail.com', AuthUser, Workspace (owner email), dict."""
    if obj is None:
        return ""
    if isinstance(obj, str):
        # Could be "kijjoo98@gmail.com" or a plan code like "FREE" — plan codes have no @
        return obj.strip().lower() if "@" in obj else ""
    if isinstance(obj, dict):
        for k in ("email", "owner_email", "user_email"):
            if obj.get(k):
                return str(obj[k]).strip().lower()
        return ""
    # User / workspace object
    for attr in ("email", "owner_email", "user_email"):
        v = getattr(obj, attr, None)
        if v and isinstance(v, str) and "@" in v:
            return v.strip().lower()
    return ""

def is_admin(user_or_email) -> bool:
    """True if this is the admin, no matter what plan the DB says."""
    emails = _load_admin_emails() or ADMIN_EMAILS
    email = _extract_email(user_or_email)
    return bool(email) and email in emails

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

def get_plan(workspace, user=None) -> dict:
    """If user is admin -> ENTERPRISE, regardless of workspace.plan in DB."""
    # Allow get_plan(user) — if first arg is actually a user, not a workspace
    if user is None and _extract_email(workspace):
        user = workspace
        workspace = None
    if user is not None and is_admin(user):
        return PLANS["ENTERPRISE"]
    # Workspace might carry an owner email
    if workspace is not None and is_admin(workspace):
        return PLANS["ENTERPRISE"]
    code = normalize_plan(getattr(workspace, "plan", "Free") if workspace else "Free")
    return PLANS[code]

def effective_plan_code(workspace, user=None) -> str:
    return get_plan(workspace, user=user)["code"]

def allowed_engines_for(user, plan: str = "FREE") -> list:
    """Admin -> all 13. Everyone else -> engines for their plan."""
    if is_admin(user):
        return list(ALL_ENGINES)
    return list(PLANS[normalize_plan(plan)]["engines"])

def plan_payload(code, billing: str = "monthly", user=None) -> dict:
    # Admin override — even if code == "FREE" in DB, admin gets ENTERPRISE payload
    if user is not None and is_admin(user):
        code = "ENTERPRISE"
    p = get_plan(type("W", (), {"plan": code})(), user=user)
    price = p["annual"] if billing == "yearly" else p["monthly"]
    return {
        "code": p["code"], "name": p["name"], "plan": p["code"],
        "price": price, "price_kes": price, "billing": billing,
        "workspaces": p["max_workspaces"], "members": p["max_members"],
        "credits_per_month": p["credits_per_month"],
        "credits": 999999 if (user is not None and is_admin(user)) else p["credits_per_month"],
        "credits_remaining": 999999 if (user is not None and is_admin(user)) else p["credits_per_month"],
        "is_admin": bool(user is not None and is_admin(user)),
        "engines": len(p["engines"]), "engine_keys": p["engines"],
        "modules": p["module_names"], "module_names": p["module_names"],
        "limits": {"workspaces": p["max_workspaces"], "members": p["max_members"], "credits_per_month": p["credits_per_month"], "engines": len(p["engines"])},
    }

def can_access_engine(workspace, engine_key: str, user=None) -> bool:
    if user is not None and is_admin(user):
        return True
    if is_admin(workspace):
        return True
    return engine_key in get_plan(workspace, user=user)["engines"]

def check_workspace_limit(current_plan_code, owned_count: int, user=None) -> tuple[bool, str]:
    """Before creating a workspace. Returns (allowed, error_message)."""
    if user is not None and is_admin(user):
        return True, ""
    p = PLANS[normalize_plan(current_plan_code)]
    max_ws = p["max_workspaces"]
    if max_ws is not None and owned_count >= max_ws:
        return False, f"Plan limit: {p['name']} allows {max_ws} workspace(s). Upgrade to create more."
    return True, ""

def check_member_limit(workspace, member_count: int, user=None) -> tuple[bool, str]:
    if user is not None and is_admin(user):
        return True, ""
    if is_admin(workspace):
        return True, ""
    p = get_plan(workspace, user=user)
    max_m = p["max_members"]
    if max_m is not None and member_count >= max_m:
        return False, f"Plan limit: {p['name']} allows {max_m} members. Upgrade to invite more."
    return True, ""
