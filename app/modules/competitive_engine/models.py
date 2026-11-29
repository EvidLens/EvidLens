"""SQLAlchemy database models for EvidLens Competitive Engine."""

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Text,
    DateTime,
    Float,
    Integer,
    Boolean,
    ForeignKey,
    Index,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from sqlalchemy.types import JSON

from .database import Base

def utcnow():
    return datetime.now(timezone.utc)

class TimestampMixin:

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )

# ============================================================
# COMPETITORS
# ============================================================

class Competitor(TimestampMixin, Base):

    __tablename__ = "ce_competitors"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(220),
        nullable=False,
        index=True,
    )

    website: Mapped[str | None] = mapped_column(
        String(500),
    )

    competitor_type: Mapped[str] = mapped_column(
        String(30),
        default="direct",
        nullable=False,
    )

    industry: Mapped[str | None] = mapped_column(
        String(160),
        index=True,
    )

    subsector: Mapped[str | None] = mapped_column(
        String(160),
    )

    headquarters: Mapped[str | None] = mapped_column(
        String(220),
    )

    country: Mapped[str | None] = mapped_column(
        String(100),
        default="Kenya",
    )

    counties: Mapped[list | None] = mapped_column(
        JSON,
    )

    year_established: Mapped[int | None] = mapped_column(
        Integer,
    )

    ownership: Mapped[str | None] = mapped_column(
        String(250),
    )

    parent_company: Mapped[str | None] = mapped_column(
        String(220),
    )

    description: Mapped[str | None] = mapped_column(
        Text,
    )

    target_segments: Mapped[list | None] = mapped_column(
        JSON,
    )

    business_model: Mapped[str | None] = mapped_column(
        Text,
    )

    profile_data: Mapped[dict | None] = mapped_column(
        JSON,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    # FIX: Multi-tenancy / ownership - without this every user sees every competitor
    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

    observations = relationship(
        "IntelligenceObservation",
        back_populates="competitor",
        cascade="all, delete-orphan",
    )

    products = relationship(
        "CompetitorProduct",
        back_populates="competitor",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index(
            "ix_ce_competitor_industry_type",
            "industry",
            "competitor_type",
        ),
        Index(
            "ix_ce_competitor_tenant",
            "tenant_id",
            "is_active",
        ),
    )

# FIX: main.py does `from app.modules.competitive_engine.models import Company`
# for the dashboard count. Without this alias, `/` crashes with ImportError.
Company = Competitor

# ============================================================
# PRODUCTS AND SERVICES
# ============================================================

class CompetitorProduct(TimestampMixin, Base):

    __tablename__ = "ce_products"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    competitor_id: Mapped[int] = mapped_column(
        ForeignKey(
            "ce_competitors.id",
            ondelete="CASCADE",
        ),
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(220),
        nullable=False,
    )

    category: Mapped[str | None] = mapped_column(
        String(160),
    )

    description: Mapped[str | None] = mapped_column(
        Text,
    )

    target_customer: Mapped[str | None] = mapped_column(
        String(220),
    )

    features: Mapped[list | None] = mapped_column(
        JSON,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="active",
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

    competitor = relationship(
        "Competitor",
        back_populates="products",
    )

    prices = relationship(
        "PricingObservation",
        back_populates="product",
        cascade="all, delete-orphan",
    )

# ============================================================
# EVIDENCE SOURCES
# ============================================================

class EvidenceSource(TimestampMixin, Base):

    __tablename__ = "ce_evidence_sources"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    url: Mapped[str | None] = mapped_column(
        String(1200),
    )

    publisher: Mapped[str | None] = mapped_column(
        String(220),
    )

    source_type: Mapped[str] = mapped_column(
        String(60),
        default="public_web",
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
    )

    verification_status: Mapped[str] = mapped_column(
        String(40),
        default="unverified",
    )

    excerpt: Mapped[str | None] = mapped_column(
        Text,
    )

    notes: Mapped[str | None] = mapped_column(
        Text,
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

# ============================================================
# COMPETITOR INTELLIGENCE OBSERVATIONS
# ============================================================

class IntelligenceObservation(TimestampMixin, Base):

    __tablename__ = "ce_observations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    competitor_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ce_competitors.id",
            ondelete="SET NULL",
        ),
        index=True,
    )

    category: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
    )

    event_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
    )

    geography: Mapped[str | None] = mapped_column(
        String(220),
        index=True,
    )

    business_relevance: Mapped[str | None] = mapped_column(
        Text,
    )

    potential_impact: Mapped[str | None] = mapped_column(
        Text,
    )

    confidence: Mapped[str] = mapped_column(
        String(30),
        default="medium",
    )

    priority: Mapped[str] = mapped_column(
        String(30),
        default="medium",
    )

    status: Mapped[str] = mapped_column(
        String(40),
        default="new",
        index=True,
    )

    assigned_to: Mapped[str | None] = mapped_column(
        String(220),
    )

    recommended_action: Mapped[str | None] = mapped_column(
        Text,
    )

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ce_evidence_sources.id",
            ondelete="SET NULL",
        ),
    )

    created_by: Mapped[str | None] = mapped_column(
        String(220),
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

    competitor = relationship(
        "Competitor",
        back_populates="observations",
    )

    source = relationship(
        "EvidenceSource",
    )

    __table_args__ = (
        Index(
            "ix_ce_observation_category_detected",
            "category",
            "detected_at",
        ),
        Index(
            "ix_ce_observation_tenant_status",
            "tenant_id",
            "status",
        ),
    )

# ============================================================
# PRICING INTELLIGENCE
# ============================================================

class PricingObservation(TimestampMixin, Base):

    __tablename__ = "ce_pricing_observations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    competitor_id: Mapped[int] = mapped_column(
        ForeignKey(
            "ce_competitors.id",
            ondelete="CASCADE",
        ),
        index=True,
    )

    product_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ce_products.id",
            ondelete="SET NULL",
        ),
    )

    product_name: Mapped[str] = mapped_column(
        String(220),
        nullable=False,
    )

    pack_size: Mapped[str | None] = mapped_column(
        String(120),
    )

    price: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(8),
        default="KES",
    )

    channel: Mapped[str | None] = mapped_column(
        String(100),
    )

    geography: Mapped[str | None] = mapped_column(
        String(220),
    )

    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        index=True,
    )

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ce_evidence_sources.id",
            ondelete="SET NULL",
        ),
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

    product = relationship(
        "CompetitorProduct",
        back_populates="prices",
    )

    source = relationship(
        "EvidenceSource",
    )

# ============================================================
# THREATS AND OPPORTUNITIES
# ============================================================

class ThreatOpportunity(TimestampMixin, Base):

    __tablename__ = "ce_threat_opportunities"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    item_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
    )

    competitor_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ce_competitors.id",
            ondelete="SET NULL",
        ),
    )

    category: Mapped[str | None] = mapped_column(
        String(80),
    )

    geography: Mapped[str | None] = mapped_column(
        String(220),
    )

    likelihood: Mapped[float | None] = mapped_column(
        Float,
    )

    impact: Mapped[float | None] = mapped_column(
        Float,
    )

    priority: Mapped[str] = mapped_column(
        String(30),
        default="medium",
    )

    confidence: Mapped[str] = mapped_column(
        String(30),
        default="medium",
    )

    recommended_action: Mapped[str | None] = mapped_column(
        Text,
    )

    status: Mapped[str] = mapped_column(
        String(40),
        default="new",
    )

    assigned_to: Mapped[str | None] = mapped_column(
        String(220),
    )

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ce_evidence_sources.id",
            ondelete="SET NULL",
        ),
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

    source = relationship(
        "EvidenceSource",
    )

# ============================================================
# STRATEGIC ANALYSIS
# ============================================================

class StrategicAnalysis(TimestampMixin, Base):

    __tablename__ = "ce_strategic_analyses"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    framework: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    subject_type: Mapped[str] = mapped_column(
        String(60),
        default="organisation",
    )

    subject_name: Mapped[str] = mapped_column(
        String(220),
        nullable=False,
    )

    findings: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    interpretation: Mapped[str | None] = mapped_column(
        Text,
    )

    implications: Mapped[str | None] = mapped_column(
        Text,
    )

    recommendations: Mapped[list | None] = mapped_column(
        JSON,
    )

    confidence: Mapped[str] = mapped_column(
        String(30),
        default="medium",
    )

    methodology_notes: Mapped[str | None] = mapped_column(
        Text,
    )

    created_by: Mapped[str | None] = mapped_column(
        String(220),
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    user_id: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
    )

# ============================================================
# AUDIT LOG
# ============================================================

class AuditEvent(Base):

    __tablename__ = "ce_audit_events"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    actor: Mapped[str | None] = mapped_column(
        String(220),
    )

    action: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    entity_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    entity_id: Mapped[int | None] = mapped_column(
        Integer,
    )

    details: Mapped[dict | None] = mapped_column(
        JSON,
    )

    tenant_id: Mapped[str | None] = mapped_column(
        String(100),
        default="public",
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        nullable=False,
    )
