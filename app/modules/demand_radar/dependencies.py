# app/modules/demand_radar/dependencies.py - FULL FINAL - PHASE 1 - STRICT AUTH + RBAC + PUBLIC PREVIEW ONLY
# RULE: One login for EvidLens. If you're logged into the main app (cookie user_id),
# you are logged into Demand Radar too. No separate Demand Radar login.
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

try:
    from app.core.db import get_db
except ImportError:
    from app.database import get_db

from .config import settings

# Roles: viewer = read only, analyst = create signals, admin = delete + config + rebuild + ingest
ROLE_VIEWER = "viewer"
ROLE_ANALYST = "analyst"
ROLE_ADMIN = "admin"

# DEV MODE: ONLY for local testing. NEVER true on Render / production.
# Single source of truth: config.py -> DEMAND_RADAR_DEV_MODE
DEV_MODE = settings.dev_mode

def _normalize_user(user) -> dict:
    """Normalize dict or ORM object -> dict."""
    if isinstance(user, dict):
        if not user.get("id"):
            raise HTTPException(status_code=401, detail="Invalid user - missing id")
        user.setdefault("role", ROLE_VIEWER)
        return user
    return {
        "id": str(getattr(user, "id", "")),
        "email": getattr(user, "email", ""),
        "role": getattr(user, "role", ROLE_VIEWER),
        "tenant_id": getattr(user, "tenant_id", None),
    }

def _map_main_role(raw_role: str) -> str:
    """Map main app role (USER / ADMIN) -> Demand Radar role."""
    r = str(raw_role or "USER").lower()
    if r == "admin":
        return ROLE_ADMIN
    if r in ("analyst", "owner", "admin"):
        return ROLE_ANALYST
    # Normal logged-in EvidLens user = can view + can add signals
    # This is why one login is enough - USER is treated as analyst for signals
    return ROLE_ANALYST

def _user_from_main_cookie(request: Request):
    """
    Fallback: main app logs in via cookie user_id / session user_id.
    Look up that user in DB so Demand Radar trusts the main app login.
    Returns dict or None. Never raises.
    """
    user_id = request.cookies.get("user_id")
    if not user_id:
        try:
            # SessionMiddleware - if you use it
            user_id = request.session.get("user_id")
        except Exception:
            user_id = None

    if not user_id:
        return None

    try:
        user_id_int = int(str(user_id))
    except Exception:
        return None

    # Try to import AuthUser - try both locations
    AuthUser = None
    try:
        from app.modules.auth.models import AuthUser
    except ImportError:
        try:
            from app.models import AuthUser  # fallback if moved
        except ImportError:
            return None

    db = None
    try:
        gen = get_db()
        db = next(gen)
        db_user = db.get(AuthUser, user_id_int)
        if not db_user:
            return None
        if getattr(db_user, "is_active", True) is False:
            return None

        return {
            "id": str(db_user.id),
            "email": getattr(db_user, "email", ""),
            "role": _map_main_role(getattr(db_user, "role", "USER")),
            # Tenant: prefer request.state if middleware set it, else workspace_id, else public
            "tenant_id": getattr(request.state, "tenant_id", None)
            or getattr(request.state, "workspace_id", None)
            or getattr(db_user, "tenant_id", None)
            or "public",
        }
    except Exception as e:
        print(f"[demand_radar] cookie fallback failed: {e}")
        return None
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                pass

def get_current_user(request: Request) -> dict:
    """
    ONE LOGIN RULE:
    1. request.state.user (if AuthMiddleware sets it)
    2. Main app cookie user_id / session user_id -> DB lookup
    3. DEV_MODE only -> dev admin
    4. Else 401

    In production, no anonymous access.
    """
    # 1. request.state.user
    state_user = getattr(request.state, "user", None)
    if state_user:
        return _normalize_user(state_user)

    # 2. Main app login via cookie - THIS IS THE FIX
    # You are already logged into EvidLens, so you should NOT be asked again
    cookie_user = _user_from_main_cookie(request)
    if cookie_user:
        return cookie_user

    # 3. Dev only
    if DEV_MODE:
        return {"id": "dev-admin", "email": "dev@local", "role": ROLE_ADMIN, "tenant_id": "dev-tenant"}

    # 4. Not logged in anywhere
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated - login required",
    )

def get_current_tenant(request: Request, user: dict = Depends(get_current_user)) -> str:
    # Priority: request.state.tenant_id > user.tenant_id > header X-Tenant-ID
    # SECURITY: If user already has a tenant_id, header is IGNORED - cannot spoof to another tenant
    if user.get("tenant_id"):
        tenant_id = getattr(request.state, "tenant_id", None) or user.get("tenant_id")
        if getattr(request.state, "tenant_id", None) and str(request.state.tenant_id) != str(user.get("tenant_id")):
            raise HTTPException(status_code=403, detail="Forbidden - tenant mismatch")
        return str(tenant_id)

    tenant_id = getattr(request.state, "tenant_id", None) or request.headers.get("X-Tenant-ID")

    if not tenant_id:
        if DEV_MODE:
            return "dev-tenant"
        raise HTTPException(
            status_code=400,
            detail="Tenant not found - X-Tenant-ID or user.tenant_id required",
        )

    return str(tenant_id)

def require_role(*allowed: str):
    """Usage: user = Depends(require_role(ROLE_ANALYST, ROLE_ADMIN))"""
    def checker(user: dict = Depends(get_current_user)):
        if user.get("role") not in allowed:
            raise HTTPException(
                status_code=403,
                detail=f"Forbidden - requires one of: {', '.join(allowed)}",
            )
        return user
    return checker

def get_service(
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
    tenant_id: str = Depends(get_current_tenant),
):
    from .service import DemandRadarService
    return DemandRadarService(db=db, tenant_id=tenant_id, user=user)

# ============================================================
# PUBLIC PREVIEW ONLY - DO NOT USE FOR /demand-radar/* ROUTES
# Used ONLY by: GET /api/public/demand-preview in main.py
# Returns None if not logged in, never raises 401.
# ============================================================
def get_optional_user(request: Request):
    """For public preview only. Never raises. Also checks main app cookie."""
    state_user = getattr(request.state, "user", None)
    if state_user:
        try:
            return _normalize_user(state_user)
        except Exception:
            return None
    # Also try main app cookie so preview can know you're logged in
    return _user_from_main_cookie(request)

def get_public_service(db: Session = Depends(get_db)):
    """
    Public preview service - reads ONLY from 'public' tenant.
    Never uses logged-in user's tenant, so it can never leak private workspace signals.
    """
    from .service import DemandRadarService
    return DemandRadarService(db=db, tenant_id="public", user={"id": "public", "email": "public@evidlens.co.ke", "role": ROLE_VIEWER})

# Backwards-compat aliases
require_viewer = require_role(ROLE_VIEWER, ROLE_ANALYST, ROLE_ADMIN)
require_analyst = require_role(ROLE_ANALYST, ROLE_ADMIN)
require_admin = require_role(ROLE_ADMIN)
