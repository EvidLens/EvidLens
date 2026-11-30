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
    if s in ("", "None", "null", "undefined"):
        return None
    return s

def get_current_workspace_id(request=None, current_user=None) -> str:
    # 1. Cookie - set by POST /workspaces/switch.
    #    This is the ONLY reliable source after Switch. Session alone
    #    fails if SessionMiddleware is missing / cookie is HttpOnly.
    if request is not None:
        try:
            cookies = getattr(request, "cookies", None) or {}
            for name in COOKIE_NAMES:
                wid = _clean(cookies.get(name))
                if wid:
                    return wid
        except Exception:
            pass
        # 2. Session - set when user opens /workspaces/{id}
        try:
            sess = getattr(request, "session", None)
            if isinstance(sess, dict):
                for key in SESSION_KEYS:
                    wid = _clean(sess.get(key))
                    if wid:
                        return wid
        except Exception:
            pass
        # 3. Header - for API / JS calls
        try:
            headers = getattr(request, "headers", None) or {}
            for name in HEADER_NAMES:
                wid = _clean(headers.get(name))
                if wid:
                    return wid
        except Exception:
            pass
        # 4. Query param - for links / redirects that carry ?workspace_id=15
        try:
            qp = getattr(request, "query_params", None) or {}
            for name in ("workspace_id", "current_workspace_id"):
                wid = _clean(qp.get(name))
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
    # 6. AuthUser.current_workspace_id - what YOUR main.py already uses.
    #    NEVER do user.current_workspace_id directly and NEVER assign to it:
    #    AuthUser has no such field, assignment raises
    #    "'AuthUser' object has no field 'current_workspace_id'" and
    #    POST /workspaces/switch returns 500 with no cookie set.
    #    getattr(..., None) is safe - returns None if the field is missing.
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
    # Safe getattr only. Never assign, never direct access.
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
        # Keep legacy name in sync for any code reading it.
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

def workspace_filter(model, wid: str):
    """
    Shared / global tables (MarketMetric, PriceData, NewsArticle, etc.)
    were seeded under 'default' / 'public' / NULL - NOT under the
    workspace id. A member in workspace '15' must still see them.

    Returns a WHERE clause that matches:
      this workspace OR global rows, or None (no filtering) for 'public'.
    """
    if not wid or str(wid) == "public":
        return None
    col = None
    if hasattr(model, "workspace_id"):
        col = model.workspace_id
    elif hasattr(model, "tenant_id"):
        col = model.tenant_id
    if col is None:
        return None
    try:
        return or_(
            col == str(wid),
            col == "default",
            col == "public",
            col.is_(None),
            col == "",
        )
    except Exception:
        return col == str(wid)
