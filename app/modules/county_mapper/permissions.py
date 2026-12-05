"""Workspace-aware authorization helpers."""
from fastapi import HTTPException

def user_id(user):
    return getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)

def workspace_id(user):
    return getattr(user, "workspace_id", None) or (user.get("workspace_id") if isinstance(user, dict) else None)

def ensure_workspace_access(record, user):
    owner_workspace = getattr(record, "workspace_id", None)
    current_workspace = workspace_id(user)
    if owner_workspace is not None and current_workspace is not None and str(owner_workspace) != str(current_workspace):
        raise HTTPException(status_code=404, detail="Resource not found.")
