from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import RedirectResponse
from fastapi.responses import JSONResponse

PUBLIC_PATHS = [
    "/auth", "/login", "/register", "/signup", "/signin", "/do-login", "/do-signup",
    "/forgot-password", "/forgot", "/reset-password", "/privacy", "/terms", "/dpa",
    "/pricing", "/welcome", "/health", "/docs", "/redoc", "/openapi.json",
    "/static", "/favicon.ico", "/robots.txt", "/api/auth", "/api/public",
]
PROTECTED_PAGE_PREFIXES = [
    "/dashboard", "/competitive", "/market", "/location", "/voice", "/kb", "/policy",
    "/reports", "/funding", "/history", "/stats", "/settings", "/wallet", "/workspaces",
    "/ai", "/billing", "/about", "/contact", "/help", "/changelog", "/security", "/risk",
]
PUBLIC_READ_API_PREFIXES = ["/api/data/", "/api/meta/", "/analysis/"]

# Workspace keys, in priority order: session > cookie > header
def _clean_wid(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "None", "null", "undefined", "public", "default"):
        return None
    return s

def _resolve_workspace_id(db, user_id, request):
    # Returns (resolved_wid, is_personal_fallback)
    # If cookie says workspace 15 but user is NOT owner/member of 15
    # -> return personal workspace (first workspace user OWNS).
    # Removed member -> personal instantly, on next request, no logout needed.
    raw = None
    try:
        raw = _clean_wid(request.session.get("current_workspace_id") or request.session.get("workspace_id"))
    except Exception:
        pass
    if not raw:
        try:
            raw = _clean_wid(request.cookies.get("current_workspace_id") or request.cookies.get("workspace_id"))
        except Exception:
            pass
    if not raw:
        try:
            raw = _clean_wid(request.headers.get("x-workspace-id") or request.headers.get("x-current-workspace-id"))
        except Exception:
            pass
    if not user_id:
        return raw or "public", False
    # No workspace in request -> personal
    if not raw:
        personal = _personal_workspace_id(db, user_id)
        return personal or "public", True
    # Validate membership: owner OR WorkspaceMember row
    try:
        from app.core.models import Workspace, WorkspaceMember
        from sqlmodel import select
        try:
            wid_int = int(raw)
        except Exception:
            personal = _personal_workspace_id(db, user_id)
            return personal or "public", True
        ws = db.get(Workspace, wid_int) if db is not None else None
        if ws is None:
            personal = _personal_workspace_id(db, user_id)
            return personal or "public", True
        if ws.owner_id == int(user_id):
            return str(ws.id), False
        if db is not None:
            m = db.exec(select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == wid_int,
                WorkspaceMember.user_id == int(user_id),
            )).first()
            if m:
                return str(ws.id), False
        # Not owner, not member -> REMOVED / stale cookie -> personal
        personal = _personal_workspace_id(db, user_id)
        return personal or "public", True
    except Exception:
        # Never 500 on middleware. Fall back to raw, downstream re-checks.
        return raw, False

def _personal_workspace_id(db, user_id):
    if db is None or not user_id:
        return None
    try:
        from app.core.models import Workspace
        from sqlmodel import select
        ws = db.exec(select(Workspace).where(Workspace.owner_id == int(user_id)).order_by(Workspace.id)).first()
        return str(ws.id) if ws else None
    except Exception:
        return None

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        for p in PUBLIC_PATHS:
            if path == p or path.startswith(p + "/"):
                return await call_next(request)

        has_auth = False
        user_id = None
        try:
            uid = request.session.get("user_id")
            if uid is not None and str(uid).isdigit():
                has_auth = True
                user_id = int(uid)
                request.state.user_id = int(uid)
        except Exception:
            pass
        if not has_auth:
            for key in ("user_id", "auth_user_id"):
                v = request.cookies.get(key)
                if v and str(v).isdigit():
                    has_auth = True
                    user_id = int(v)
                    try:
                        request.state.user_id = int(v)
                    except Exception:
                        pass
                    break

        # --- WORKSPACE RESOLUTION, every request, even for "/" ---
        # This is what makes removal instant. Do NOT trust cookie alone.
        resolved_wid = "public"
        needs_cookie_fix = False
        if has_auth and user_id is not None:
            try:
                from app.core.db import get_session as _get_session
                db_gen = _get_session()
                db = next(db_gen)
                try:
                    resolved_wid, needs_cookie_fix = _resolve_workspace_id(db, user_id, request)
                finally:
                    try:
                        next(db_gen, None)
                    except Exception:
                        pass
                    try:
                        db.close()
                    except Exception:
                        pass
            except Exception:
                # DB unavailable -> fall back to session/cookie, downstream re-checks
                try:
                    resolved_wid = _clean_wid(request.session.get("current_workspace_id") or request.session.get("workspace_id") or request.cookies.get("current_workspace_id")) or "public"
                except Exception:
                    resolved_wid = "public"
            # Store for main.py / routers: they MUST use this, not raw cookie
            request.state.workspace_id = resolved_wid
            request.state.current_workspace_id = resolved_wid
            request.state.tenant_id = resolved_wid
            # Fix session in-place so next request is already correct
            if resolved_wid != "public":
                try:
                    request.session["current_workspace_id"] = resolved_wid
                    request.session["workspace_id"] = resolved_wid
                except Exception:
                    pass
        else:
            request.state.workspace_id = "public"
            request.state.current_workspace_id = "public"
            request.state.tenant_id = "public"

        if path == "/":
            resp = await call_next(request)
            # If we reverted to personal, fix the cookie on the way out
            if has_auth and needs_cookie_fix and resolved_wid != "public":
                try:
                    resp.set_cookie(key="workspace_id", value=resolved_wid, max_age=60*60*24*30, httponly=True, samesite="lax", path="/")
                    resp.set_cookie(key="current_workspace_id", value=resolved_wid, max_age=60*60*24*30, httponly=True, samesite="lax", path="/")
                except Exception:
                    pass
            return resp

        is_protected_page = False
        for prefix in PROTECTED_PAGE_PREFIXES:
            if path == prefix or path.startswith(prefix + "/"):
                is_protected_page = True
                break
        if is_protected_page:
            if not has_auth:
                accept = request.headers.get("accept", "")
                if "application/json" in accept:
                    return JSONResponse(status_code=401, content={"detail": "Not authenticated - please login"})
                if "text/html" in accept or "text/" in accept or accept == "" or "*/*" in accept:
                    return RedirectResponse(url="/login", status_code=302)
                return JSONResponse(status_code=401, content={"detail": "Not authenticated - please login"})
            resp = await call_next(request)
            if needs_cookie_fix and resolved_wid != "public":
                try:
                    resp.set_cookie(key="workspace_id", value=resolved_wid, max_age=60*60*24*30, httponly=True, samesite="lax", path="/")
                    resp.set_cookie(key="current_workspace_id", value=resolved_wid, max_age=60*60*24*30, httponly=True, samesite="lax", path="/")
                except Exception:
                    pass
            return resp

        if path.startswith("/api/"):
            if not has_auth:
                for pub in PUBLIC_READ_API_PREFIXES:
                    if path.startswith(pub):
                        return await call_next(request)
                accept = request.headers.get("accept", "")
                if "application/json" in accept:
                    return JSONResponse(status_code=401, content={"detail": "Not authenticated"})
                return JSONResponse(status_code=401, content={"detail": "Not authenticated"})
        resp = await call_next(request)
        if has_auth and needs_cookie_fix and resolved_wid != "public":
            try:
                resp.set_cookie(key="workspace_id", value=resolved_wid, max_age=60*60*24*30, httponly=True, samesite="lax", path="/")
                resp.set_cookie(key="current_workspace_id", value=resolved_wid, max_age=60*60*24*30, httponly=True, samesite="lax", path="/")
            except Exception:
                pass
        return resp
