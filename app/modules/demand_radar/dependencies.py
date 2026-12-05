# app/modules/demand_radar/dependencies.py - FULL FINAL - PHASE 1 - STRICT AUTH + RBAC + PUBLIC PREVIEW ONLY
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

def get_current_user(request: Request) -> dict:
    """
    Corporate rule: No anonymous access in production.
    Your main app MUST set request.state.user = {"id": ..., "email": ..., "role": ..., "tenant_id": ...}
    via JWT / session middleware BEFORE this runs.

    In DEV_MODE=true only, returns a dev admin user so you can test locally.
    """
    user = getattr(request.state, "user", None)

    if user:
        # Normalize: dict or object -> dict
        if isinstance(user, dict):
            if not user.get("id"):
                raise HTTPException(status_code=401, detail="Invalid user - missing id")
            # Least privilege default if main app does not set role
            user.setdefault("role", ROLE_VIEWER)
            return user
        return {
            "id": str(getattr(user, "id", "")),
            "email": getattr(user, "email", ""),
            "role": getattr(user, "role", ROLE_VIEWER),
            "tenant_id": getattr(user, "tenant_id", None),
        }

    # No user in request.state
    if DEV_MODE:
        return {"id": "dev-admin", "email": "dev@local", "role": ROLE_ADMIN, "tenant_id": "dev-tenant"}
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
    """For public preview only. Never raises."""
    user = getattr(request.state, "user", None)
    if not user:
        return None
    if isinstance(user, dict):
        return user
    return {
        "id": str(getattr(user, "id", "")),
        "email": getattr(user, "email", ""),
        "role": getattr(user, "role", ROLE_VIEWER),
        "tenant_id": getattr(user, "tenant_id", None),
    }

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
