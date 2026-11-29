"""Pydantic schemas for Competitive Engine."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .constants import (
    COMPETITOR_TYPES,
    CONFIDENCE_LEVELS,
    INTELLIGENCE_CATEGORIES,
    INTELLIGENCE_STATUSES,
    PRIORITIES,
    THREAT_TYPES,
)

def _clean_str(v: Any) -> Any:
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v

def _lower_str(v: Any) -> Any:
    if isinstance(v, str):
        return v.strip().lower()
    return v

class ORMModel(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

# ============================================================
# COMPETITORS
# ============================================================

class CompetitorCreate(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=220,
    )

    website: str | None = None
    competitor_type: str = "direct"
    industry: str | None = None
    subsector: str | None = None
    headquarters: str | None = None
    country: str | None = "Kenya"

    counties: list[str] = Field(
        default_factory=list
    )

    year_established: int | None = None
    ownership: str | None = None
    parent_company: str | None = None
    description: str | None = None

    target_segments: list[str] = Field(
        default_factory=list
    )

    business_model: str | None = None

    profile_data: dict[str, Any] = Field(
        default_factory=dict
    )

    _clean_name = field_validator("name", mode="before")(_clean_str)
    _lower_type = field_validator("competitor_type", mode="before")(_lower_str)

    @field_validator("competitor_type")
    @classmethod
    def _validate_type(cls, v: str) -> str:
        if v not in COMPETITOR_TYPES:
            raise ValueError(f"competitor_type must be one of {COMPETITOR_TYPES}")
        return v

class CompetitorUpdate(BaseModel):

    name: str | None = None
    website: str | None = None
    competitor_type: str | None = None
    industry: str | None = None
    subsector: str | None = None
    headquarters: str | None = None
    country: str | None = None
    counties: list[str] | None = None
    year_established: int | None = None
    ownership: str | None = None
    parent_company: str | None = None
    description: str | None = None
    target_segments: list[str] | None = None
    business_model: str | None = None
    profile_data: dict[str, Any] | None = None
    is_active: bool | None = None

    _lower_type = field_validator("competitor_type", mode="before")(_lower_str)

    @field_validator("competitor_type")
    @classmethod
    def _validate_type(cls, v: str | None) -> str | None:
        if v is not None and v not in COMPETITOR_TYPES:
            raise ValueError(f"competitor_type must be one of {COMPETITOR_TYPES}")
        return v

class CompetitorOut(ORMModel):

    id: int
    name: str
    website: str | None
    competitor_type: str
    industry: str | None
    subsector: str | None
    headquarters: str | None
    country: str | None
    counties: list | None
    year_established: int | None = None
    ownership: str | None = None
    parent_company: str | None = None
    description: str | None
    target_segments: list | None = None
    business_model: str | None = None
    profile_data: dict | None = None
    is_active: bool
    last_reviewed_at: datetime | None = None
    tenant_id: str | None = None
    created_at: datetime
    updated_at: datetime

# ============================================================
# PRODUCTS
# ============================================================

class ProductCreate(BaseModel):

    competitor_id: int
    name: str = Field(min_length=2, max_length=220)
    category: str | None = None
    description: str | None = None
    target_customer: str | None = None
    features: list[str] = Field(default_factory=list)
    status: str = "active"

class ProductUpdate(BaseModel):

    name: str | None = None
    category: str | None = None
    description: str | None = None
    target_customer: str | None = None
    features: list[str] | None = None
    status: str | None = None

class ProductOut(ORMModel):

    id: int
    competitor_id: int
    name: str
    category: str | None
    description: str | None
    target_customer: str | None
    features: list | None
    status: str
    created_at: datetime
    updated_at: datetime

# ============================================================
# EVIDENCE
# ============================================================

class EvidenceCreate(BaseModel):

    title: str
    url: str | None = None
    publisher: str | None = None
    source_type: str = "public_web"
    published_at: datetime | None = None
    verification_status: str = "unverified"
    excerpt: str | None = None
    notes: str | None = None

class EvidenceOut(ORMModel):

    id: int
    title: str
    url: str | None
    publisher: str | None
    source_type: str
    published_at: datetime | None
    retrieved_at: datetime
    verification_status: str
    excerpt: str | None
    notes: str | None
    created_at: datetime

# ============================================================
# OBSERVATIONS
# ============================================================

class ObservationCreate(BaseModel):

    competitor_id: int | None = None
    category: str
    title: str
    description: str | None = None
    event_date: datetime | None = None
    geography: str | None = None
    business_relevance: str | None = None
    potential_impact: str | None = None

    confidence: str = "medium"
    priority: str = "medium"
    status: str = "new"

    assigned_to: str | None = None
    recommended_action: str | None = None
    source_id: int | None = None

    _lower = field_validator(
        "category", "confidence", "priority", "status", mode="before"
    )(_lower_str)

    @field_validator("category")
    @classmethod
    def _validate_category(cls, v: str) -> str:
        if v not in INTELLIGENCE_CATEGORIES:
            raise ValueError(f"category must be one of {INTELLIGENCE_CATEGORIES}")
        return v

    @field_validator("confidence")
    @classmethod
    def _validate_confidence(cls, v: str) -> str:
        if v not in CONFIDENCE_LEVELS:
            raise ValueError(f"confidence must be one of {CONFIDENCE_LEVELS}")
        return v

    @field_validator("priority")
    @classmethod
    def _validate_priority(cls, v: str) -> str:
        if v not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        return v

    @field_validator("status")
    @classmethod
    def _validate_status(cls, v: str) -> str:
        if v not in INTELLIGENCE_STATUSES:
            raise ValueError(f"status must be one of {INTELLIGENCE_STATUSES}")
        return v

class ObservationOut(ORMModel):

    id: int
    competitor_id: int | None
    category: str
    title: str
    description: str | None
    event_date: datetime | None
    detected_at: datetime
    geography: str | None
    business_relevance: str | None = None
    potential_impact: str | None = None
    confidence: str
    priority: str
    status: str
    assigned_to: str | None = None
    recommended_action: str | None = None
    source_id: int | None
    created_at: datetime

# ============================================================
# PRICING
# ============================================================

class PricingCreate(BaseModel):

    competitor_id: int
    product_id: int | None = None
    product_name: str

    pack_size: str | None = None

    price: float = Field(
        gt=0
    )

    currency: str = "KES"
    channel: str | None = None
    geography: str | None = None
    observed_at: datetime | None = None
    source_id: int | None = None

class PricingOut(ORMModel):

    id: int
    competitor_id: int
    product_id: int | None
    product_name: str
    pack_size: str | None
    price: float
    currency: str
    channel: str | None
    geography: str | None
    observed_at: datetime
    source_id: int | None
    created_at: datetime

# ============================================================
# THREATS AND OPPORTUNITIES
# ============================================================

class ThreatCreate(BaseModel):

    item_type: str

    title: str
    description: str | None = None

    competitor_id: int | None = None
    category: str | None = None
    geography: str | None = None

    likelihood: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    impact: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    priority: str = "medium"
    confidence: str = "medium"

    recommended_action: str | None = None
    status: str = "new"
    assigned_to: str | None = None
    source_id: int | None = None

    _lower = field_validator(
        "item_type", "priority", "confidence", "status", mode="before"
    )(_lower_str)

    @field_validator("item_type")
    @classmethod
    def _validate_item_type(cls, v: str) -> str:
        if v not in THREAT_TYPES:
            raise ValueError(f"item_type must be one of {THREAT_TYPES}")
        return v

    @field_validator("priority")
    @classmethod
    def _validate_priority(cls, v: str) -> str:
        if v not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        return v

    @field_validator("confidence")
    @classmethod
    def _validate_confidence(cls, v: str) -> str:
        if v not in CONFIDENCE_LEVELS:
            raise ValueError(f"confidence must be one of {CONFIDENCE_LEVELS}")
        return v

class ThreatOut(ORMModel):

    id: int
    item_type: str
    title: str
    description: str | None
    competitor_id: int | None
    category: str | None
    geography: str | None
    likelihood: float | None
    impact: float | None
    priority: str
    confidence: str
    recommended_action: str | None
    status: str
    assigned_to: str | None
    source_id: int | None
    created_at: datetime

# ============================================================
# STRATEGIC ANALYSIS
# ============================================================

class AnalysisCreate(BaseModel):

    framework: str

    subject_type: str = "organisation"
    subject_name: str

    findings: dict[str, Any]

    interpretation: str | None = None
    implications: str | None = None

    recommendations: list[str] = Field(
        default_factory=list
    )

    confidence: str = "medium"
    methodology_notes: str | None = None

    _lower_conf = field_validator("confidence", mode="before")(_lower_str)

    @field_validator("confidence")
    @classmethod
    def _validate_confidence(cls, v: str) -> str:
        if v not in CONFIDENCE_LEVELS:
            raise ValueError(f"confidence must be one of {CONFIDENCE_LEVELS}")
        return v

class AnalysisOut(ORMModel):

    id: int
    framework: str
    subject_type: str
    subject_name: str
    findings: dict
    interpretation: str | None
    implications: str | None
    recommendations: list | None
    confidence: str
    methodology_notes: str | None
    created_at: datetime

class StatusUpdate(BaseModel):

    status: str
    assigned_to: str | None = None

    _lower_status = field_validator("status", mode="before")(_lower_str)
