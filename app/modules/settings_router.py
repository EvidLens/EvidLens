from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from app.core.db import engine
from main import get_current_user_optional, get_db, _get_active_workspace, _effective_plan
from sqlmodel import Session
import json

router = APIRouter(prefix="/api/settings", tags=["settings"])

DEFAULTS = {
    "dark_mode": False, "system_theme": False, "light_mode": True,
    "language": "English", "font_size": "Medium", "dashboard_layout": "Default",
    "country": "Kenya", "currency": "KES", "timezone": "Africa/Nairobi",
    "date_format": "DD/MM/YYYY", "time_format": "24-hour", "number_format": "1,000.00",
    "measurement_units": "Metric", "default_report_format": "PDF", "default_export_format": "CSV",
    "confidentiality_label": "Internal",
    "notifications": True, "email_notifications": True, "push_notifications": False,
    "in_app_notifications": True, "research_alerts": True, "report_notifications": True,
    "system_announcements": True,
    "two_factor": False, "security_privacy": True,
    "full_name": "", "phone": "",
}

def _get_settings(user_id: int):
    with engine.connect() as conn:
        row = conn.execute(text("SELECT settings_json FROM user_settings WHERE user_id=:u"), {"u": user_id}).fetchone()
        if row and row[0]:
            data = json.loads(row[0]) if isinstance(row[0], str) else dict(row[0])
            return {**DEFAULTS, **data}
        return dict(DEFAULTS)

@router.get("")
def get_settings(request: Request, current_user=Depends(get_current_user_optional), db: Session = Depends(get_db)):
    if not current_user:
        return {"error": "login_required"}
    s = _get_settings(current_user.id)
    # Real data from existing tables - not stored in settings_json
    s["full_name"] = getattr(current_user, "full_name", "") or getattr(current_user, "name", "") or ""
    s["email"] = getattr(current_user, "email", "") or ""
    s["phone"] = getattr(current_user, "phone", "") or s.get("phone", "")
    ws = _get_active_workspace(db, current_user, request=request)
    plan = _effective_plan(ws, current_user, db=db)
    s["plan_code"] = plan["code"]
    s["workspace_name"] = getattr(ws, "name", "") if ws else ""
    s["workspace_id"] = str(ws.id) if ws else None
    return {"settings": s}

@router.put("")
async def save_settings(request: Request, current_user=Depends(get_current_user_optional)):
    if not current_user:
        return {"error": "login_required"}
    body = await request.json()
    incoming = body.get("settings", body)
    # Only allow known keys - prevents junk / injection
    clean = {k: v for k, v in incoming.items() if k in DEFAULTS}
    # Profile fields go to auth_user, not settings_json
    with engine.connect() as conn:
        if "full_name" in incoming:
            conn.execute(text("UPDATE auth_user SET full_name=:v WHERE id=:u"), {"v": incoming["full_name"], "u": current_user.id})
        if "phone" in incoming:
            try:
                conn.execute(text("UPDATE auth_user SET phone=:v WHERE id=:u"), {"v": incoming["phone"], "u": current_user.id})
            except Exception:
                pass
        merged = {**_get_settings(current_user.id), **clean}
        conn.execute(text("""
            INSERT INTO user_settings (user_id, settings_json, updated_at)
            VALUES (:u, :j, NOW())
            ON CONFLICT (user_id) DO UPDATE SET settings_json=:j, updated_at=NOW()
        """), {"u": current_user.id, "j": json.dumps(merged)})
        conn.commit()
    return {"ok": True, "settings": merged}

@router.get("/login-history")
def login_history(current_user=Depends(get_current_user_optional)):
    if not current_user:
        return {"error": "login_required"}
    with engine.connect() as conn:
        try:
            rows = conn.execute(text("SELECT action, ip, user_agent, created_at FROM audit_logs WHERE user_id=:u ORDER BY created_at DESC LIMIT 20"), {"u": current_user.id}).fetchall()
            return {"history": [{"action": r[0], "ip": r[1], "user_agent": r[2], "at": str(r[3])} for r in rows]}
        except Exception:
            return {"history": []}

@router.post("/logout")
def logout_settings():
    # Frontend clears cookie by calling your existing /auth/logout - this is just for the button
    return {"ok": True, "redirect": "/auth/logout"}

@router.delete("/account")
def delete_account(current_user=Depends(get_current_user_optional)):
    if not current_user:
        return {"error": "login_required"}
    # Soft-delete - NEVER hard delete immediately, for audit / billing
    with engine.connect() as conn:
        conn.execute(text("UPDATE auth_user SET is_active=false WHERE id=:u"), {"u": current_user.id})
        conn.commit()
    return {"ok": True, "redirect": "/auth/logout"}
