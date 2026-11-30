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

@router.get("/", response_class=HTMLResponse)
async def billing_page(request: Request, current_user=Depends(get_current_user_optional), db: Session = Depends(get_session)):
    plans_list = _plans_list_for_template()

    # ADMIN BYPASS — admin sees ENTERPRISE, never Trial/Free, even if DB has no subscription
    if is_admin(current_user):
        return templates.TemplateResponse("billing.html", {
            "request": request,
            "current_user": current_user,
            "user": current_user,
            "plans": plans_list,
            "plans_yearly": plans_list,
            "current_plan": "ENTERPRISE",
            "workspace_plan": "ENTERPRISE",
            "plan": "ENTERPRISE",
            "plan_code": "ENTERPRISE",
            "credits_remaining": 999999,
            "workspace_credits": 999999,
            "credits": 999999,
            "subscription": None,
            "has_subscription": True,
            "is_admin": True,
            "all_modules": PLANS["ENTERPRISE"]["module_names"],
            "modules": PLANS["ENTERPRISE"]["module_names"],
            "module_engine": {},
        })

    current_plan = "FREE"
    credits_remaining = 0
    subscription = None
    if current_user is not None and getattr(current_user, "id", None):
        subscription = _get_subscription(db, int(current_user.id))
        if subscription is not None:
            raw = getattr(subscription, "plan_code", None) or getattr(subscription, "plan", None) or "FREE"
            current_plan = _canonical(raw)
            try:
                credits_remaining = int(getattr(subscription, "credits_remaining", 0) or getattr(subscription, "credits", 0) or 0)
            except Exception:
                credits_remaining = 0

    return templates.TemplateResponse("billing.html", {
        "request": request,
        "current_user": current_user,
        "user": current_user,
        "plans": plans_list,
        "plans_yearly": plans_list,
        "current_plan": current_plan,
        "workspace_plan": current_plan,
        "plan": current_plan,
        "credits_remaining": credits_remaining,
        "subscription": subscription,
        "has_subscription": subscription is not None,
        "is_admin": False,
        "all_modules": PLANS["ENTERPRISE"]["module_names"],
        "modules": _modules_for(current_plan),
    })

@router.get("/current")
async def current_subscription(current_user=Depends(get_current_user), db: Session = Depends(get_session)):
    # ADMIN BYPASS — /billing/current is what some templates poll for plan
    if is_admin(current_user):
        return {
            "plan": "ENTERPRISE",
            "plan_code": "ENTERPRISE",
            "status": "active",
            "credits_remaining": 999999,
            "credits": 999999,
            "credits_per_month": 999999,
            "modules": PLANS["ENTERPRISE"]["module_names"],
            "module_names": PLANS["ENTERPRISE"]["module_names"],
            "engine_keys": PLANS["ENTERPRISE"]["engines"],
            "engines": 13,
            "expires_at": None,
            "expired": False,
            "is_admin": True,
        }
    sub = _get_subscription(db, int(current_user.id))
    if not sub:
        return {
            "plan": "FREE",
            "plan_code": "FREE",
            "status": "trial",
            "credits_remaining": 0,
            "modules": PLANS["FREE"]["module_names"],
            "module_names": PLANS["FREE"]["module_names"],
            "engine_keys": PLANS["FREE"]["engines"],
            "engines": 3,
        }
    raw = getattr(sub, "plan_code", None) or getattr(sub, "plan", None) or "FREE"
    plan = _canonical(raw)
    p = PLANS[plan]
    return {
        "plan": plan,
        "plan_code": plan,
        "status": getattr(sub, "status", "active"),
        "credits_remaining": int(getattr(sub, "credits_remaining", 0) or getattr(sub, "credits", 0) or 0),
        "modules": p["module_names"],
        "module_names": p["module_names"],
        "engine_keys": p["engines"],
        "engines": len(p["engines"]),
        "expires_at": getattr(sub, "expires_at", None),
    }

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
