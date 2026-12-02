"""
EvidLens Price Oracle - Permissions (Master Vision Section G)
Roles: VIEWER / BUYER / ADMIN / AUDITOR, per workspace (tenant).
Free / Basic / Professional / Enterprise plan gating lives here too.
Import of app.core.security is optional - falls back gracefully so
Price Oracle never crashes the whole app if auth moves.
"""
from enum import Enum
from fastapi import Depends, HTTPException, status

try:
    from app.core.security import get_current_user  # adjust to your auth
except Exception:  # pragma: no cover - auth not yet wired in some deployments
    def get_current_user():
        """Fallback: anonymous viewer. Replace with real auth in production."""
        class _Anon:
            id = None
            tenant_id = "public"
            roles = ["viewer"]
            plan = "free"
            is_superuser = False
        return _Anon()

class PriceOracleRole(str, Enum):
    VIEWER = "viewer"
    BUYER = "buyer"
    ADMIN = "admin"
    AUDITOR = "auditor"

# Plan hierarchy: higher number = more access
PLAN_RANK = {"free": 0, "basic": 1, "professional": 2, "enterprise": 3, "admin": 4}

def _tid(user) -> str:
    """Tenant id - falls back to 'public' for anonymous / single-tenant."""
    return str(getattr(user, "tenant_id", None) or getattr(user, "id", None) or "public")

def _uid(user):
    return getattr(user, "id", None)

def _plan(user) -> str:
    return str(getattr(user, "plan", "free") or "free").lower()

def _roles(user) -> list[str]:
    roles = getattr(user, "roles", None) or []
    if isinstance(roles, str):
        roles = [roles]
    return [str(r).lower() for r in roles]

def require_role(*allowed: PriceOracleRole):
    """FastAPI dependency: allow only listed roles (or superuser)."""
    allowed_set = {str(a).lower() for a in allowed}

    def dependency(current_user=Depends(get_current_user)):
        roles = set(_roles(current_user))
        if not roles & allowed_set:
            # Also allow global superuser if you have one
            if not getattr(current_user, "is_superuser", False):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions for Price Oracle",
                )
        return current_user

    return dependency

def require_plan(*allowed_plans: str):
    """FastAPI dependency: allow only listed plans (or higher)."""
    allowed = {p.lower() for p in allowed_plans}
    # If caller asks for "professional", enterprise + admin also pass
    min_rank = min(PLAN_RANK.get(p, 0) for p in allowed) if allowed else 0

    def dependency(current_user=Depends(get_current_user)):
        plan = _plan(current_user)
        if PLAN_RANK.get(plan, 0) < min_rank and not getattr(current_user, "is_superuser", False):
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"This Price Oracle feature requires {', '.join(sorted(allowed))} plan or higher.",
            )
        return current_user

    return dependency

# ------------------------------------------------------------------
# Plan limits (Section F) - enforced in service.py / router.py
# ------------------------------------------------------------------
PLAN_LIMITS = {
    "free": {"products": 3, "counties": 1, "watchlist": 3, "alerts": 1, "export": False, "api": False, "arbitrage": False, "forecast": False},
    "basic": {"products": 10, "counties": 5, "watchlist": 10, "alerts": 5, "export": True, "api": False, "arbitrage": False, "forecast": False},
    "professional": {"products": 999, "counties": 47, "watchlist": 100, "alerts": 50, "export": True, "api": False, "arbitrage": True, "forecast": True},
    "enterprise": {"products": 999, "counties": 47, "watchlist": 999, "alerts": 999, "export": True, "api": True, "arbitrage": True, "forecast": True},
    "admin": {"products": 999, "counties": 47, "watchlist": 999, "alerts": 999, "export": True, "api": True, "arbitrage": True, "forecast": True},
}

def plan_limits(plan: str) -> dict:
    return PLAN_LIMITS.get((plan or "free").lower(), PLAN_LIMITS["free"])

def can(user, feature: str) -> bool:
    """Check one feature flag for this user's plan."""
    return bool(plan_limits(_plan(user)).get(feature, False))

def check_plan(user, feature: str):
    if not can(user, feature) and not getattr(user, "is_superuser", False):
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Feature '{feature}' requires a higher Price Oracle plan.",
        )
    return True
