# app/modules/demand_radar/models.py - FULL FINAL - REAL / PRODUCTION
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, JSON, Boolean,
    Enum as SAEnum, ForeignKey, Text, Index, UniqueConstraint
)
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum
import uuid
from datetime import datetime

# FIX: Your project has app/core/db.py, not app/database.py
try:
    from app.core.db import Base
except ImportError:
    try:
        from app.database import Base
    except ImportError:
        from sqlalchemy.orm import declarative_base
        Base = declarative_base()

class SignalType(str, enum.Enum):
    SEARCH = "search"
    COMMUNITY = "community"
    RFP = "rfp"
    JOB_POSTING = "job_posting"
    COMPETITOR_SWITCH = "competitor_switch"
    FEATURE_REQUEST = "feature_request"
    REGULATORY = "regulatory"
    ACCOUNT_INTENT = "account_intent"
    NEWS = "news"
    REVIEW = "review"

class Sector(str, enum.Enum):
    CONSUMER = "consumer"
    ENTERPRISE = "enterprise"
    BOTH = "both"

class BuyingStage(str, enum.Enum):
    AWARENESS = "awareness"
    CONSIDERATION = "consideration"
    DECISION = "decision"
    PURCHASE = "purchase"
    UNKNOWN = "unknown"

class DemandSignal(Base):
    __tablename__ = "demand_signals"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String, index=True, nullable=False)  # Multi-tenancy

    title = Column(String, nullable=False)
    description = Column(Text)
    signal_type = Column(SAEnum(SignalType), nullable=False, index=True)
    sector = Column(SAEnum(Sector), nullable=False, index=True)
    source = Column(String)
    source_url = Column(String, nullable=True)

    keywords = Column(JSON, default=list)
    volume = Column(Integer, default=0)
    growth_rate = Column(Float, default=0.0)
    intent_score = Column(Float, default=0.0)
    competition_score = Column(Float, default=0.0)
    commercial_value = Column(Float, default=0.0)
    confidence = Column(Float, default=0.0)

    buying_stage = Column(SAEnum(BuyingStage), default=BuyingStage.UNKNOWN)
    location = Column(String, nullable=True)
    company = Column(String, nullable=True, index=True)
    account_id = Column(String, ForeignKey("demand_accounts.id"), nullable=True)

    tags = Column(JSON, default=list)
    raw_data = Column(JSON, default=dict)  # original payload for audit

    is_active = Column(Boolean, default=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    account = relationship("Account", back_populates="signals")

    __table_args__ = (
        Index("ix_signal_tenant_type", "tenant_id", "signal_type"),
        Index("ix_signal_tenant_intent", "tenant_id", "intent_score"),
        Index("ix_signal_tenant_source", "tenant_id", "source_url"),
        # DB-level dedupe: same URL cannot be inserted twice for same tenant
        UniqueConstraint("tenant_id", "source_url", name="uq_signal_tenant_source_url"),
    )

class Opportunity(Base):
    __tablename__ = "demand_opportunities"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String, index=True, nullable=False)

    name = Column(String, nullable=False)
    summary = Column(Text)
    sector = Column(SAEnum(Sector))

    total_score = Column(Float, index=True)
    volume_score = Column(Float)
    growth_score = Column(Float)
    intent_score = Column(Float)
    competition_score = Column(Float)
    freshness_score = Column(Float, default=100.0)

    signals_count = Column(Integer)
    top_signals = Column(JSON, default=list)
    recommended_action = Column(String)
    buying_stage = Column(SAEnum(BuyingStage), default=BuyingStage.UNKNOWN)

    confidence = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    last_calculated_at = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class Account(Base):
    __tablename__ = "demand_accounts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String, index=True, nullable=False)

    name = Column(String, nullable=False, index=True)
    domain = Column(String, nullable=True)
    industry = Column(String, nullable=True)
    employee_range = Column(String, nullable=True)
    country = Column(String, nullable=True)

    intent_score = Column(Float, default=0.0)
    total_signals = Column(Integer, default=0)
    last_signal_at = Column(DateTime(timezone=True), nullable=True)
    buying_stage = Column(SAEnum(BuyingStage), default=BuyingStage.UNKNOWN)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    signals = relationship("DemandSignal", back_populates="account")

class Watchlist(Base):
    __tablename__ = "demand_watchlists"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String, index=True, nullable=False)
    created_by = Column(String, nullable=True)  # user_id

    name = Column(String, nullable=False)
    keywords = Column(JSON, default=list)
    signal_types = Column(JSON, default=list)
    min_intent_score = Column(Float, default=50.0)
    sector = Column(SAEnum(Sector), nullable=True)
    account_ids = Column(JSON, default=list)

    active = Column(Boolean, default=True)
    notify_email = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class AuditLog(Base):
    __tablename__ = "demand_audit_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String, index=True, nullable=False)
    user_id = Column(String, nullable=True)
    action = Column(String, nullable=False)          # create_signal, rebuild, etc.
    resource_type = Column(String, nullable=False)   # signal, opportunity, watchlist
    resource_id = Column(String, nullable=True)
    details = Column(JSON, default=dict)
    ip_address = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
