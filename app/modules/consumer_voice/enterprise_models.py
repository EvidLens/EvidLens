from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy.sql import func

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

# 1. MULTI-BRAND / MULTI-COUNTRY TRACKING
class PulseTracker(SQLModel, table=True):
    __tablename__ = "pulse_tracker"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, index=True)
    name: str = Field(default="")  # e.g. "Safaricom vs Airtel"
    keywords: str = Field(default="")  # comma-separated: "Safaricom,Airtel,M-Pesa"
    countries: str = Field(default="KE")  # comma-separated: "KE,UG,TZ,NG"
    language: str = Field(default="all")  # all, en, sw, sheng, fr
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utcnow)

# 2. TEAMS + PERMISSIONS
class PulseTeamMember(SQLModel, table=True):
    __tablename__ = "pulse_team_member"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    owner_user_id: int = Field(index=True)
    member_user_id: int = Field(index=True)
    role: str = Field(default="viewer")  # admin, analyst, viewer
    created_at: datetime = Field(default_factory=_utcnow)

class PulseAuditLog(SQLModel, table=True):
    __tablename__ = "pulse_audit_log"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, index=True)
    action: str = Field(default="")  # export_pdf, export_csv, api_call, tracker_created, alert_sent
    detail: str = Field(default="")
    created_at: datetime = Field(default_factory=_utcnow)

# 4. ALERTS + CRISIS DETECTION
class PulseAlert(SQLModel, table=True):
    __tablename__ = "pulse_alert"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, index=True)
    tracker_id: Optional[int] = Field(default=None)
    alert_type: str = Field(default="")  # spike, keyword, competitor
    keyword: str = Field(default="")
    message: str = Field(default="")
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=_utcnow)

class PulseWebhook(SQLModel, table=True):
    __tablename__ = "pulse_webhook"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, index=True)
    url: str = Field(default="")
    channel: str = Field(default="slack")  # slack, teams, whatsapp
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utcnow)

# 6. API + INTEGRATIONS
class PulseApiKey(SQLModel, table=True):
    __tablename__ = "pulse_api_key"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True)
    key: str = Field(index=True, unique=True)
    name: str = Field(default="PowerBI")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utcnow)
