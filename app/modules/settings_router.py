# app/modules/settings_router.py
# FINAL - no top-level import from main.py (avoids circular import)

from fastapi import APIRouter, Request
from sqlalchemy import text
from app.core.db import engine
import json
import hashlib
import secrets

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
    "geographic_coverage": "", "sector_classifications": "",
    "ai_model": "", "ai_usage_controls": "", "data_retention": "",
    "org_name": "", "footer_text": "", "brand_color": "#14B8A6",
}

def _get_current_user(request: Request):
    # Lazy import - only called AFTER main.py has finished loading
    import main as main_mod
    from app.core.db import get_db as _get_db
    db = next(_get_db())
    try:
        # main.get_current_user_optional(request, db) in your main.py
        return main_mod.get_current_user_optional(request, db)
    except TypeError:
        try:
            return main_mod.get_current_user_optional(request)
        except Exception:
            return None
    except Exception as e:
        print(f"settings auth error: {e}")
        return None

def _get_settings(user_id: int):
    with engine.connect() as conn:
        row = conn.execute(text("SELECT settings_json FROM user_settings WHERE user_id=:u"), {"u": user_id}).fetchone()
        if row and row[0]:
            data = json.loads(row[0]) if isinstance(row[0], str) else dict(row[0])
            return {**DEFAULTS, **data}
        return dict(DEFAULTS)

@router.get("")
def get_settings(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    s = _get_settings(current_user.id)
    s["full_name"] = getattr(current_user, "full_name", "") or getattr(current_user, "name", "") or ""
    s["email"] = getattr(current_user, "email", "") or ""
    s["phone"] = getattr(current_user, "phone", "") or s.get("phone", "")
    try:
        import main as main_mod
        from app.core.db import get_db as _get_db
        db = next(_get_db())
        ws = main_mod._get_active_workspace(db, current_user, request=request)
        plan = main_mod._effective_plan(ws, current_user, db=db)
        s["plan_code"] = plan["code"]
        s["workspace_name"] = getattr(ws, "name", "") if ws else ""
        s["workspace_id"] = str(ws.id) if ws else None
    except Exception:
        s["plan_code"] = "FREE"
    return {"settings": s}

@router.put("")
async def save_settings(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    body = await request.json()
    incoming = body.get("settings", body)
    clean = {k: v for k, v in incoming.items() if k in DEFAULTS}
    with engine.connect() as conn:
        if "full_name" in incoming:
            try:
                conn.execute(text("UPDATE auth_user SET full_name=:v WHERE id=:u"), {"v": incoming["full_name"], "u": current_user.id})
            except Exception:
                pass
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
def login_history(request: Request):
    current_user = _get_current_user(request)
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
    return {"ok": True, "redirect": "/auth/logout"}

@router.delete("/account")
def delete_account(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    with engine.connect() as conn:
        conn.execute(text("UPDATE auth_user SET is_active=false WHERE id=:u"), {"u": current_user.id})
        conn.commit()
    return {"ok": True, "redirect": "/auth/logout"}

@router.post("/password")
async def change_password(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    body = await request.json()
    from app.core.security import verify_password, get_password_hash
    with engine.connect() as conn:
        row = conn.execute(text("SELECT password_hash FROM auth_user WHERE id=:u"), {"u": current_user.id}).fetchone()
        if not row or not verify_password(body.get("current_password", ""), row[0]):
            return {"error": "wrong_current_password"}
        conn.execute(text("UPDATE auth_user SET password_hash=:h WHERE id=:u"), {"h": get_password_hash(body["new_password"]), "u": current_user.id})
        conn.commit()
    return {"ok": True}

@router.post("/invite")
async def invite_member(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    body = await request.json()
    with engine.connect() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS workspace_invites (id SERIAL PRIMARY KEY, email VARCHAR, role VARCHAR, invited_by INTEGER, created_at TIMESTAMP DEFAULT NOW())"))
        conn.execute(text("INSERT INTO workspace_invites (email, role, invited_by) VALUES (:e,:r,:u)"), {"e": body.get("email"), "r": body.get("role", "Viewer"), "u": current_user.id})
        conn.commit()
    return {"ok": True}

@router.post("/api-keys")
async def create_api_key(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    body = await request.json()
    key = "el_" + secrets.token_urlsafe(32)
    with engine.connect() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS api_keys (id SERIAL PRIMARY KEY, user_id INTEGER, name VARCHAR, key_hash VARCHAR, created_at TIMESTAMP DEFAULT NOW())"))
        conn.execute(text("INSERT INTO api_keys (user_id, name, key_hash) VALUES (:u,:n,:h)"), {"u": current_user.id, "n": body.get("name", ""), "h": hashlib.sha256(key.encode()).hexdigest()})
        conn.commit()
    return {"ok": True, "api_key": key}

@router.post("/webhooks")
async def create_webhook(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    body = await request.json()
    with engine.connect() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS webhooks (id SERIAL PRIMARY KEY, user_id INTEGER, url TEXT, event VARCHAR, created_at TIMESTAMP DEFAULT NOW())"))
        conn.execute(text("INSERT INTO webhooks (user_id, url, event) VALUES (:u,:url,:e)"), {"u": current_user.id, "url": body.get("url"), "e": body.get("event")})
        conn.commit()
    return {"ok": True}

@router.post("/feedback")
async def submit_feedback(request: Request):
    current_user = _get_current_user(request)
    body = await request.json()
    with engine.connect() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS feedback (id SERIAL PRIMARY KEY, user_id INTEGER, message TEXT, created_at TIMESTAMP DEFAULT NOW())"))
        conn.execute(text("INSERT INTO feedback (user_id, message) VALUES (:u,:m)"), {"u": current_user.id if current_user else None, "m": body.get("message", "")})
        conn.commit()
    return {"ok": True}

@router.get("/export")
def export_settings(request: Request):
    current_user = _get_current_user(request)
    if not current_user:
        return {"error": "login_required"}
    return {"settings": _get_settings(current_user.id), "exported_at": "now"}
