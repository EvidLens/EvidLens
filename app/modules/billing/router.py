from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from typing import Optional
import logging

from app.core.db import get_session
from app.core.billing import PLAN_MODULES, PLAN_PRICE, PLAN_DAYS
from app.core.plans import PLANS, is_admin, normalize_plan as normalize_plan_canonical
from app.modules.auth.dependencies import get_current_user, get_current_user_optional
from app.core.models import UserSubscription

router = APIRouter(prefix="/billing", tags=["billing-page"])
templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger("evidlens.billing")

# Canonical plans — MUST match app/core/plans.py + app/core/billing.py
# FREE 1/2/50/3 | BASIC 2/5/500/6 | PROFESSIONAL 5/15/2000/10 | ENTERPRISE Unlimited/13
# Legacy display names from old UI mapped to canonical — do NOT use legacy as keys anywhere else.
LEGACY_TO_CANONICAL = {
    "Trial": "FREE",
    "Free": "FREE",
    "Starter": "BASIC",
    "Growth": "PROFESSIONAL",
    "Pro": "PROFESSIONAL",
    "Enterprise": "ENTERPRISE",
    "FREE": "FREE",
    "BASIC": "BASIC",
    "PROFESSIONAL": "PROFESSIONAL",
    "ENTERPRISE": "ENTERPRISE",
}

# Display order for /billing page — canonical codes, not legacy names
PLAN_ORDER = ["FREE", "BASIC", "PROFESSIONAL", "ENTERPRISE"]

# Display label for each canonical code
PLAN_LABELS = {
    "FREE": "Free",
    "BASIC": "Starter",
    "PROFESSIONAL": "Pro",
    "ENTERPRISE": "Enterprise",
}

PLAN_FEATURES = {
    "FREE": ["1 Report", "Market Prices", "County View", "Community Support"],
    "BASIC": ["10 Reports / month", "Market Prices + Demand", "County + Location Intel", "Email Support"],
    "PROFESSIONAL": ["30 Reports / month", "All Market Engines", "Competitive Intel", "Consumer Voice", "Priority Support"],
    "ENTERPRISE": ["Everything in Pro", "API Access", "Team Seats (5)", "Dedicated Manager"],
}

def _canonical(plan_name) -> str:
    if not plan_name:
        return "FREE"
    s = str(plan_name).strip()
    if s in LEGACY_TO_CANONICAL:
        return LEGACY_TO_CANONICAL[s]
    return normalize_plan_canonical(s)

def _modules_for(plan_name) -> list:
    return PLAN_MODULES.get(_canonical(plan_name), PLAN_MODULES["FREE"])

def _plans_list_for_template():
    """Build plans_list from canonical PLANS — single source of truth, no hardcoded prices."""
    out = []
    for code in PLAN_ORDER:
        p = PLANS[code]
        out.append({
            "code": code,
            "name": p["name"],
            "label": PLAN_LABELS[code],
            "price": p["monthly"],
            "price_kes": p["monthly"],
            "monthly": p["monthly"],
            "annual": p["annual"],
            "credits": p["credits_per_month"],
            "credits_per_month": p["credits_per_month"],
            "modules": p["module_names"],
            "module_names": p["module_names"],
            "module_count": len(p["engines"]),
            "engines": len(p["engines"]),
            "engine_keys": p["engines"],
            "workspaces": p["max_workspaces"],
            "members": p["max_members"],
            "days": 30,
            "features": PLAN_FEATURES.get(code, []),
            "is_popular": code == "PROFESSIONAL",
        })
    return out

def _get_subscription(db: Session, user_id: int):
    try:
        sub = db.exec(select(UserSubscription).where(UserSubscription.user_id == user_id, UserSubscription.status == "active")).first()
        return sub
    except Exception as e:
        logger.warning(f"subscription lookup failed: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return None

# ---- EFFECTIVE PLAN: workspace owner's plan wins over viewer's personal plan ----
def _get_user_by_id(db, user_id):
    if not user_id:
        return None
    try:
        from app.modules.auth.models import AuthUser
        u = db.get(AuthUser, int(user_id))
        if u:
            return u
    except Exception:
        pass
    try:
        from app.core.models import User
        return db.get(User, int(user_id))
    except Exception:
        return None

def _owner_plan(db, owner_id) -> Optional[str]:
    """Owner's plan: admin bypass first, then owner's active subscription."""
    owner = _get_user_by_id(db, owner_id)
    if owner is None:
        return None
    try:
        if is_admin(owner):
            return "ENTERPRISE"
    except Exception:
        pass
    email = (getattr(owner, "email", "") or "").strip().lower()
    if email == "kijjoo98@gmail.com":
        return "ENTERPRISE"
    sub = _get_subscription(db, int(owner_id))
    if sub is not None:
        raw = getattr(sub, "plan_code", None) or getattr(sub, "plan", None) or "FREE"
        return _canonical(raw)
    return None

def _workspace_id_for(request, current_user) -> Optional[int]:
    # 1. On the user row (set by /workspaces/switch + /workspaces/join)
    wid = getattr(current_user, "current_workspace_id", None) if current_user else None
    if wid:
        try:
            return int(wid)
        except Exception:
            pass
    # 2. Session / cookie — the member's browser may have this even if user row is stale
    try:
        wid = request.session.get("current_workspace_id") if request is not None else None
        if wid:
            return int(wid)
    except Exception:
        pass
    try:
        wid = request.cookies.get("current_workspace_id") if request is not None else None
        if wid:
            return int(wid)
    except Exception:
        pass
    return None

def _effective_plan(db, request, current_user):
    """
    Returns (plan_code, subscription_or_None, workspace_or_None, credits_remaining).
    Priority:
      1. Viewer is admin -> ENTERPRISE
      2. Current workspace exists -> OWNER's plan (admin / paid sub) wins.
         This is what makes a member of an admin/Enterprise workspace see ENTERPRISE.
      3. Viewer's own active subscription
      4. FREE
    """
    if current_user is not None:
        try:
            if is_admin(current_user):
                return "ENTERPRISE", None, None, 999999
        except Exception:
            pass
    ws = None
    wid = _workspace_id_for(request, current_user)
    if wid:
        try:
            from app.core.models import Workspace
            ws = db.get(Workspace, int(wid))
        except Exception:
            ws = None
            try:
                db.rollback()
            except Exception:
                pass
    if ws is not None:
        owner_plan = _owner_plan(db, getattr(ws, "owner_id", None))
        if owner_plan:
            # Workspace credits are the shared pool; admin workspaces get 999999
            try:
                credits = int(getattr(ws, "credits", 0) or 0)
            except Exception:
                credits = 0
            if owner_plan == "ENTERPRISE" and credits < 999999:
                # Don't trust stale ws.credits=50 on an Enterprise workspace
                credits = 999999
            return owner_plan, None, ws, credits
        # Workspace exists but owner has no paid plan: fall through to viewer's own sub
        # (don't return ws.plan — it is stale "Free" from creation time)
    if current_user is not None and getattr(current_user, "id", None):
        sub = _get_subscription(db, int(current_user.id))
        if sub is not None:
            raw = getattr(sub, "plan_code", None) or getattr(sub, "plan", None) or "FREE"
            plan = _canonical(raw)
            try:
                credits = int(getattr(sub, "credits_remaining", 0) or getattr(sub, "credits", 0) or 0)
            except Exception:
                credits = 0
            return plan, sub, ws, credits
    return "FREE", None, ws, 0

def _plan_payload(plan, credits_remaining, subscription=None, is_admin_flag=False):
    p = PLANS.get(plan, PLANS["FREE"])
    return {
        "plan": plan,
        "plan_code": plan,
        "current_plan": plan,
        "workspace_plan": plan,
        "status": "active" if plan != "FREE" else "trial",
        "credits_remaining": credits_remaining,
        "credits": credits_remaining,
        "credits_per_month": p.get("credits_per_month", 0),
        "modules": p["module_names"],
        "module_names": p["module_names"],
        "engine_keys": p["engines"],
        "engines": len(p["engines"]),
        "expires_at": getattr(subscription, "expires_at", None) if subscription else None,
        "expired": False,
        "is_admin": is_admin_flag,
        "has_subscription": subscription is not None,
        "subscription": subscription,
    }

@router.get("/", response_class=HTMLResponse)
async def billing_page(request: Request, current_user=Depends(get_current_user_optional), db: Session = Depends(get_session)):
    plans_list = _plans_list_for_template()

    # EFFECTIVE plan — workspace owner's plan, not viewer's personal plan
    current_plan, subscription, _ws, credits_remaining = _effective_plan(db, request, current_user)
    is_admin_flag = False
    if current_user is not None:
        try:
            is_admin_flag = bool(is_admin(current_user))
        except Exception:
            is_admin_flag = False

    return templates.TemplateResponse("billing.html", {
        "request": request,
        "current_user": current_user,
        "user": current_user,
        "plans": plans_list,
        "plans_yearly": plans_list,
        "current_plan": current_plan,
        "workspace_plan": current_plan,
        "plan": current_plan,
        "plan_code": current_plan,
        "credits_remaining": credits_remaining,
        "workspace_credits": credits_remaining,
        "credits": credits_remaining,
        "subscription": subscription,
        "has_subscription": subscription is not None or current_plan != "FREE",
        "is_admin": is_admin_flag,
        "all_modules": PLANS["ENTERPRISE"]["module_names"],
        "modules": _modules_for(current_plan),
        "module_engine": {},
    })

@router.get("/current")
async def current_subscription(request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_session)):
    plan, subscription, _ws, credits = _effective_plan(db, request, current_user)
    is_admin_flag = False
    try:
        is_admin_flag = bool(is_admin(current_user))
    except Exception:
        pass
    return _plan_payload(plan, credits, subscription, is_admin_flag)

@router.get("/my-subscription")
async def my_subscription(request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_session)):
    # Same as /current — this is the endpoint the frontend polls on every page
    # (logs: GET /api/billing/my-subscription). It MUST return the effective
    # workspace plan, otherwise members flip back to FREE after page load.
    plan, subscription, _ws, credits = _effective_plan(db, request, current_user)
    is_admin_flag = False
    try:
        is_admin_flag = bool(is_admin(current_user))
    except Exception:
        pass
    payload = _plan_payload(plan, credits, subscription, is_admin_flag)
    # Extra aliases — different frontends read different keys
    payload["ok"] = True
    payload["user_id"] = getattr(current_user, "id", None)
    payload["workspace_id"] = getattr(_ws, "id", None) if _ws is not None else _workspace_id_for(request, current_user)
    payload["plan_name"] = plan
    return payload

@router.post("/upgrade/{plan_name}")
async def upgrade_plan(plan_name: str, request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_session)):
    # ADMIN BYPASS — admin never pays, never goes through M-Pesa
    if is_admin(current_user):
        return {
            "ok": True,
            "plan": "ENTERPRISE",
            "plan_code": "ENTERPRISE",
            "price_kes": 0,
            "credits": 999999,
            "message": "Admin access — ENTERPRISE already active, no payment needed",
            "next_step": "/billing",
            "is_admin": True,
        }
    canonical = _canonical(plan_name)
    if canonical not in PLANS:
        raise HTTPException(status_code=400, detail="Invalid plan")
    if canonical == "FREE":
        raise HTTPException(status_code=400, detail="Cannot upgrade to Free")
    p = PLANS[canonical]
    return {
        "ok": True,
        "plan": canonical,
        "plan_code": canonical,
        "price_kes": p["monthly"],
        "credits": p["credits_per_month"],
        "message": f"Checkout for {p['name']} KES {p['monthly']} - complete payment via M-Pesa to activate",
        "next_step": "/billing",
    }
