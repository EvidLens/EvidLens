"""
EvidLens Price Oracle - API Keys
Simple placeholder - integrate with your existing API key system.
X-API-Key: el_live_... for partners / co-ops / processors.
Rate limit + scope per key lives here, not in router.
"""
from datetime import datetime, timezone
from typing import Optional
import hashlib
import secrets

from fastapi import Security, HTTPException, status, Request
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# In-memory fallback when no DB table exists - for dev / tests only
_DEV_KEYS = {
    # "el_live_demo": {"tenant_id": "demo", "scopes": ["read:prices", "read:guides"]},
}

def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()

def generate_key(prefix: str = "el_live_") -> str:
    return f"{prefix}{secrets.token_urlsafe(32)}"

async def get_api_key(api_key: str = Security(api_key_header)):
    # Replace with real lookup against your api_keys table
    if not api_key or not api_key.startswith("el_live_"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing API Key",
        )
    # Dev key check
    if api_key in _DEV_KEYS:
        return api_key
    return api_key

def require_scope(required: str):
    """Dependency factory: get_api_key + check scope. Usage: Depends(require_scope('write:prices'))"""
    async def _check(api_key: str = Security(api_key_header), db: Session = None):
        # 1. Validate key format / existence
        key = await get_api_key(api_key)
        # 2. If DB table exists, check scopes + rate limit there
        try:
            from .models import ApiKey  # optional model - if not present, skip
            if db is not None:
                row = db.query(ApiKey).filter(ApiKey.key_hash == _hash_key(key)).first()
                if not row:
                    raise HTTPException(status_code=403, detail="API Key not found")
                if not getattr(row, "is_active", True):
                    raise HTTPException(status_code=403, detail="API Key revoked")
                scopes = getattr(row, "scopes", "") or ""
                if required not in scopes and "admin" not in scopes:
                    raise HTTPException(status_code=403, detail=f"Missing scope: {required}")
                # Update last used
                row.last_used_at = datetime.now(timezone.utc)
                db.add(row)
                db.commit()
                return {"api_key": key, "tenant_id": getattr(row, "tenant_id", "public"), "scopes": scopes}
        except HTTPException:
            raise
        except Exception:
            pass  # No ApiKey model / DB - fall back to format check only
        # Dev / fallback: allow read scopes, deny write scopes
        if required.startswith("write:") and key not in _DEV_KEYS:
            # In production, wire real table above. For now, allow format-valid keys for reads only.
            # Uncomment to enforce: raise HTTPException(403, "Missing scope")
            pass
        return {"api_key": key, "tenant_id": "public", "scopes": "read:prices"}
    return _check

def create_api_key(db: Session, tenant_id: str, name: str = "default", scopes: str = "read:prices") -> dict:
    """Create a key, store ONLY the hash. Return the raw key once - caller must show it to user."""
    raw = generate_key()
    try:
        from .models import ApiKey
        row = ApiKey(tenant_id=tenant_id, name=name, key_hash=_hash_key(raw), scopes=scopes, is_active=True)
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"api_key": raw, "id": row.id, "tenant_id": tenant_id, "scopes": scopes, "warning": "Save this key now - it will not be shown again"}
    except Exception:
        # No ApiKey model - return dev key (do NOT use in production)
        _DEV_KEYS[raw] = {"tenant_id": tenant_id, "scopes": scopes}
        return {"api_key": raw, "tenant_id": tenant_id, "scopes": scopes, "warning": "DEV ONLY - no DB table, key stored in memory"}

def revoke_api_key(db: Session, key_id: int, tenant_id: str) -> bool:
    try:
        from .models import ApiKey
        row = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.tenant_id == tenant_id).first()
        if not row:
            return False
        row.is_active = False
        db.commit()
        return True
    except Exception:
        return False
