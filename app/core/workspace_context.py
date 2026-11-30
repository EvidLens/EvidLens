# Single source of truth for ALL 13 dashboard cards / all engines
# workspace_id == tenant_id == current_workspace_id
from sqlalchemy import or_

def get_current_workspace_id(request=None, current_user=None) -> str:
    # 1. Session — set when user opens /workspaces/{id}
    if request is not None:
        try:
            wid = request.session.get("current_workspace_id")
            if wid:
                return str(wid)
        except Exception:
            pass
        # 2. Header — for API / JS calls
        try:
            wid = request.headers.get("x-workspace-id")
            if wid:
                return str(wid)
        except Exception:
            pass
        # 3. request.state — set by middleware / AuthMiddleware
        try:
            wid = getattr(getattr(request, "state", None), "workspace_id", None)
            if wid:
                return str(wid)
        except Exception:
            pass
    # 4. AuthUser.current_workspace_id — what YOUR main.py already uses
    if current_user is not None:
        wid = getattr(current_user, "current_workspace_id", None)
        if wid:
            return str(wid)
    return "public"

def get_workspace_id_for_user(current_user) -> str:
    wid = getattr(current_user, "current_workspace_id", None) if current_user else None
    return str(wid) if wid else "public"

def workspace_filter(model, wid: str):
    """
    Shared / global tables (MarketMetric, PriceData, NewsArticle, etc.)
    were seeded under 'default' / 'public' / NULL — NOT under the
    workspace id. A member in workspace '15' must still see them.

    Returns a WHERE clause that matches:
      this workspace OR global rows, or None (no filtering) for 'public'.
    """
    if not wid or str(wid) == "public":
        return None
    if not hasattr(model, "workspace_id"):
        return None
    col = model.workspace_id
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
