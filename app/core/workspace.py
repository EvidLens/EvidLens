from sqlmodel import select
from sqlalchemy import text

ROLES = ["owner", "admin", "member", "viewer"]

def get_active_workspace_id(request=None, current_user=None) -> str | None:
    # Returns str(id) or None if no workspace active — never "default" for real data
    try:
        if current_user is not None and getattr(current_user, "current_workspace_id", None):
            return str(current_user.current_workspace_id)
    except Exception:
        pass
    try:
        if request is not None and hasattr(request, "session"):
            v = request.session.get("current_workspace_id")
            if v:
                return str(v)
    except Exception:
        pass
    return None

def get_active_workspace(db, request=None, current_user=None):
    wid = get_active_workspace_id(request, current_user)
    if not wid:
        return None
    try:
        from app.core.models import Workspace
        return db.get(Workspace, int(wid))
    except Exception:
        return None

def get_workspaces_for_user(db, user_id):
    """For base.html switcher + main.py root(). Safe: returns [] on any error."""
    if not user_id:
        return []
    try:
        rows = db.execute(
            text("SELECT DISTINCT w.id, w.name, w.plan, w.credits FROM workspaces w LEFT JOIN workspace_members m ON m.workspace_id=w.id WHERE w.owner_id=:u OR m.user_id=:u ORDER BY w.id DESC"),
            {"u": user_id},
        ).fetchall()
        return [{"id": r[0], "name": r[1], "plan": r[2] or "Free", "credits": r[3] or 0, "members": [], "member_count": 0} for r in rows]
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return []

def get_member_role(db, workspace_id, user_id):
    if not workspace_id or not user_id:
        return None
    try:
        from app.core.models import Workspace, WorkspaceMember
        ws = db.get(Workspace, int(workspace_id))
        if ws and getattr(ws, "owner_id", None) == user_id:
            return "owner"
        row = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == int(workspace_id), WorkspaceMember.user_id == user_id)).first()
        if row:
            return (getattr(row, "role", "member") or "member").lower()
    except Exception:
        pass
    return None

def can_access(db, workspace_id, user_id) -> str | None:
    """Returns role string if member, else None."""
    return get_member_role(db, workspace_id, user_id)

def can_view(db, workspace_id, user_id) -> bool:
    return get_member_role(db, workspace_id, user_id) in ("owner", "admin", "member", "viewer")

def can_edit(db, workspace_id, user_id) -> bool:
    return get_member_role(db, workspace_id, user_id) in ("owner", "admin", "member")

def can_admin(db, workspace_id, user_id) -> bool:
    return get_member_role(db, workspace_id, user_id) in ("owner", "admin")

def require_workspace(db, request=None, current_user=None):
    """Helper for engine routers: returns (workspace, error). If error is not None, return 403."""
    ws = get_active_workspace(db, request, current_user)
    if not ws:
        return None, "No workspace selected. Create or switch to a workspace first."
    return ws, None

def require_engine(workspace, engine_key: str) -> tuple[bool, str]:
    from app.core.plans import get_plan, can_access_engine, ENGINE_LABELS
    if not workspace:
        return False, "No workspace selected. Create or switch to a workspace first."
    if not can_access_engine(workspace, engine_key):
        p = get_plan(workspace)
        label = ENGINE_LABELS.get(engine_key, engine_key.title())
        return False, f"{label} is not included in {p['name']}. Upgrade to unlock it."
    return True, ""

def require_engine_and_role(db, request, current_user, engine_key: str, need_edit: bool = False):
    """
    One call for engine routers:
      ws, err = require_engine_and_role(db, request, current_user, "risk", need_edit=True)
      if err: return 403
    Checks: workspace exists + plan includes engine + user is member (+ can edit if needed).
    """
    ws, err = require_workspace(db, request, current_user)
    if err:
        return None, err
    ok, err2 = require_engine(ws, engine_key)
    if not ok:
        return None, err2
    uid = getattr(current_user, "id", None)
    # Try session fallback if current_user has no id (cookie-only auth)
    if uid is None:
        try:
            uid = request.session.get("user_id") if request and hasattr(request, "session") else None
        except Exception:
            uid = None
    if uid is None:
        return None, "Session expired. Please login again."
    role = get_member_role(db, ws.id, uid)
    if not role:
        return None, "You are not a member of this workspace."
    if need_edit and role not in ("owner", "admin", "member"):
        return None, "Viewers cannot create or edit. Ask an Admin for Member access."
    return ws, None

def deduct_credits(db, workspace, cost: int) -> tuple[bool, str]:
    if cost <= 0:
        return True, ""
    if workspace is None:
        return False, "No workspace selected."
    credits = getattr(workspace, "credits", 0) or 0
    if credits < cost:
        return False, f"No credits left in {workspace.name}. Top up or upgrade."
    workspace.credits = credits - cost
    db.add(workspace)
    db.commit()
    return True, ""

def log_audit(db, workspace_id, user_id, action, entity_type=None, entity_id=None, old_value=None, new_value=None):
    try:
        db.execute(
            text("INSERT INTO audit_logs (workspace_id, user_id, action, entity_type, entity_id, old_value, new_value) VALUES (:wid, :uid, :act, :et, :eid, :old, :new)"),
            {
                "wid": str(workspace_id) if workspace_id else None,
                "uid": user_id,
                "act": action,
                "et": entity_type,
                "eid": str(entity_id) if entity_id is not None else None,
                "old": str(old_value)[:1000] if old_value is not None else None,
                "new": str(new_value)[:1000] if new_value is not None else None,
            },
        )
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
