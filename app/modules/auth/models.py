# MIGRATION (run once if auth_user table already exists):
# ALTER TABLE auth_user ADD COLUMN current_workspace_id INTEGER;
# ALTER TABLE auth_user ADD COLUMN IF NOT EXISTS current_workspace_id INTEGER; -- Postgres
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

class AuthUser(SQLModel, table=True):
    __tablename__ = "auth_user"
    __table_args__ = {"extend_existing": True}
    # FIX: this field was missing, so every `user.current_workspace_id = ...`
    # in workspaces / guards raised:
    # "'AuthUser' object has no field 'current_workspace_id'" -> 500 on /workspaces.
    # It is a real column now. Canonical source at runtime is still
    # session + cookie via get_current_workspace_id(); this column is only
    # a fallback / last-known workspace, never written by Switch alone.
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
    current_workspace_id: Optional[int] = Field(default=None, index=True)

    @property
    def workspace_id(self) -> Optional[int]:
        # Alias used all over the codebase: user.workspace_id == user.current_workspace_id
        return self.current_workspace_id

    @workspace_id.setter
    def workspace_id(self, value: Optional[int]) -> None:
        self.current_workspace_id = value

    @property
    def name(self) -> str:
        # core User has .name, AuthUser has .full_name. Templates / guards use both.
        return self.full_name or ""

    @name.setter
    def name(self, value: str) -> None:
        self.full_name = value or ""

    @property
    def plan_code(self) -> str:
        return (self.plan or "BASIC").upper()

    @property
    def tenant_id(self) -> Optional[str]:
        # Compatibility: some code reads user.tenant_id. No column, derived.
        return str(self.current_workspace_id) if self.current_workspace_id is not None else None
