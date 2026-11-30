from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, ForeignKey
from sqlalchemy.sql import func
from app.modules.competitive_engine.database import Base

class CompetitiveSettings(Base):
    __tablename__ = "competitive_settings"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(String, default="default", index=True)
    # General
    auto_refresh_minutes = Column(Integer, default=60)
    default_county = Column(String, default="All")
    default_sector = Column(String, default="All")
    alerts_enabled = Column(Boolean, default=True)
    email_alerts = Column(Boolean, default=False)
    weekly_digest = Column(Boolean, default=True)
    # Evidence / trust
    require_evidence = Column(Boolean, default=True)
    require_source_url = Column(Boolean, default=True)
    min_evidence_score = Column(Integer, default=1)
    # Display
    theme = Column(String, default="light")
    currency = Column(String, default="KES")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class CompetitiveIntegration(Base):
    __tablename__ = "competitive_integrations"
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, index=True)  # lens_ai, risk_sentinel, demand_radar, pricing, etc.
    name = Column(String)
    description = Column(String)
    enabled = Column(Boolean, default=False)
    connected = Column(Boolean, default=False)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    last_sync_status = Column(String, default="never")
    last_sync_count = Column(Integer, default=0)
    config = Column(JSON, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
