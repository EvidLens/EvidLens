# Single source of truth for ALL 13 dashboard cards / all engines
# workspace_id == tenant_id == current_workspace_id
from sqlalchemy import or_

COOKIE_NAMES = ("workspace_id", "current_workspace_id")
SESSION_KEYS = ("workspace_id", "current_workspace_id")
HEADER_NAMES = ("x-workspace-id", "x-current-workspace-id", "x-tenant-id")

def _clean(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "None", "null", "undefined", "public", "default"):
        return None
    return s

def _is_real_wid(v):
    # "public" / "default" mean NO workspace selected, not a workspace.
    # Treating them as real caused members to fall back to personal FREE.
    return _clean(v) is not None

def get_current_workspace_id(request=None, current_user=None) -> str:
    # Order: explicit per-request sources first, user fallback last.
    # Cookie is set by POST /workspaces/switch and is the reliable
    # source after Switch. "public" in any source is skipped, not returned.
    if request is not None:
        # 1. Header - explicit API / JS call wins (e.g. Ask Lens fetch)
        try:
            headers = getattr(request, "headers", None) or {}
            for name in HEADER_NAMES:
                wid = _clean(headers.get(name))
                if wid:
                    return wid
        except Exception:
            pass
        # 2. Query param - links / redirects carrying ?workspace_id=15
        try:
            qp = getattr(request, "query_params", None) or {}
            for name in ("workspace_id", "current_workspace_id"):
                wid = _clean(qp.get(name))
                if wid:
                    return wid
        except Exception:
            pass
        # 3. Cookie - set by POST /workspaces/switch
        try:
            cookies = getattr(request, "cookies", None) or {}
            for name in COOKIE_NAMES:
                wid = _clean(cookies.get(name))
                if wid:
                    return wid
        except Exception:
            pass
        # 4. Session - set when user opens /workspaces/{id} or Switch
        try:
            sess = getattr(request, "session", None)
            if isinstance(sess, dict):
                for key in SESSION_KEYS:
                    wid = _clean(sess.get(key))
                    if wid:
                        return wid
        except Exception:
            pass
        # 5. request.state - set by middleware / AuthMiddleware
        try:
            state = getattr(request, "state", None)
            for attr in ("workspace_id", "current_workspace_id", "tenant_id"):
                wid = _clean(getattr(state, attr, None))
                if wid:
                    return wid
        except Exception:
            pass
    # 6. User fallback - safe getattr only, never assign.
    # AuthUser now HAS current_workspace_id (app/modules/auth/models.py),
    # but getattr is still used so a stale / partial user object never 500s.
    if current_user is not None:
        for attr in ("current_workspace_id", "workspace_id", "tenant_id"):
            try:
                wid = _clean(getattr(current_user, attr, None))
            except Exception:
                wid = None
            if wid:
                return wid
    return "public"

def get_workspace_id_for_user(current_user) -> str:
    if not current_user:
        return "public"
    for attr in ("current_workspace_id", "workspace_id", "tenant_id"):
        try:
            wid = _clean(getattr(current_user, attr, None))
        except Exception:
            wid = None
        if wid:
            return wid
    return "public"

def get_active_workspace_id(request=None, current_user=None) -> str:
    # Alias used by workspaces router / guards.
    return get_current_workspace_id(request, current_user)

def get_workspace_id_for_request(request=None, current_user=None) -> str:
    return get_current_workspace_id(request, current_user)

def set_workspace_cookie(response, workspace_id):
    # Switch must use this. Do NOT mutate the user object.
    wid = _clean(workspace_id) or "public"
    try:
        response.set_cookie(
            key="workspace_id",
            value=wid,
            max_age=60 * 60 * 24 * 30,
            httponly=True,
            samesite="lax",
            path="/",
        )
        response.set_cookie(
            key="current_workspace_id",
            value=wid,
            max_age=60 * 60 * 24 * 30,
            httponly=True,
            samesite="lax",
            path="/",
        )
    except Exception:
        pass
    return response

def clear_workspace_cookie(response):
    try:
        response.delete_cookie("workspace_id", path="/")
        response.delete_cookie("current_workspace_id", path="/")
    except Exception:
        pass
    return response

def workspace_filter(model, wid: str):
    """
    Shared / global tables were seeded under 'default' / 'public' / NULL,
    NOT under the workspace id. A member in workspace '15' must still see them.
    Returns a WHERE clause matching this workspace OR global rows,
    or None (no filtering) for 'public'.
    Uses the real table column, NOT getattr(model, 'workspace_id'):
    User.workspace_id is a @property, or_(property == ...) raises.
    Integer columns are compared to int only - comparing an int column
    to 'default'/'public' breaks Postgres.
    """
    if not wid or str(wid) == "public":
        return None
    col = None
    try:
        cols = getattr(getattr(model, "__table__", None), "columns", None)
        if cols is not None:
            if "workspace_id" in cols:
                col = cols["workspace_id"]
            elif "tenant_id" in cols:
                col = cols["tenant_id"]
    except Exception:
        col = None
    if col is None:
        return None
    try:
        from sqlalchemy import Integer as _Int
        is_int = isinstance(col.type, _Int)
    except Exception:
        is_int = False
    try:
        if is_int:
            try:
                wid_int = int(wid)
            except Exception:
                return None
            return or_(col == wid_int, col.is_(None))
        return or_(
            col == str(wid),
            col == "default",
            col == "public",
            col.is_(None),
            col == "",
        )
    except Exception:
        try:
            return col == str(wid)
        except Exception:
            return None
