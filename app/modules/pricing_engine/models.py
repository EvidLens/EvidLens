"""
EvidLens Price Oracle - Models (SQLAlchemy)
All tables for: prices, markets, grades, suppliers, contracts,
watchlist, alerts, decision log, consortium, quality, API keys, audit.
Single migration source. Never store a price without unit + kg.
"""
from datetime import datetime, date
from typing import Optional
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date,
    ForeignKey, Text, JSON, Enum as SAEnum, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from app.core.database import Base
import enum

try:
    from sqlmodel import SQLModel
except ImportError:
    SQLModel = Base

def now():
    return datetime.utcnow()

# ------------------------------------------------------------------
# Enums
# ------------------------------------------------------------------
class CommodityCategory(str, enum.Enum):
    CROPS = "crops"
    LIVESTOCK = "livestock"
    FMCG = "fmcg"
    INPUTS = "inputs"

class PriceSourceType(str, enum.Enum):
    OFFICIAL = "official"
    MARKET = "market"
    CROWD = "crowd"
    VERIFIED = "verified"
    INTERNATIONAL = "international"

class ValueChainStage(str, enum.Enum):
    FARMGATE = "farmgate"
    AGGREGATOR = "aggregator"
    WHOLESALE = "wholesale"
    RETAIL = "retail"
    SUPERMARKET = "supermarket"

# ------------------------------------------------------------------
# Commodity / Market / Grade
# ------------------------------------------------------------------
class Commodity(Base):
    __tablename__ = "po_commodities"

    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    category = Column(SAEnum(CommodityCategory), nullable=False, default=CommodityCategory.CROPS)
    default_unit = Column(String(30), nullable=False, default="bag")
    unit_qty_kg = Column(Float, nullable=True)  # kg per default unit, e.g. 90 for maize bag
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    meta = Column(JSON, default=dict)

    prices = relationship("PricePoint", back_populates="commodity")
    grades = relationship("QualityGrade", back_populates="commodity")

class Market(Base):
    __tablename__ = "po_markets"

    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    county = Column(String(80), nullable=False, index=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True)

class QualityGrade(Base):
    __tablename__ = "po_quality_grades"

    id = Column(Integer, primary_key=True)
    commodity_id = Column(Integer, ForeignKey("po_commodities.id"), nullable=False)
    code = Column(String(30), nullable=False)          # e.g. GRADE_1, MOISTURE_13
    name = Column(String(80), nullable=False)
    description = Column(Text)
    sort_order = Column(Integer, default=0)

    commodity = relationship("Commodity", back_populates="grades")

# ------------------------------------------------------------------
# PricePoint - the core truth. Always unit + kg + freshness.
# ------------------------------------------------------------------
class PricePoint(Base):
    __tablename__ = "po_price_points"
    __table_args__ = (
        Index("ix_price_commodity_market_date", "commodity_id", "market_id", "price_date"),
        Index("ix_price_commodity_date", "commodity_id", "price_date"),
    )

    id = Column(Integer, primary_key=True)
    commodity_id = Column(Integer, ForeignKey("po_commodities.id"), nullable=False)
    market_id = Column(Integer, ForeignKey("po_markets.id"), nullable=True)
    grade_id = Column(Integer, ForeignKey("po_quality_grades.id"), nullable=True)

    # Denormalised for fast API (no joins needed in oracle response)
    commodity_code = Column(String(50), index=True)
    commodity_name = Column(String(120))
    market_code = Column(String(50), index=True)
    market_name = Column(String(120))
    county = Column(String(80), index=True)
    grade_code = Column(String(30), nullable=True)
    stage = Column(SAEnum(ValueChainStage), default=ValueChainStage.WHOLESALE)

    price_date = Column(Date, nullable=False, index=True)
    unit = Column(String(30), nullable=False, default="bag")
    unit_qty_kg = Column(Float, nullable=True)
    price = Column(Float, nullable=False)              # KES per unit, as listed
    price_per_kg = Column(Float, nullable=True)
    source_type = Column(SAEnum(PriceSourceType), nullable=False, default=PriceSourceType.OFFICIAL)
    source_name = Column(String(100))                  # KAMIS, WRSC, TraderXYZ...
    is_verified = Column(Boolean, default=False)
    confidence = Column(Float, default=1.0)            # 0-1
    freshness = Column(String(20), default="STALE")    # FRESH / 1-3 DAYS / STALE
    collected_at = Column(DateTime, default=now)
    raw_payload = Column(JSON, nullable=True)

    commodity = relationship("Commodity", back_populates="prices")
    market = relationship("Market")
    grade = relationship("QualityGrade")

# ------------------------------------------------------------------
# Quality Report (moisture / aflatoxin / grade)
# ------------------------------------------------------------------
class QualityReport(Base):
    __tablename__ = "po_quality_reports"

    id = Column(Integer, primary_key=True)
    product = Column(String(120), nullable=False, index=True)
    county = Column(String(80), nullable=False, index=True)
    market = Column(String(120), default="")
    moisture_pct = Column(Float, nullable=True)
    aflatoxin_ppb = Column(Float, nullable=True)
    grade = Column(String(10), default="A")
    reported_by = Column(String(120), default="")
    created_at = Column(DateTime, default=now)

# ------------------------------------------------------------------
# Audit / API Keys
# ------------------------------------------------------------------
class AuditLog(Base):
    __tablename__ = "po_audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=True)
    tenant_id = Column(String(80), nullable=True, index=True)
    action = Column(String(80), nullable=False)
    entity_type = Column(String(50))
    entity_id = Column(String(50))
    details = Column(JSON)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime, default=now, index=True)

class ApiKey(Base):
    __tablename__ = "po_api_keys"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=False, index=True)
    name = Column(String(120), default="default")
    key_hash = Column(String(128), unique=True, nullable=False)
    prefix = Column(String(12), nullable=True)
    calls_today = Column(Integer, default=0)
    calls_date = Column(Date, default=date.today)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=now)

# ------------------------------------------------------------------
# Supplier / Quote / Contract / Loss
# ------------------------------------------------------------------
class Supplier(Base):
    __tablename__ = "po_suppliers"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=True, index=True)
    name = Column(String(150), nullable=False)
    county = Column(String(80))
    market_id = Column(Integer, ForeignKey("po_markets.id"), nullable=True)
    contact = Column(String(120), default="")
    phone = Column(String(40), default="")
    rating_on_time = Column(Float, default=0.0)
    on_time_pct = Column(Float, default=100.0)
    rating_quality = Column(Float, default=0.0)
    quality = Column(Float, default=5.0)
    avg_price_delta_pct = Column(Float, default=0.0)   # vs fair price
    is_active = Column(Boolean, default=True)
    meta = Column(JSON, default=dict)

class SupplierQuote(Base):
    __tablename__ = "po_supplier_quotes"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=True, index=True)
    supplier_id = Column(Integer, ForeignKey("po_suppliers.id"), nullable=False)
    product = Column(String(120), nullable=False, index=True)
    county = Column(String(80), nullable=False)
    price = Column(Float, nullable=False)
    unit = Column(String(30), default="bag")
    quoted_at = Column(DateTime, default=now)

class Contract(Base):
    __tablename__ = "po_contracts"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("po_suppliers.id"), nullable=True)
    product = Column(String(120), nullable=False, index=True)
    county = Column(String(80), nullable=False)
    price_kes = Column(Float, nullable=False)
    qty_bags = Column(Float, default=0.0)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(String(20), default="ACTIVE")
    created_at = Column(DateTime, default=now)

# ------------------------------------------------------------------
# Watchlist / Alerts / Price Submissions
# ------------------------------------------------------------------
class Watchlist(Base):
    __tablename__ = "po_watchlist"
    __table_args__ = (UniqueConstraint("user_id", "product", "county", name="uq_watchlist"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    tenant_id = Column(String(80), nullable=True, index=True)
    product = Column(String(120), nullable=False)
    county = Column(String(80), nullable=False)
    market = Column(String(120), default="")
    created_at = Column(DateTime, default=now)

class AlertRule(Base):
    __tablename__ = "po_alert_rules"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    tenant_id = Column(String(80), nullable=True, index=True)
    commodity_id = Column(Integer, ForeignKey("po_commodities.id"), nullable=True)
    product = Column(String(120), default="")
    market_id = Column(Integer, ForeignKey("po_markets.id"), nullable=True)
    county = Column(String(80), default="")
    condition = Column(String(30))          # above, below, change_pct
    threshold = Column(Float)
    channel = Column(String(30), default="in-app")
    is_active = Column(Boolean, default=True)
    active = Column(Boolean, default=True)
    last_triggered = Column(DateTime, nullable=True)

class PriceSubmission(Base):
    __tablename__ = "po_price_submissions"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=True, index=True)
    reporter = Column(String(120), default="")
    product = Column(String(120), nullable=False, index=True)
    county = Column(String(80), nullable=False)
    market = Column(String(120), default="")
    price = Column(Float, nullable=False)
    unit = Column(String(30), default="bag")
    stage = Column(String(30), default="wholesale")
    verify_count = Column(Integer, default=0)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=now)

# ------------------------------------------------------------------
# Production Guide Cache / Decision Log / Consortium
# ------------------------------------------------------------------
class ProductionGuideCache(Base):
    __tablename__ = "po_production_guides"

    id = Column(Integer, primary_key=True)
    product = Column(String(120), unique=True, nullable=False, index=True)
    guide_json = Column(JSON, default=dict)
    updated_at = Column(DateTime, default=now)

class DecisionLog(Base):
    __tablename__ = "po_decision_logs"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=False, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    product = Column(String(120), nullable=False)
    county = Column(String(80), nullable=False)
    question = Column(Text, default="")
    recommendation = Column(Text, default="")
    data_used = Column(Text, default="")
    reasoning = Column(Text, default="")
    outcome = Column(String(30), default="pending")
    created_at = Column(DateTime, default=now, index=True)

class Consortium(Base):
    __tablename__ = "po_consortia"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String(80), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    county = Column(String(80), default="")
    type = Column(String(30), default="livestock")  # livestock, crops, mixed
    members = Column(Integer, default=0)
    created_at = Column(DateTime, default=now)

class ConsortiumMember(Base):
    __tablename__ = "po_consortium_members"

    id = Column(Integer, primary_key=True)
    consortium_id = Column(Integer, ForeignKey("po_consortia.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    phone = Column(String(40), default="")
    on_time_pct = Column(Float, default=100.0)
    quality = Column(Float, default=5.0)
    created_at = Column(DateTime, default=now)

# ------------------------------------------------------------------
# Sync / Data Source Health
# ------------------------------------------------------------------
class DataSourceStatus(Base):
    __tablename__ = "po_source_status"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)
    last_ok = Column(DateTime, nullable=True)
    last_error = Column(Text, default="")
    is_ok = Column(Boolean, default=True)
    rows = Column(Integer, default=0)
    updated_at = Column(DateTime, default=now)

class DecisionLog(SQLModel, table=True):
    __tablename__ = "decisionlog"
    id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: str = "public"
    user_id: str = ""
    product: str = ""
    county: str = ""
    question: str = ""
    recommendation: str = ""
    data_used: str = ""
    reasoning: str = ""
    created_at: datetime = Field(default_factory=_now)
