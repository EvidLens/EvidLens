from fastapi import APIRouter, Depends, Request, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from sqlalchemy import text
from typing import Optional
import logging, secrets, hashlib
from datetime import datetime, timedelta, timezone
from app.core.db import get_session as get_db
from app.core.guards import get_current_user
from app.core.models import User
from app.core.plans import PLANS, get_plan, check_workspace_limit, check_member_limit, is_admin as plans_is_admin
from app.core.workspace import get_active_workspace_id, get_member_role, can_admin, can_access, log_audit
from app.core.workspace_context import get_current_workspace_id, set_workspace_cookie

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])
templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger("evidlens.workspaces")
try:
    from app.core.models import Workspace, WorkspaceMember, WorkspaceInvite
    HAS_MODEL = True
except Exception:
    HAS_MODEL = False; Workspace = WorkspaceMember = WorkspaceInvite = None
try:
    from app.modules.auth.models import AuthUser
    HAS_AUTH_USER = True
except Exception:
    HAS_AUTH_USER = False; AuthUser = None

HARDCODED_ADMINS = {"kijjoo98@gmail.com"}
UTC = timezone.utc
ROLES = ["owner", "admin", "member", "viewer"]
TEMPLATES = {"agri": {"sector": "Agriculture", "categories": ["product", "pricing", "expansion"]}, "fmcg": {"sector": "FMCG", "categories": ["product", "pricing", "marketing", "digital"]}, "fintech": {"sector": "Fintech", "categories": ["product", "pricing", "regulatory", "partnership"]}}

def _normalize_plan(raw) -> str:
    try:
        from app.core.guards import normalize_plan
        return normalize_plan(raw)
    except Exception:
        return str(raw or "FREE").strip().upper() or "FREE"

def _owner_effective_plan(db, owner_id) -> str | None:
    # OWNER'S OWN plan only. Never current workspace, never member's plan.
    # Returns None if owner has NO paid subscription -> caller falls back to FREE / ws.plan.
    # FIX: removed plans_is_admin(owner) -> ENTERPRISE. Staff/admin ROLE is not a subscription.
    if not owner_id:
        return None
    try:
        owner = None
        if HAS_AUTH_USER and AuthUser is not None:
            owner = db.get(AuthUser, int(owner_id))
        if owner is None:
            try:
                owner = db.get(User, int(owner_id))
            except Exception:
                owner = None
        if owner is not None:
            email = (getattr(owner, "email", "") or "").strip().lower()
            if email in HARDCODED_ADMINS:
                return "ENTERPRISE"
            # Owner's own AuthUser.plan counts ONLY if it is a real paid plan
            # stored at signup/upgrade. FREE/BASIC are real too - return them.
            # Do NOT return ENTERPRISE here unless it came from subscription below.
            own = _normalize_plan(getattr(owner, "plan", None))
            if own in ("FREE", "BASIC", "PROFESSIONAL"):
                # Keep it as fallback, but subscription below overrides it
                pass
            else:
                own = None
        else:
            own = None
    except Exception:
        own = None
    try:
        from app.core.models import UserSubscription
        sub = db.exec(select(UserSubscription).where(UserSubscription.user_id == int(owner_id), UserSubscription.status == "active", UserSubscription.expires_at > datetime.now(UTC))).first()
        if not sub:
            sub = db.exec(select(UserSubscription).where(UserSubscription.user_id == int(owner_id), UserSubscription.status == "active")).first()
        if sub:
            for attr in ("plan_name", "plan_code", "plan"):
                v = getattr(sub, attr, None)
                if v:
                    return _normalize_plan(v)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    # No active subscription -> return owner's own stored plan if FREE/BASIC/PROFESSIONAL, else None (caller -> FREE)
    return own if 'own' in locals() and own else None

def _effective_plan_for_ws(db, ws) -> str:
    # Plan for THIS workspace = its OWNER's subscription. Member's plan is ignored.
    if not ws:
        return "FREE"
    owner_plan = _owner_effective_plan(db, getattr(ws, "owner_id", None))
    if owner_plan:
        return owner_plan
    # No subscription -> workspace's own stored plan, default FREE. NEVER ENTERPRISE by default.
    ws_plan = _normalize_plan(getattr(ws, "plan", None))
    if ws_plan in ("FREE", "BASIC", "PROFESSIONAL", "ENTERPRISE"):
        return ws_plan
    return "FREE"

def _sync_ws_plan_in_memory(db, ws):
    try:
        ws.plan = _effective_plan_for_ws(db, ws)
    except Exception:
        pass
    return ws

def _resolve_user_id(request, current_user):
    if current_user is not None and getattr(current_user, "id", None) is not None:
        return getattr(current_user, "id"), getattr(current_user, "email", None)
    try:
        uid = request.session.get("user_id")
        if uid is not None: return int(uid), request.session.get("email")
    except Exception: pass
    try:
        uid = request.cookies.get("user_id")
        if uid is not None: return int(uid), None
    except Exception: pass
    return None, None

def _get_real_user(db, request, current_user):
    user_id, email = _resolve_user_id(request, current_user)
    if email is None and current_user is not None: email = getattr(current_user, "email", None)
    if HAS_AUTH_USER and AuthUser is not None:
        try:
            if user_id is not None:
                real = db.get(AuthUser, user_id)
                if real: return real
        except Exception: pass
        try:
            if email:
                rows = db.exec(select(AuthUser).where(AuthUser.email == email)).all()
                if rows: return rows[0]
        except Exception: pass
    try:
        if user_id is not None:
            real = db.get(User, user_id)
            if real: return real
    except Exception: pass
    return None

def _is_json(request):
    a = (request.headers.get("accept", "") or "").lower(); c = (request.headers.get("content-type", "") or "").lower()
    return "application/json" in a or "application/json" in c

def _clean(e):
    m = str(e)
    if "violates foreign key" in m.lower() or "ForeignKeyViolation" in m: return "Account sync failed. Logout, login again."
    if len(m) > 120 or "INSERT INTO" in m or "sqlalchemy" in m: return "Failed. Please try again."
    return m or "Failed."

async def _form_or_json(request, fields):
    try:
        if "application/json" in (request.headers.get("content-type", "") or "").lower():
            b = await request.json()
            if isinstance(b, dict): return b
    except Exception: pass
    try:
        f = await request.form()
        return {k: f.get(k) for k in fields}
    except Exception: return {}

def _count_owned(db, uid):
    try: return db.execute(text("SELECT COUNT(*) FROM workspaces WHERE owner_id=:u"), {"u": uid}).fetchone()[0]
    except Exception: return 0
def _count_members(db, wid):
    try: return db.execute(text("SELECT COUNT(*) FROM workspace_members WHERE workspace_id=:w"), {"w": wid}).fetchone()[0]
    except Exception: return 0

def _members_for(db, wid):
    try:
        rows = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == wid)).all()
        return [{"user_id": m.user_id, "full_name": getattr(m, "full_name", None) or getattr(m, "email", "User"), "email": getattr(m, "email", ""), "role": getattr(m, "role", "member") or "member"} for m in rows]
    except Exception: return []

def _set_current_workspace(request, response, wid):
    try:
        request.session["current_workspace_id"] = wid
        request.session["workspace_id"] = wid
    except Exception:
        pass
    if response is not None:
        try:
            set_workspace_cookie(response, wid)
        except Exception:
            pass
    return response

def _current_wid(request, current_user, real=None):
    try:
        wid = get_current_workspace_id(request, current_user)
        if wid and str(wid) != "public":
            return wid
    except Exception:
        pass
    try:
        wid = get_active_workspace_id(request, real or current_user)
        if wid and str(wid) != "public":
            return wid
    except Exception:
        pass
    return None

def _personal_workspace_id(db, user_id):
    # Personal = first workspace I OWN. Created at signup / on demand.
    # This is where a removed member falls back to.
    if not user_id:
        return None
    try:
        ws = db.exec(select(Workspace).where(Workspace.owner_id == int(user_id)).order_by(Workspace.id)).first()
        if ws:
            return ws.id
        return None
    except Exception:
        return None

def _get_or_create_personal_workspace(db, real):
    pid = _personal_workspace_id(db, real.id)
    if pid:
        return db.get(Workspace, pid)
    # No personal workspace -> create with MY OWN plan only, never current workspace plan
    my_plan = _owner_effective_plan(db, real.id) or _normalize_plan(getattr(real, "plan", None)) or "FREE"
    if my_plan not in ("FREE", "BASIC", "PROFESSIONAL", "ENTERPRISE"):
        my_plan = "FREE"
    try:
        _credits = PLANS.get(my_plan, PLANS["FREE"]).get("credits_per_month")
    except Exception:
        _credits = 0
    ws = Workspace(name=f"{getattr(real, 'full_name', None) or 'My'} Workspace", owner_id=real.id, plan=my_plan, credits=_credits if _credits is not None else 0, currency="KES")
    db.add(ws); db.commit(); db.refresh(ws)
    try:
        db.add(WorkspaceMember(workspace_id=ws.id, user_id=real.id, role="owner", full_name=getattr(real, "full_name", None), email=getattr(real, "email", ""))); db.commit()
    except Exception:
        try: db.rollback()
        except Exception: pass
    return ws

def _revert_to_personal(request, response, db, real):
    # Removed member -> personal workspace + personal plan, instantly
    ws = _get_or_create_personal_workspace(db, real)
    if ws:
        return _set_current_workspace(request, response, ws.id)
    return response

@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
async def list_workspaces(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    workspaces, cur_id = [], None
    if real:
        cur_id = _current_wid(request, current_user, real)
        # If cookie points to a workspace I'm no longer a member of, ignore it -> personal
        if cur_id:
            try:
                if not can_access(db, int(cur_id), real.id):
                    personal = _get_or_create_personal_workspace(db, real)
                    cur_id = str(personal.id) if personal else None
            except Exception:
                pass
        try:
            rows = db.execute(text("SELECT DISTINCT w.id, w.name, w.plan, w.credits, w.sector, w.county, w.owner_id FROM workspaces w LEFT JOIN workspace_members m ON m.workspace_id=w.id WHERE w.owner_id=:u OR m.user_id=:u ORDER BY w.id DESC"), {"u": real.id}).fetchall()
            for r in rows:
                _ws = type("W", (), {"plan": r[2], "owner_id": r[6]})()
                eff = _effective_plan_for_ws(db, _ws)
                workspaces.append({"id": r[0], "name": r[1], "plan": eff, "effective_plan": eff, "plan_code": eff, "credits": r[3] or 0, "sector": r[4], "county": r[5], "owner_id": r[6], "members": _members_for(db, r[0]), "member_count": _count_members(db, r[0])})
        except Exception as e:
            logger.exception(e)
            try: db.rollback()
            except Exception: pass
    invites = []
    if real and HAS_MODEL:
        try:
            rows = db.exec(select(WorkspaceInvite).where(WorkspaceInvite.email == getattr(real, "email", ""), WorkspaceInvite.accepted_at == None)).all()
            for inv in rows:
                ws = db.get(Workspace, inv.workspace_id)
                if ws: invites.append({"id": inv.id, "token": inv.token, "workspace_name": ws.name, "role": inv.role})
        except Exception: pass
    plan_code = "FREE"
    if cur_id:
        for w in workspaces:
            if str(w["id"]) == str(cur_id):
                plan_code = w["plan"]
                break
    elif workspaces:
        plan_code = workspaces[0]["plan"]
    return templates.TemplateResponse("workspaces.html", {"request": request, "current_user": current_user, "user": current_user, "workspaces": workspaces, "current_workspace_id": cur_id, "invites": invites, "plan_code": plan_code, "effective_plan": plan_code})

@router.post("/create")
async def create_workspace(request: Request, name: Optional[str] = Form(None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    is_json = _is_json(request)
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    body = await _form_or_json(request, ["name", "sector", "county", "template", "currency"])
    name = (name or body.get("name") or "").strip()
    if not name: return JSONResponse({"ok": False, "error": "Workspace name is required"}, status_code=400)
    if len(name) > 80: name = name[:80]
    # FIX: new workspace inherits ONLY MY OWN subscription / stored plan.
    # NEVER the plan of the workspace I am currently sitting in.
    cur_plan_code = _owner_effective_plan(db, real.id) or _normalize_plan(getattr(real, "plan", None)) or "FREE"
    if cur_plan_code not in ("FREE", "BASIC", "PROFESSIONAL", "ENTERPRISE"):
        cur_plan_code = "FREE"
    allowed, err = check_workspace_limit(cur_plan_code, _count_owned(db, real.id))
    if not allowed: return JSONResponse({"ok": False, "error": err}, status_code=403)
    try:
        _plan_key = _normalize_plan(cur_plan_code)
        _credits = PLANS.get(_plan_key, PLANS["FREE"]).get("credits_per_month")
        ws = Workspace(name=name, owner_id=real.id, plan=_plan_key, credits=_credits if _credits is not None else 0, sector=body.get("sector"), county=body.get("county"), currency=body.get("currency") or "KES")
        db.add(ws); db.commit(); db.refresh(ws)
        try:
            db.add(WorkspaceMember(workspace_id=ws.id, user_id=real.id, role="owner", full_name=getattr(real, "full_name", None), email=getattr(real, "email", ""))); db.commit()
        except Exception:
            try: db.rollback()
            except Exception: pass
        tpl = TEMPLATES.get((body.get("template") or "").lower())
        if tpl:
            try:
                db.execute(text("UPDATE competitive_settings SET monitoring_categories=:c WHERE workspace_id=:w"), {"c": str(tpl["categories"]).replace("'", '"'), "w": str(ws.id)})
                db.commit()
            except Exception:
                try: db.rollback()
                except Exception: pass
        log_audit(db, ws.id, real.id, "workspace_created", "workspace", ws.id, None, name)
    except Exception as e:
        logger.exception(e)
        try: db.rollback()
        except Exception: pass
        return JSONResponse({"ok": False, "error": _clean(e)}, status_code=500)
    if is_json:
        resp = JSONResponse({"ok": True, "workspace": {"id": ws.id, "name": ws.name}})
    else:
        resp = RedirectResponse("/workspaces", status_code=303)
    return _set_current_workspace(request, resp, ws.id)

@router.post("/switch")
async def switch_workspace(request: Request, workspace_id: Optional[int] = Form(None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    is_json = _is_json(request)
    if workspace_id is None:
        body = await _form_or_json(request, ["workspace_id", "id"]); workspace_id = body.get("workspace_id") or body.get("id")
        if workspace_id is not None:
            try: workspace_id = int(workspace_id)
            except Exception: pass
    if workspace_id is None: return JSONResponse({"ok": False, "error": "Workspace id required"}, status_code=400)
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    ws = db.get(Workspace, workspace_id)
    if not ws or not can_access(db, ws.id, real.id): return JSONResponse({"ok": False, "error": "You are not a member of this workspace"}, status_code=403)
    try:
        log_audit(db, ws.id, real.id, "workspace_switched", "workspace", ws.id)
    except Exception as e: return JSONResponse({"ok": False, "error": _clean(e)}, status_code=500)
    if is_json:
        resp = JSONResponse({"ok": True, "workspace_id": workspace_id})
    else:
        resp = RedirectResponse("/workspaces", status_code=303)
    return _set_current_workspace(request, resp, workspace_id)

@router.post("/{workspace_id}/invite")
async def invite_member(request: Request, workspace_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    ws = db.get(Workspace, workspace_id)
    if not ws: return JSONResponse({"ok": False, "error": "Workspace not found"}, status_code=404)
    if not can_admin(db, ws.id, real.id): return JSONResponse({"ok": False, "error": "Only owner / admin can invite"}, status_code=403)
    body = await _form_or_json(request, ["email", "role"])
    email = str(body.get("email") or "").strip().lower(); role = str(body.get("role") or "member").lower()
    if not email or "@" not in email: return JSONResponse({"ok": False, "error": "Valid email required"}, status_code=400)
    if role not in ["admin", "member", "viewer"]: return JSONResponse({"ok": False, "error": "Role must be admin, member or viewer"}, status_code=400)
    _sync_ws_plan_in_memory(db, ws)
    allowed, err = check_member_limit(ws, _count_members(db, workspace_id))
    if not allowed: return JSONResponse({"ok": False, "error": err}, status_code=403)
    try:
        target = None
        if HAS_AUTH_USER and AuthUser is not None: target = db.exec(select(AuthUser).where(AuthUser.email == email)).first()
        if not target: target = db.exec(select(User).where(User.email == email)).first()
        if target:
            if target.id == ws.owner_id: return JSONResponse({"ok": False, "error": "Already the owner"}, status_code=400)
            existing = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == target.id)).first()
            if existing: return JSONResponse({"ok": False, "error": "Already a member"}, status_code=400)
            db.add(WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=role, full_name=getattr(target, "full_name", None), email=email)); db.commit()
            log_audit(db, ws.id, real.id, "member_invited", "member", target.id, None, email)
            return JSONResponse({"ok": True, "member": {"email": email, "role": role}, "joined": True})
        token = secrets.token_urlsafe(24)
        inv = WorkspaceInvite(workspace_id=workspace_id, email=email, role=role, token=token, invited_by=real.id, expires_at=datetime.utcnow() + timedelta(days=7))
        db.add(inv); db.commit()
        log_audit(db, ws.id, real.id, "invite_sent", "invite", inv.id, None, email)
        return JSONResponse({"ok": True, "invite": {"email": email, "role": role, "token": token, "link": f"/workspaces/join/{token}"}, "joined": False})
    except Exception as e:
        try: db.rollback()
        except Exception: pass
        return JSONResponse({"ok": False, "error": _clean(e)}, status_code=500)

@router.get("/join/{token}", response_class=HTMLResponse)
async def join_via_token(request: Request, token: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    if not real: return RedirectResponse(f"/login?next=/workspaces/join/{token}", status_code=303)
    inv = db.exec(select(WorkspaceInvite).where(WorkspaceInvite.token == token)).first()
    if not inv or inv.accepted_at: return RedirectResponse("/workspaces?error=Invite+invalid", status_code=303)
    if inv.expires_at and inv.expires_at < datetime.utcnow(): return RedirectResponse("/workspaces?error=Invite+expired", status_code=303)
    if inv.email.lower() != (getattr(real, "email", "") or "").lower():
        return RedirectResponse("/workspaces?error=Invite+is+for+another+email", status_code=303)
    try:
        existing = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == inv.workspace_id, WorkspaceMember.user_id == real.id)).first()
        if not existing:
            db.add(WorkspaceMember(workspace_id=inv.workspace_id, user_id=real.id, role=inv.role, full_name=getattr(real, "full_name", None), email=real.email))
        inv.accepted_at = datetime.utcnow(); db.add(inv)
        db.commit()
        log_audit(db, inv.workspace_id, real.id, "invite_accepted", "workspace", inv.workspace_id)
    except Exception as e:
        try: db.rollback()
        except Exception: pass
        return RedirectResponse("/workspaces?error=Join+failed", status_code=303)
    resp = RedirectResponse("/workspaces", status_code=303)
    return _set_current_workspace(request, resp, inv.workspace_id)

@router.post("/{workspace_id}/members/{member_user_id}/role")
async def change_role(request: Request, workspace_id: int, member_user_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    ws = db.get(Workspace, workspace_id)
    if not ws: return JSONResponse({"ok": False, "error": "Workspace not found"}, status_code=404)
    if not can_admin(db, ws.id, real.id): return JSONResponse({"ok": False, "error": "Only owner / admin"}, status_code=403)
    body = await _form_or_json(request, ["role"]); role = str(body.get("role") or "").lower()
    if role not in ["admin", "member", "viewer"]: return JSONResponse({"ok": False, "error": "Role must be admin, member or viewer"}, status_code=400)
    if member_user_id == ws.owner_id: return JSONResponse({"ok": False, "error": "Cannot change owner role. Transfer ownership."}, status_code=400)
    if role == "admin" and get_member_role(db, ws.id, real.id) != "owner": return JSONResponse({"ok": False, "error": "Only owner can promote to admin"}, status_code=403)
    row = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == member_user_id)).first()
    if not row: return JSONResponse({"ok": False, "error": "Member not found"}, status_code=404)
    old = row.role; row.role = role; db.add(row); db.commit()
    log_audit(db, ws.id, real.id, "member_role_changed", "member", member_user_id, old, role)
    return JSONResponse({"ok": True, "user_id": member_user_id, "role": role})

@router.post("/{workspace_id}/members/{member_user_id}/remove")
async def remove_member(request: Request, workspace_id: int, member_user_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    ws = db.get(Workspace, workspace_id)
    if not ws: return JSONResponse({"ok": False, "error": "Workspace not found"}, status_code=404)
    if not can_admin(db, ws.id, real.id) and member_user_id != real.id: return JSONResponse({"ok": False, "error": "Only owner / admin"}, status_code=403)
    if member_user_id == ws.owner_id: return JSONResponse({"ok": False, "error": "Cannot remove owner. Transfer first."}, status_code=400)
    row = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == member_user_id)).first()
    if not row: return JSONResponse({"ok": False, "error": "Member not found"}, status_code=404)
    db.delete(row); db.commit(); log_audit(db, ws.id, real.id, "member_removed", "member", member_user_id)
    # FIX: removed member -> back to personal workspace + personal plan.
    # If I removed MYSELF, revert my session/cookie now.
    # If admin removed SOMEONE ELSE, that person is reverted on their next request
    # by list_workspaces() membership check + main.py resolve (see next file).
    if member_user_id == real.id:
        resp = JSONResponse({"ok": True, "reverted_to_personal": True})
        return _revert_to_personal(request, resp, db, real)
    return JSONResponse({"ok": True, "reverted_to_personal": False})

@router.post("/{workspace_id}/transfer-ownership")
async def transfer_ownership(request: Request, workspace_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    ws = db.get(Workspace, workspace_id)
    if not ws: return JSONResponse({"ok": False, "error": "Workspace not found"}, status_code=404)
    if ws.owner_id != real.id: return JSONResponse({"ok": False, "error": "Only owner can transfer"}, status_code=403)
    body = await _form_or_json(request, ["user_id", "new_owner_id"]); new_owner = body.get("user_id") or body.get("new_owner_id")
    if not new_owner: return JSONResponse({"ok": False, "error": "New owner required"}, status_code=400)
    new_owner = int(new_owner)
    row = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == new_owner)).first()
    if not row: return JSONResponse({"ok": False, "error": "New owner must be a member first"}, status_code=400)
    old_id = ws.owner_id; ws.owner_id = new_owner; db.add(ws); row.role = "owner"; db.add(row)
    old_row = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == old_id)).first()
    if old_row: old_row.role = "admin"; db.add(old_row)
    else: db.add(WorkspaceMember(workspace_id=workspace_id, user_id=old_id, role="admin", full_name=getattr(real, "full_name", None), email=getattr(real, "email", "")))
    db.commit(); log_audit(db, ws.id, real.id, "ownership_transferred", "workspace", ws.id, old_id, new_owner)
    return JSONResponse({"ok": True, "new_owner_id": new_owner})

@router.post("/{workspace_id}/delete")
async def delete_workspace(request: Request, workspace_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    if not real: return JSONResponse({"ok": False, "error": "Session expired."}, status_code=401)
    ws = db.get(Workspace, workspace_id)
    if not ws: return JSONResponse({"ok": False, "error": "Workspace not found"}, status_code=404)
    if ws.owner_id != real.id: return JSONResponse({"ok": False, "error": "Only owner can delete"}, status_code=403)
    was_current = str(_current_wid(request, current_user, real) or "") == str(workspace_id)
    try:
        for tbl in ["competitors", "price_data", "market_metrics", "risks", "social_mentions", "knowledge_chunks", "export_opportunities", "competitive_settings", "competitive_integrations", "audit_logs"]:
            try: db.execute(text(f"DELETE FROM {tbl} WHERE workspace_id = :w"), {"w": str(workspace_id)})
            except Exception:
                try: db.rollback()
                except Exception: pass
        try: db.execute(text("DELETE FROM reports WHERE tenant_id = :w"), {"w": str(workspace_id)})
        except Exception: pass
        db.execute(text("DELETE FROM workspace_members WHERE workspace_id=:w"), {"w": workspace_id})
        db.execute(text("DELETE FROM workspace_invites WHERE workspace_id=:w"), {"w": workspace_id})
        db.delete(ws); db.commit()
    except Exception as e:
        try: db.rollback()
        except Exception: pass
        return JSONResponse({"ok": False, "error": _clean(e)}, status_code=500)
    resp = JSONResponse({"ok": True})
    if was_current:
        # FIX: deleted workspace -> personal, not public / empty
        return _revert_to_personal(request, resp, db, real)
    return resp

@router.get("/{workspace_id}", response_class=HTMLResponse)
async def workspace_detail(request: Request, workspace_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    real = _get_real_user(db, request, current_user)
    ws = None; members = []; my_role = None; audit_list = []
    if real:
        ws = db.get(Workspace, workspace_id)
        my_role = get_member_role(db, workspace_id, real.id) if ws else None
        if not my_role: ws = None
        if ws:
            members = _members_for(db, workspace_id)
            try:
                audit = db.execute(text("SELECT user_id, action, entity_type, created_at FROM audit_logs WHERE workspace_id=:w ORDER BY id DESC LIMIT 30"), {"w": str(workspace_id)}).fetchall()
                audit_list = [{"user_id": a[0], "action": a[1], "entity": a[2], "at": str(a[3])} for a in audit]
            except Exception: audit_list = []
    if not ws: return RedirectResponse("/workspaces?error=Not+found", status_code=303)
    eff = _effective_plan_for_ws(db, ws)
    resp = templates.TemplateResponse("workspaces.html", {"request": request, "current_user": current_user, "user": current_user, "workspaces": [{"id": ws.id, "name": ws.name, "plan": eff, "effective_plan": eff, "plan_code": eff, "credits": ws.credits, "sector": getattr(ws, "sector", None), "county": getattr(ws, "county", None), "members": members, "member_count": len(members), "owner_id": ws.owner_id}], "current_workspace_id": workspace_id, "detail_mode": True, "my_role": my_role, "audit": audit_list, "plan_code": eff, "effective_plan": eff})
    return _set_current_workspace(request, resp, workspace_id)
