from fastapi import Depends, HTTPException, Request
from sqlmodel import Session, select
from datetime import datetime, timezone
from app.modules.auth.models import AuthUser, UserRole
from app.core.db import get_session as get_db

try:
    from app.core.models import KenyaLensSubscription
except ImportError:
    KenyaLensSubscription = None

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def _get_user_id_from_request(request: Request):
    try:
        sess = request.session.get("user_id") if hasattr(request, "session") else None
        if sess:
            return str(sess)
    except Exception:
        pass
    for key in ("user_id", "session", "auth_user_id"):
        try:
            v = request.cookies.get(key)
            if v and str(v).isdigit():
                return str(v)
        except Exception:
            continue
    auth = request.headers.get("Authorization")
    if auth and auth.startswith("Bearer "):
        token = auth.replace("Bearer ", "").strip()
        if token.isdigit():
            return token
    return None

def _workspace_id_from_request(request: Request):
    # Workspace lives in session / cookie ONLY. Never assign to user.
    # AuthUser has no current_workspace_id field, so
    # user.current_workspace_id = ... raises
    # "'AuthUser' object has no field 'current_workspace_id'" -> 500.
    try:
        sess = getattr(request, "session", None)
        if isinstance(sess, dict):
            for k in ("current_workspace_id", "workspace_id"):
                v = sess.get(k)
                if v not in (None, "", "public"):
                    return str(v)
    except Exception:
        pass
    try:
        cookies = getattr(request, "cookies", None) or {}
        for k in ("workspace_id", "current_workspace_id"):
            v = cookies.get(k)
            if v not in (None, "", "public"):
                return str(v)
    except Exception:
        pass
    try:
        v = request.headers.get("x-workspace-id")
        if v not in (None, "", "public"):
            return str(v)
    except Exception:
        pass
    return None

def _attach_workspace_id(user, request: Request):
    # Best-effort only, never crash. object.__setattr__ bypasses
    # Pydantic / SQLModel field validation so a missing field does not 500.
    # Readers must still use getattr(user, "current_workspace_id", None),
    # the canonical source is get_current_workspace_id(request, user).
    if user is None:
        return user
    wid = _workspace_id_from_request(request)
    if wid is None:
        try:
            wid = getattr(user, "current_workspace_id", None)
        except Exception:
            wid = None
    if wid in (None, "", "public"):
        return user
    for attr in ("current_workspace_id", "workspace_id"):
        try:
            object.__setattr__(user, attr, wid)
        except Exception:
            pass
    return user

async def get_current_user(request: Request, db: Session = Depends(get_db)) -> AuthUser:
    user_id = _get_user_id_from_request(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        uid = int(user_id)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid session")
    user = db.exec(select(AuthUser).where(AuthUser.id == uid)).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    return _attach_workspace_id(user, request)

async def get_current_user_optional(request: Request, db: Session = Depends(get_db)):
    try:
        user_id = _get_user_id_from_request(request)
        if not user_id:
            return None
        try:
            uid = int(user_id)
        except Exception:
            return None
        user = db.exec(select(AuthUser).where(AuthUser.id == uid)).first()
        if user and not user.is_active:
            return None
        return _attach_workspace_id(user, request) if user else None
    except Exception:
        return None

async def require_active_subscription(current_user: AuthUser = Depends(get_current_user), db: Session = Depends(get_db)):
    if KenyaLensSubscription is None:
        return current_user
    sub = db.exec(select(KenyaLensSubscription).where(KenyaLensSubscription.user_id == current_user.id)).first()
    if not sub:
        return current_user
    if sub.status != "active":
        raise HTTPException(status_code=402, detail="Subscription not active")
    if sub.expires_at and sub.expires_at < _utcnow():
        raise HTTPException(status_code=402, detail="Subscription expired")
    return current_user

async def require_admin(current_user: AuthUser = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

async def get_optional_user(request: Request, db: Session = Depends(get_db)):
    return await get_current_user_optional(request, db)
