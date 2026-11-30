# FIX 2: PrivateAttr broke too.
# SQLAlchemy loads AuthUser from DB WITHOUT running Pydantic __init__,
# so __pydantic_private__ is None -> accessing self._current_workspace_id
# raised: TypeError: 'NoneType' object is not subscriptable on GET /.
# Fix: store it in plain instance __dict__ (SQLAlchemy always has __dict__),
# never touch __pydantic_private__. Still NOT a DB column, still no migration.
from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy.sql import func
from pydantic import ConfigDict
import enum

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class UserRole(str, enum.Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    STAFF = "STAFF"

def _get_wid(obj) -> Optional[int]:
    try:
        d = object.__getattribute__(obj, "__dict__")
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    return d.get("_current_workspace_id")

def _set_wid(obj, value) -> None:
    try:
        d = object.__getattribute__(obj, "__dict__")
    except Exception:
        return
    if not isinstance(d, dict):
        return
    if value in (None, "", "public", "default", "None"):
        d["_current_workspace_id"] = None
    else:
        try:
            d["_current_workspace_id"] = int(value)
        except Exception:
            d["_current_workspace_id"] = None

class AuthUser(SQLModel, table=True):
    __tablename__ = "auth_user"
    __table_args__ = {"extend_existing": True}
    model_config = ConfigDict(extra="allow")

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, nullable=False, max_length=255)
    phone: Optional[str] = Field(default=None, unique=True, index=True, max_length=20)
    full_name: str = Field(nullable=False, max_length=255)
    hashed_password: str = Field(nullable=False)
    avatar_url: Optional[str] = Field(default=None, max_length=500)
    plan: str = Field(default="BASIC", index=True, max_length=20)
    credits: int = Field(default=0)
    email_verified: bool = Field(default=False, index=True)
    verification_token: Optional[str] = Field(default=None, index=True, max_length=255)
    reset_token: Optional[str] = Field(default=None, index=True, max_length=255)
    reset_token_expires: Optional[datetime] = Field(default=None)
    sector: Optional[str] = Field(default=None, index=True, max_length=100)
    county: Optional[str] = Field(default=None, index=True, max_length=100)
    role: UserRole = Field(default=UserRole.USER, index=True)
    is_active: bool = Field(default=True, index=True)
    two_fa_enabled: bool = Field(default=False)
    theme: str = Field(default="light", max_length=20)
    language: str = Field(default="en", max_length=10)
    created_at: datetime = Field(default_factory=_utcnow, sa_column_kwargs={"server_default": func.now()})

    @property
    def current_workspace_id(self) -> Optional[int]:
        return _get_wid(self)

    @current_workspace_id.setter
    def current_workspace_id(self, value: Optional[int]) -> None:
        _set_wid(self, value)

    @property
    def workspace_id(self) -> Optional[int]:
        return _get_wid(self)

    @workspace_id.setter
    def workspace_id(self, value: Optional[int]) -> None:
        _set_wid(self, value)

    @property
    def name(self) -> str:
        try:
            return object.__getattribute__(self, "full_name") or ""
        except Exception:
            return ""

    @name.setter
    def name(self, value: str) -> None:
        try:
            object.__setattr__(self, "full_name", value or "")
        except Exception:
            pass

    @property
    def plan_code(self) -> str:
        try:
            return (object.__getattribute__(self, "plan") or "BASIC").upper()
        except Exception:
            return "BASIC"

    @property
    def tenant_id(self) -> Optional[str]:
        wid = _get_wid(self)
        return str(wid) if wid is not None else None
