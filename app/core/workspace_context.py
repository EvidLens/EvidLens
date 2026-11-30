# Single source of truth for ALL 13 dashboard cards / all engines
# workspace_id == tenant_id == current_workspace_id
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
