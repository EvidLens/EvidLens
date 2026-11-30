from sqlmodel import select
from sqlalchemy import text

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
            if v: return str(v)
    except Exception:
        pass
    return None

def get_active_workspace(db, request=None, current_user=None):
    wid = get_active_workspace_id(request, current_user)
    if not wid: return None
    try:
        from app.core.models import Workspace
        return db.get(Workspace, int(wid))
    except Exception:
        return None

def get_member_role(db, workspace_id, user_id):
    if not workspace_id or not user_id: return None
    try:
        from app.core.models import Workspace, WorkspaceMember
        ws = db.get(Workspace, int(workspace_id))
        if ws and getattr(ws, "owner_id", None) == user_id: return "owner"
        row = db.exec(select(WorkspaceMember).where(WorkspaceMember.workspace_id == int(workspace_id), WorkspaceMember.user_id == user_id)).first()
        if row: return (getattr(row, "role", "member") or "member").lower()
    except Exception:
        pass
    return None

def can_access(db, workspace_id, user_id) -> str | None:
    return get_member_role(db, workspace_id, user_id)

def can_edit(db, workspace_id, user_id) -> bool:
    return get_member_role(db, workspace_id, user_id) in ("owner", "admin", "member")

def can_admin(db, workspace_id, user_id) -> bool:
    return get_member_role(db, workspace_id, user_id) in ("owner", "admin")

def require_engine(workspace, engine_key: str) -> tuple[bool, str]:
    from app.core.plans import get_plan, can_access_engine
    if not workspace:
        return False, "No workspace selected. Create or switch to a workspace first."
    if not can_access_engine(workspace, engine_key):
        p = get_plan(workspace)
        return False, f"{engine_key.title()} is not included in {p['name']}. Upgrade to unlock it."
    return True, ""

def deduct_credits(db, workspace, cost: int) -> tuple[bool, str]:
    if cost <= 0: return True, ""
    if workspace is None: return False, "No workspace selected."
    credits = getattr(workspace, "credits", 0) or 0
    if credits < cost:
        return False, f"No credits left in {workspace.name}. Top up or upgrade."
    workspace.credits = credits - cost
    db.add(workspace); db.commit()
    return True, ""

def log_audit(db, workspace_id, user_id, action, entity_type=None, entity_id=None, old_value=None, new_value=None):
    try:
        db.execute(text("INSERT INTO audit_logs (workspace_id, user_id, action, entity_type, entity_id, old_value, new_value) VALUES (:wid, :uid, :act, :et, :eid, :old, :new)"),
                   {"wid": str(workspace_id) if workspace_id else None, "uid": user_id, "act": action, "et": entity_type, "eid": str(entity_id) if entity_id is not None else None, "old": str(old_value)[:1000] if old_value is not None else None, "new": str(new_value)[:1000] if new_value is not None else None})
        db.commit()
    except Exception:
        try: db.rollback()
        except Exception: pass
