# Single source of truth for EvidLens plans.
# Must match: app/core/billing.py + main.py /pricing-data + pricing.html
# Free 1/2/50/3 | Starter 2/5/500/6 | Pro 5/15/2000/10 | Enterprise Unlimited/Unlimited/Unlimited/13
import os

# --- ADMIN BYPASS ---
# ONLY kijjoo98@gmail.com is platform admin. Role ADMIN / STAFF is NOT admin.
# Render env: ADMIN_EMAIL=kijjoo98@gmail.com
# Fallback is hardcoded so a missing / mis-set env can NEVER open ENTERPRISE
# to everyone, and can NEVER lock out the real admin.
PLATFORM_ADMIN_EMAILS = {"kijjoo98@gmail.com"}

def _load_admin_emails() -> set:
    raw = (
        os.getenv("ADMIN_EMAIL", "")
        or os.getenv("ADMIN_EMAILS", "")
        or os.getenv("ADMIN", "")
        or ""
    )
    emails = {e.strip().lower() for e in raw.replace(";", ",").split(",") if e.strip() and "@" in e}
    # Union, not replace: env adds admins, never removes the hardcoded one.
    return emails | PLATFORM_ADMIN_EMAILS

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
    if obj is None:
        return ""
    if isinstance(obj, str):
        return obj.strip().lower() if "@" in obj else ""
    if isinstance(obj, dict):
        for k in ("email", "owner_email", "user_email"):
            if obj.get(k):
                return str(obj[k]).strip().lower()
        return ""
    # ONLY user objects have email. Never treat a Workspace as a user.
    # Workspace has no email field - if it ever gains one, do NOT use it here.
    if obj.__class__.__name__ in ("Workspace", "WorkspaceMember", "WorkspaceInvite"):
        return ""
    for attr in ("email", "owner_email", "user_email"):
        v = getattr(obj, attr, None)
        if v and isinstance(v, str) and "@" in v:
            return v.strip().lower()
    return ""

def is_admin(user_or_email) -> bool:
    # True ONLY if email is platform admin. Empty / no email -> False, never True.
    emails = _load_admin_emails() or ADMIN_EMAILS
    email = _extract_email(user_or_email)
    if not email or "@" not in email:
        return False
    return email in emails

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
    # Explicit: get_plan(workspace, user=user). Do NOT overload workspace=user.
    # Workspace plan alone does NOT grant ENTERPRISE - only platform admin
    # or the workspace OWNER's subscription does (handled in billing.py / workspaces/router.py).
    # Here: admin user -> ENTERPRISE, else workspace.plan, else FREE.
    if user is not None and is_admin(user):
        return PLANS["ENTERPRISE"]
    # FIX: removed is_admin(workspace) -> ENTERPRISE. Workspace is not a user.
    code = normalize_plan(getattr(workspace, "plan", "Free") if workspace else "Free")
    return PLANS[code]

def effective_plan_code(workspace, user=None) -> str:
    return get_plan(workspace, user=user)["code"]

def allowed_engines_for(user, plan: str = "FREE") -> list:
    if is_admin(user):
        return list(ALL_ENGINES)
    return list(PLANS[normalize_plan(plan)]["engines"])

def plan_payload(code, billing: str = "monthly", user=None) -> dict:
    if user is not None and is_admin(user):
        code = "ENTERPRISE"
    p = get_plan(type("W", (), {"plan": code})(), user=user)
    price = p["annual"] if billing == "yearly" else p["monthly"]
    is_pa = bool(user is not None and is_admin(user))
    return {
        "code": p["code"], "name": p["name"], "plan": p["code"],
        "price": price, "price_kes": price, "billing": billing,
        "workspaces": p["max_workspaces"], "members": p["max_members"],
        "credits_per_month": 999999 if is_pa else p["credits_per_month"],
        "credits": 999999 if is_pa else p["credits_per_month"],
        "credits_remaining": 999999 if is_pa else p["credits_per_month"],
        "is_admin": is_pa,
        "engines": len(p["engines"]), "engine_keys": p["engines"],
        "modules": p["module_names"], "module_names": p["module_names"],
        "limits": {"workspaces": p["max_workspaces"], "members": p["max_members"], "credits_per_month": p["credits_per_month"], "engines": len(p["engines"])},
    }

def can_access_engine(workspace, engine_key: str, user=None) -> bool:
    # Member access is decided by the WORKSPACE OWNER's plan in billing.py / main.py.
    # Here: platform admin always yes, else workspace.plan only.
    if user is not None and is_admin(user):
        return True
    # FIX: removed is_admin(workspace) -> True
    return engine_key in get_plan(workspace, user=user)["engines"]

def check_workspace_limit(current_plan_code, owned_count: int, user=None) -> tuple[bool, str]:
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
    # FIX: removed is_admin(workspace) -> True. Workspace is not a user.
    p = get_plan(workspace, user=user)
    max_m = p["max_members"]
    if max_m is not None and member_count >= max_m:
        return False, f"Plan limit: {p['name']} allows {max_m} members. Upgrade to invite more."
    return True, ""
