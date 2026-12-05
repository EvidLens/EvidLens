# app/modules/demand_radar/dependencies.py - FULL FINAL
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from typing import Optional

try:
    from app.core.db import get_db
except ImportError:
    from app.database import get_db

def get_current_user(request: Request) -> dict:
    user = getattr(request.state, "user", None)
    if not user:
        # For market_demand.html public view, allow anonymous read
        return {"id": "anon", "email": "anon@local"}
    return user

def get_current_tenant(request: Request) -> str:
    tenant_id = getattr(request.state, "tenant_id", None)
    if not tenant_id:
        return "default"
    return tenant_id

def get_service(db: Session = Depends(get_db), user: dict = Depends(get_current_user), tenant_id: str = Depends(get_current_tenant)):
    from .service import DemandRadarService
    return DemandRadarService(db=db, tenant_id=tenant_id, user=user)
