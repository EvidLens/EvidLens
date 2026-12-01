from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from sqlmodel import delete as sql_delete
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from pydantic import BaseModel
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.core.db import get_session
from app.core.models import UserSubscription
from app.modules.auth.dependencies import get_current_user
from app.core.plans import ALL_MODULE_NAMES

UTC = timezone.utc
router = APIRouter(prefix="/api/billing", tags=["billing"])
page_router = APIRouter(prefix="/billing", tags=["billing-page"])
templates = Jinja2Templates(directory="app/templates")

HARDCODED_ADMINS = {"kijjoo98@gmail.com"}

def _is_platform_admin(user) -> bool:
    try:
        email = (getattr(user, "email", "") or "").strip().lower()
    except Exception:
        return False
    return email in HARDCODED_ADMINS

ALL_MODULES = [
    "Competitive Engine", "Price Oracle", "Demand Radar", "County Mapper",
    "Consumer Pulse", "Risk Sentinel", "Policy Watch", "Funding Radar",
    "Export Navigator", "Local Sales", "Knowledge Base", "Report Builder", "AI Insights",
]

MODULE_ENGINE = {
    "Competitive Engine": "Competitive Engine", "Price Oracle": "Pricing Engine",
    "Demand Radar": "Market Engine", "County Mapper": "Location Engine",
    "Consumer Pulse": "Consumer Engine", "Risk Sentinel": "Regulatory Engine",
    "Policy Watch": "Regulatory Engine", "Funding Radar": "Business OS",
    "Export Navigator": "Business OS", "Local Sales": "Business OS",
    "Knowledge Base": "Core OS", "Report Builder": "Core OS", "AI Insights": "AI Insights",
}

PLAN_MODULES = {
    "FREE": ["Competitive Engine", "Demand Radar", "Price Oracle"],
    "BASIC": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel"],
    "PROFESSIONAL": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel", "Policy Watch", "Knowledge Base", "Report Builder", "AI Insights"],
    "ENTERPRISE": ALL_MODULES,
}

# Display Name -> engine key used by dashboard.html data-module-key
MODULE_KEY_MAP = {
    "Competitive Engine": "competitive",
    "Demand Radar": "demand",
    "Price Oracle": "pricing",
    "County Mapper": "location",
    "Consumer Pulse": "consumer",
    "Risk Sentinel": "risk",
    "Policy Watch": "policy",
    "Funding Radar": "funding",
    "Export Navigator": "export",
    "Local Sales": "local_sales",
    "Knowledge Base": "knowledge",
    "Report Builder": "reports",
    "AI Insights": "ai",
}

def to_engine_keys(names):
    return [MODULE_KEY_MAP[n] for n in names if n in MODULE_KEY_MAP]

PLAN_LIMITS = {
    "FREE": {"workspaces": 1, "members": 2, "credits_per_month": 50, "engines": 3, "analyses": 5, "reports": 1, "seats": 2},
    "BASIC": {"workspaces": 2, "members": 5, "credits_per_month": 500, "engines": 6, "analyses": 10, "reports": 5, "seats": 5},
    "PROFESSIONAL": {"workspaces": 5, "members": 15, "credits_per_month": 2000, "engines": 10, "analyses": 100, "reports": 30, "seats": 15},
    "ENTERPRISE": {"workspaces": None, "members": None, "credits_per_month": None, "engines": 13, "analyses": 1000000, "reports": 1000000, "seats": None},
}

PLAN_DAYS = {"FREE": 0, "BASIC": 30, "PROFESSIONAL": 30, "ENTERPRISE": 30}
PLAN_PRICE = {"FREE": 0, "BASIC": 500, "PROFESSIONAL": 1500, "ENTERPRISE": 5000}
PLAN_YEARLY_PRICE = {"FREE": 0, "BASIC": 5000, "PROFESSIONAL": 15000, "ENTERPRISE": 50000}
PLAN_PRICES = PLAN_PRICE
PLAN_NAMES = ["FREE", "BASIC", "PROFESSIONAL", "ENTERPRISE"]

def normalize_plan(name: Optional[str]) -> str:
    if not name:
        return "FREE"
    clean = str(name).strip().upper().replace("EV-", "").replace("EV_", "")
    if clean in ("TRIAL",):
        return "FREE"
    if clean in ("STARTER", "SME STARTER"):
        return "BASIC"
    if clean in ("PRO", "GROWTH", "SME PRO"):
        return "PROFESSIONAL"
    if clean in ("BUSINESS",):
        return "ENTERPRISE"
    if clean in PLAN_MODULES:
        return clean
    return "FREE"

def plan_payload(name: str, billing: str = "monthly", user=None) -> dict:
    norm = normalize_plan(name)
    price = PLAN_YEARLY_PRICE[norm] if billing == "yearly" else PLAN_PRICE[norm]
    is_pa = _is_platform_admin(user)
    if is_pa:
        norm = "ENTERPRISE"
        price = PLAN_YEARLY_PRICE[norm] if billing == "yearly" else PLAN_PRICE[norm]
    return {
        "name": norm, "plan": norm, "price_kes": price, "price": price, "billing": billing,
        "days": 365 if billing == "yearly" else PLAN_DAYS[norm],
        "modules": to_engine_keys(PLAN_MODULES[norm]), "module_names": PLAN_MODULES[norm], "engine_keys": to_engine_keys(PLAN_MODULES[norm]),
        "limits": PLAN_LIMITS[norm], "workspaces": PLAN_LIMITS[norm]["workspaces"],
        "members": PLAN_LIMITS[norm]["members"],
        "credits_per_month": 999999 if is_pa else PLAN_LIMITS[norm]["credits_per_month"],
        "credits": 999999 if is_pa else PLAN_LIMITS[norm]["credits_per_month"],
        "engines": PLAN_LIMITS[norm]["engines"], "is_admin": bool(is_pa),
    }

def _resolve_wid(request, user):
    if request is not None:
        try:
            st = getattr(request, "state", None)
            if st is not None:
                for a in ("workspace_id", "current_workspace_id", "tenant_id"):
                    v = getattr(st, a, None)
                    if v and str(v) not in ("", "None", "null", "undefined", "public", "default"):
                        return str(v)
        except Exception:
            pass
        try:
            v = request.session.get("current_workspace_id") or request.session.get("workspace_id")
            if v and str(v) not in ("", "None", "public"):
                return str(v)
        except Exception:
            pass
        try:
            v = request.cookies.get("current_workspace_id") or request.cookies.get("workspace_id")
            if v and str(v) not in ("", "None", "public"):
                return str(v)
        except Exception:
            pass
    return None

def _get_active_workspace(db: Session, user, request=None):
    wid = _resolve_wid(request, user)
    if not wid:
        return _personal_workspace(db, user)
    try:
        from app.core.models import Workspace, WorkspaceMember
        ws = db.get(Workspace, int(wid))
        if not ws:
            return _personal_workspace(db, user)
        if ws.owner_id == getattr(user, "id", None):
            return ws
        m = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == ws.id, WorkspaceMember.user_id == getattr(user, "id", None))).first()
        if m:
            return ws
        return _personal_workspace(db, user)
    except Exception:
        return None

def _personal_workspace(db: Session, user):
    if not user:
        return None
    try:
        from app.core.models import Workspace
        ws = db.exec(select(Workspace).where(Workspace.owner_id == int(getattr(user, "id"))).order_by(Workspace.id)).first()
        return ws
    except Exception:
        return None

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
    owner = _get_user_by_id(db, owner_id)
    if owner is None:
        return None
    if _is_platform_admin(owner):
        return "ENTERPRISE"
    try:
        sub = db.exec(select(UserSubscription).where(
            UserSubscription.user_id == int(owner_id),
            UserSubscription.status == "active",
            (UserSubscription.expires_at.is_(None)) | (UserSubscription.expires_at > datetime.now(UTC))
        )).first()
        if sub:
            raw = getattr(sub, "plan_code", None) or getattr(sub, "plan_name", None) or getattr(sub, "plan", None) or "FREE"
            return normalize_plan(raw)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    return None

def _effective_workspace_plan(db, ws) -> str:
    if not ws:
        return "FREE"
    owner_plan = _owner_plan(db, getattr(ws, "owner_id", None))
    if owner_plan:
        return owner_plan
    return "FREE"

def _effective_credits(db, ws, plan) -> int:
    if plan == "ENTERPRISE":
        return 999999
    try:
        return int(getattr(ws, "credits", 0) or 0)
    except Exception:
        return 0

def _get_workspaces_for_user(db: Session, user_id: int):
    try:
        rows = db.execute(text("SELECT DISTINCT w.id, w.name, w.plan, w.credits FROM workspaces w LEFT JOIN workspace_members m ON m.workspace_id=w.id WHERE w.owner_id=:u OR m.user_id=:u ORDER BY w.id DESC"), {"u": user_id}).fetchall()
        return [{"id": r[0], "name": r[1], "plan": r[2] or "Free", "credits": r[3] or 0, "members": [], "member_count": 0} for r in rows]
    except Exception:
        try: db.rollback()
        except Exception: pass
        return []

class SubscribeRequest(BaseModel):
    plan_name: str
    billing: str = "monthly"
    payment_reference: Optional[str] = None
    checkout_request_id: Optional[str] = None
    workspace_id: Optional[int] = None

@page_router.get("/", response_class=HTMLResponse)
async def billing_page(request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_session)):
    plans_list = [plan_payload(name, "monthly", user=current_user) for name in PLAN_NAMES]
    plans_list_yearly = [plan_payload(name, "yearly", user=current_user) for name in PLAN_NAMES]
    ws = _get_active_workspace(db, current_user, request)
    if _is_platform_admin(current_user):
        ws_plan = "ENTERPRISE"; ws_credits = 999999
    elif ws:
        ws_plan = _effective_workspace_plan(db, ws)
        ws_credits = _effective_credits(db, ws, ws_plan)
    else:
        ws_plan = "FREE"; ws_credits = 0
    ctx = {
        "request": request, "current_user": current_user,
        "plans": plans_list, "plans_yearly": plans_list_yearly,
        "all_modules": ALL_MODULES, "module_engine": MODULE_ENGINE,
        "workspaces": _get_workspaces_for_user(db, current_user.id) if current_user else [],
        "current_workspace_id": str(ws.id) if ws else None,
        "active_workspace": ws, "workspace_plan": ws_plan, "workspace_credits": ws_credits,
        "is_admin": _is_platform_admin(current_user),
    }
    return templates.TemplateResponse("billing.html", ctx)

@router.get("/plans")
def get_plans():
    return {
        "plans": [plan_payload(name, "monthly") for name in PLAN_NAMES],
        "plans_yearly": [plan_payload(name, "yearly") for name in PLAN_NAMES],
        "all_modules": ALL_MODULES, "module_engine": MODULE_ENGINE,
    }

@router.get("/my-subscription")
def my_subscription(request: Request, db: Session = Depends(get_session), user=Depends(get_current_user)):
    if _is_platform_admin(user):
        return {
            "plan": "ENTERPRISE", "plan_code": "ENTERPRISE",
            "modules": to_engine_keys(PLAN_MODULES["ENTERPRISE"]), "module_names": PLAN_MODULES["ENTERPRISE"],
            "engine_keys": to_engine_keys(PLAN_MODULES["ENTERPRISE"]), "limits": PLAN_LIMITS["ENTERPRISE"],
            "workspace_id": None, "workspace_name": "Admin Workspace",
            "credits": 999999, "credits_remaining": 999999, "credits_per_month": 999999,
            "expired": False, "expires_at": None, "is_admin": True, "workspaces": None, "members": None,
        }
    ws = _get_active_workspace(db, user, request)
    if ws:
        plan = _effective_workspace_plan(db, ws)
        return {
            "ok": True, "plan": plan, "plan_code": plan, "current_plan": plan, "workspace_plan": plan,
            "modules": to_engine_keys(PLAN_MODULES[plan]), "module_names": PLAN_MODULES[plan], "engine_keys": to_engine_keys(PLAN_MODULES[plan]),
            "limits": PLAN_LIMITS[plan], "workspace_id": ws.id, "workspace_name": ws.name,
            "credits": _effective_credits(db, ws, plan), "credits_remaining": _effective_credits(db, ws, plan),
            "credits_per_month": PLAN_LIMITS[plan]["credits_per_month"],
            "expired": False, "expires_at": None, "is_admin": False,
        }
    try:
        stmt = select(UserSubscription).where(UserSubscription.user_id == user.id, UserSubscription.status == "active")
        subs = db.exec(stmt).all()
    except ProgrammingError:
        try: db.rollback()
        except Exception: pass
        rows = db.exec(text("SELECT plan_code, expires_at FROM usersubscription WHERE user_id = :uid AND status = 'active' LIMIT 1").bindparams(uid=user.id)).all()
        if not rows:
            return {"plan": "FREE", "plan_code": "FREE", "modules": to_engine_keys(PLAN_MODULES["FREE"]), "module_names": PLAN_MODULES["FREE"], "engine_keys": to_engine_keys(PLAN_MODULES["FREE"]), "limits": PLAN_LIMITS["FREE"], "credits": 0, "expired": True}
        plan = normalize_plan(rows[0][0])
        expires_at = rows[0][1] if len(rows[0]) > 1 else None
        return {"plan": plan, "plan_code": plan, "modules": to_engine_keys(PLAN_MODULES[plan]), "module_names": PLAN_MODULES[plan], "engine_keys": to_engine_keys(PLAN_MODULES[plan]), "limits": PLAN_LIMITS[plan], "expires_at": expires_at, "expired": bool(expires_at and expires_at < datetime.now(UTC))}
    if not subs:
        return {"plan": "FREE", "plan_code": "FREE", "modules": to_engine_keys(PLAN_MODULES["FREE"]), "module_names": PLAN_MODULES["FREE"], "engine_keys": to_engine_keys(PLAN_MODULES["FREE"]), "limits": PLAN_LIMITS["FREE"], "credits": 0, "expired": True}
    raw_plan = getattr(subs[0], "plan_name", None) or getattr(subs[0], "plan_code", None) or "FREE"
    plan = normalize_plan(raw_plan)
    return {"plan": plan, "plan_code": plan, "modules": to_engine_keys(PLAN_MODULES[plan]), "module_names": PLAN_MODULES[plan], "engine_keys": to_engine_keys(PLAN_MODULES[plan]), "limits": PLAN_LIMITS[plan], "expires_at": subs[0].expires_at, "expired": bool(subs[0].expires_at and subs[0].expires_at < datetime.now(UTC))}

@router.post("/subscribe")
def subscribe(req: SubscribeRequest, request: Request, db: Session = Depends(get_session), user=Depends(get_current_user)):
    if _is_platform_admin(user):
        return {"status": "success", "plan": "ENTERPRISE", "billing": req.billing or "monthly", "expires_at": None, "workspace_id": None, "workspace_name": None, "credits": 999999, "is_admin": True}
    plan = normalize_plan(req.plan_name)
    if plan == "FREE":
        raise HTTPException(status_code=400, detail="FREE plan needs no subscription. Use free credits or upgrade.")
    billing = req.billing.lower() if req.billing else "monthly"
    if billing not in ("monthly", "yearly"):
        raise HTTPException(status_code=400, detail="billing must be monthly or yearly")
    if not req.checkout_request_id and not req.payment_reference:
        raise HTTPException(status_code=402, detail="Payment required. Complete M-Pesa STK Push first, then retry with checkout_request_id.")
    try:
        from app.modules.wallet.models import PaymentTransaction
        stmt = select(PaymentTransaction).where(PaymentTransaction.user_id == user.id, PaymentTransaction.checkout_request_id == req.checkout_request_id if req.checkout_request_id else PaymentTransaction.receipt_number == req.payment_reference)
        tx = db.exec(stmt).first()
        if not tx or str(getattr(tx, "status", "")).upper() not in ("COMPLETED", "SUCCESS", "PAID"):
            raise HTTPException(status_code=402, detail="Payment not verified. Wait for M-Pesa confirmation, then retry.")
        expected = PLAN_YEARLY_PRICE[plan] if billing == "yearly" else PLAN_PRICE[plan]
        if int(getattr(tx, "amount", 0) or 0) < expected:
            raise HTTPException(status_code=402, detail=f"Payment amount too low for {plan} {billing}. Expected KES {expected}.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=402, detail="Payment verification unavailable. Try again in a minute.")
    ws = None
    try:
        from app.core.models import Workspace
        wid = req.workspace_id
        if not wid:
            wid = _resolve_wid(request, user)
        if wid:
            ws = db.get(Workspace, int(wid))
    except Exception:
        ws = None
    tenant_id = str(ws.id) if ws else getattr(user, "tenant_id", user.id)
    days = 365 if billing == "yearly" else PLAN_DAYS.get(plan, 30)
    now = datetime.now(UTC)
    expires_at = now + timedelta(days=days)
    db.exec(sql_delete(UserSubscription).where(UserSubscription.user_id == user.id))
    db.commit()
    for module_name in PLAN_MODULES[plan]:
        db.add(UserSubscription(tenant_id=tenant_id, user_id=user.id, module_name=module_name, plan_name=plan, plan_code=plan, payment_reference=req.payment_reference or req.checkout_request_id or "", starts_at=now, expires_at=expires_at, status="active"))
    db.commit()
    if ws:
        try:
            ws.plan = plan
            new_credits = PLAN_LIMITS[plan]["credits_per_month"]
            if new_credits is not None:
                ws.credits = new_credits
            db.add(ws); db.commit()
        except Exception:
            try: db.rollback()
            except Exception: pass
    return {"status": "success", "plan": plan, "billing": billing, "expires_at": expires_at.isoformat(), "workspace_id": ws.id if ws else None, "workspace_name": ws.name if ws else None, "credits": getattr(ws, "credits", 0) if ws else 0}
