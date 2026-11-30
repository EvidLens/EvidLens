# FIX for the login 500: current_workspace_id is NOT a DB column.
# Adding it as Field() made SQLAlchemy SELECT it, but the live Postgres
# auth_user table does not have that column -> UndefinedColumn on every login.
# So it is now a PrivateAttr (in-memory only, never SELECTed, never migrated).
# Assignment / getattr still work: user.current_workspace_id = 15 / getattr(...)
# Workspace truth stays in session + cookie via workspace_context.py.
from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy.sql import func
from pydantic import ConfigDict, PrivateAttr
import enum

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class UserRole(str, enum.Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    STAFF = "STAFF"

class AuthUser(SQLModel, table=True):
    __tablename__ = "auth_user"
    __table_args__ = {"extend_existing": True}
    model_config = ConfigDict(extra="allow")

    # In-memory only. NOT a column. Do NOT add Field() here.
    _current_workspace_id: Optional[int] = PrivateAttr(default=None)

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
        return self._current_workspace_id

    @current_workspace_id.setter
    def current_workspace_id(self, value: Optional[int]) -> None:
        self._current_workspace_id = int(value) if value not in (None, "", "public") else None

    @property
    def workspace_id(self) -> Optional[int]:
        return self._current_workspace_id

    @workspace_id.setter
    def workspace_id(self, value: Optional[int]) -> None:
        self._current_workspace_id = int(value) if value not in (None, "", "public") else None

    @property
    def name(self) -> str:
        return self.full_name or ""

    @name.setter
    def name(self, value: str) -> None:
        self.full_name = value or ""

    @property
    def plan_code(self) -> str:
        return (self.plan or "BASIC").upper()

    @property
    def tenant_id(self) -> Optional[str]:
        return str(self._current_workspace_id) if self._current_workspace_id is not None else None
