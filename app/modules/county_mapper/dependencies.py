"""Integration points for the host EvidLens application.

By default this imports the host application's database dependency. If your
project uses another path, change the import below to your existing get_db.
"""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

try:
    from app.database import get_db
except ImportError:
    try:
        from app.core.database import get_db
    except ImportError as exc:
        raise ImportError(
            "County Mapper needs your existing SQLAlchemy get_db dependency. "
            "Update app/modules/county_mapper/dependencies.py to import it."
        ) from exc

def get_current_user(request: Request):
    """Read the authenticated user placed on request.state by host middleware."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user

def require_editor(user=Depends(get_current_user)):
    role = getattr(user, "role", None) or (user.get("role") if isinstance(user, dict) else None)
    if str(role).lower() not in {"owner", "admin", "editor", "analyst"}:
        raise HTTPException(status_code=403, detail="Editor permission required.")
    return user
