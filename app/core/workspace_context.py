def get_current_workspace_id(request) -> str:
    wid = request.session.get("current_workspace_id") if hasattr(request, "session") else None
    if wid: return str(wid)
    user = getattr(getattr(request, "state", None), "user", None)
    wid = getattr(user, "current_workspace_id", None) if user else None
    if wid: return str(wid)
    wid = request.headers.get("x-workspace-id") if hasattr(request, "headers") else None
    if wid: return str(wid)
    return "public"
