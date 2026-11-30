from sqlmodel import SQLModel, Field, Column, JSON
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel, field_validator
from sqlalchemy.sql import func
from sqlalchemy import Index
from enum import Enum

UTC = timezone.utc

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

# Canonical — must match app/core/plans.py + app/core/billing.py
ALL_MODULES = [
    "Competitive Engine",
    "Price Oracle",
    "Demand Radar",
    "County Mapper",
    "Consumer Pulse",
    "Risk Sentinel",
    "Policy Watch",
    "Funding Radar",
    "Export Navigator",
    "Local Sales",
    "Knowledge Base",
    "Report Builder",
    "AI Insights",
]

PLAN_MODULES = {
    "FREE": ["Competitive Engine", "Demand Radar", "Price Oracle"],
    "BASIC": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel"],
    "PROFESSIONAL": ["Competitive Engine", "Demand Radar", "Price Oracle", "County Mapper", "Consumer Pulse", "Risk Sentinel", "Policy Watch", "Knowledge Base", "Report Builder", "AI Insights"],
    "ENTERPRISE": ALL_MODULES,
}

class ReportType(str, Enum):
    MARKET_FEASIBILITY = "MARKET_FEASIBILITY"
    CONSUMER_ANALYSIS = "CONSUMER_ANALYSIS"
    INVESTOR_PITCH = "INVESTOR_PITCH"
    KRA_TAX = "KRA_TAX"
    BUSINESS_PLAN = "BUSINESS_PLAN"
    COMPETITOR_TRACKER = "COMPETITOR_TRACKER"
    FINANCIAL_PROJECTIONS = "FINANCIAL_PROJECTIONS"
    SWOT_ANALYSIS = "SWOT_ANALYSIS"
    RISK_ANALYSIS = "RISK_ANALYSIS"
    PRICING_STRATEGY = "PRICING_STRATEGY"
    UNIT_ECONOMICS = "UNIT_ECONOMICS"
    GO_TO_MARKET = "GO_TO_MARKET"
    OPERATIONAL_PLAN = "OPERATIONAL_PLAN"
    ESG_IMPACT = "ESG_IMPACT"
    EXECUTIVE_SUMMARY = "EXECUTIVE_SUMMARY"

class ReportFormat(str, Enum):
    PDF = "pdf"
    EXCEL = "excel"

class ReportStatus(str, Enum):
    GENERATING = "GENERATING"
    READY = "READY"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"

class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"

class SubscriptionTier(str, Enum):
    FREE = "FREE"
    BASIC = "BASIC"
    PROFESSIONAL = "PROFESSIONAL"
    ENTERPRISE = "ENTERPRISE"

class Plan(SQLModel, table=True):
    __tablename__ = "plan"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    monthly_kes: int = 0
    annual_kes: int = 0
    areas: int = 0
    products: int = 0
    users: int = 1
    competitors: int = 0
    leads_qtr: int = 0
    lens_tier: str = "Basic"

class Sector(SQLModel, table=True):
    __tablename__ = "sector"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    sector_number: int = Field(index=True, unique=True)
    name: str
    parent_category: str

class Funder(SQLModel, table=True):
    __tablename__ = "funder"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = ""
    type: str = ""
    sector: str = ""
    county: str = ""
    rating: Optional[int] = None
    min_amount: Optional[int] = None
    max_amount: Optional[int] = None
    interest_rate: Optional[float] = None
    requirements: str = ""
    apply_link: str = ""
    source_url: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)

class KenyaLensBusiness(SQLModel, table=True):
    __tablename__ = "kenyalens_business"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    sector: str
    county: str
    address: Optional[str] = None
    lat: float = 0
    lng: float = 0

# ---------- WORKSPACE MODELS ----------
class Workspace(SQLModel, table=True):
    __tablename__ = "workspaces"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=80)
    owner_id: int = Field(foreign_key="user.id", index=True)
    plan: str = Field(default="Free", max_length=20)
    credits: int = Field(default=0)
    logo_url: Optional[str] = Field(default=None, max_length=500)
    sector: Optional[str] = Field(default=None, max_length=100)
    county: Optional[str] = Field(default=None, max_length=100)
    currency: str = Field(default="KES", max_length=10)
    timezone: str = Field(default="Africa/Nairobi", max_length=50)
    status: str = Field(default="active", max_length=20)
    created_at: datetime = Field(default_factory=utc_now, sa_column_kwargs={"server_default": func.now()})
    updated_at: datetime = Field(default_factory=utc_now, sa_column_kwargs={"server_default": func.now(), "onupdate": func.now()})

    @property
    def plan_code(self) -> str:
        # Alias so guards / templates can use ws.plan_code or ws.plan interchangeably.
        # Property, not a column, so no migration needed.
        return self.plan or "Free"

    @property
    def workspace_id(self):
        return self.id

class WorkspaceMember(SQLModel, table=True):
    __tablename__ = "workspace_members"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    workspace_id: int = Field(foreign_key="workspaces.id", index=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    role: str = Field(default="member", max_length=20)
    full_name: Optional[str] = Field(default=None, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    created_at: datetime = Field(default_factory=utc_now, sa_column_kwargs={"server_default": func.now()})

class WorkspaceInvite(SQLModel, table=True):
    __tablename__ = "workspace_invites"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    workspace_id: int = Field(foreign_key="workspaces.id", index=True)
    email: str = Field(index=True, max_length=255)
    role: str = Field(default="member", max_length=20)
    token: str = Field(unique=True, index=True, max_length=255)
    invited_by: Optional[int] = Field(default=None)
    expires_at: Optional[datetime] = Field(default=None)
    accepted_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=utc_now, sa_column_kwargs={"server_default": func.now()})

class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_logs"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    workspace_id: Optional[str] = Field(default=None, index=True, max_length=50)
    user_id: Optional[int] = Field(default=None, index=True)
    action: Optional[str] = Field(default=None, max_length=100)
    report_id: Optional[int] = Field(default=None, index=True)
    entity_type: Optional[str] = Field(default=None, max_length=100)
    entity_id: Optional[str] = Field(default=None, max_length=100)
    old_value: Optional[str] = Field(default=None, max_length=1000)
    new_value: Optional[str] = Field(default=None, max_length=1000)
    ip: Optional[str] = Field(default=None, max_length=50)
    user_agent: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=utc_now, sa_column_kwargs={"server_default": func.now()})

class User(SQLModel, table=True):
    __tablename__ = "user"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str = ""
    name: str = ""
    phone: Optional[str] = None
    county: Optional[str] = None
    sector: Optional[str] = None
    credits: int = Field(default=0)
    tenant_id: Optional[str] = None
    current_workspace_id: Optional[int] = Field(default=None, foreign_key="workspaces.id")
    reset_token: Optional[str] = None
    reset_token_expires: Optional[datetime] = None
    consent_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @property
    def workspace_id(self):
        # Alias: workspace_id == current_workspace_id. Property, not a column.
        return self.current_workspace_id

    @property
    def full_name(self):
        return self.name or ""

class Payment(SQLModel, table=True):
    __tablename__ = "payment"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    amount_kes: float = 0
    plan_code: str = ""
    status: str = "pending"
    mpesa_code: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class Report(SQLModel, table=True):
    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_user_status", "user_id", "status"),
        Index("ix_reports_type_country", "report_type", "country"),
        {"extend_existing": True}
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    title: str = Field(max_length=500)
    report_type: str = Field(default="MARKET_FEASIBILITY", max_length=100)
    format: str = Field(default="pdf", max_length=20)
    file_type: Optional[str] = Field(default="pdf", max_length=20)
    status: str = Field(default="GENERATING", max_length=50)
    query: Optional[str] = Field(default=None, max_length=500)
    sector: Optional[str] = Field(default=None, max_length=100)
    country: str = Field(default="Kenya", max_length=100)
    county: Optional[str] = Field(default=None, index=True, max_length=100)
    sub_county: Optional[str] = Field(default=None, index=True, max_length=100)
    ward: Optional[str] = Field(default=None, index=True, max_length=100)
    town: Optional[str] = Field(default=None, index=True, max_length=100)
    file_path: Optional[str] = Field(default=None, max_length=500)
    file_size_kb: Optional[int] = Field(default=None, ge=0)
    download_count: int = Field(default=0, ge=0)
    is_branded: bool = Field(default=False)
    kra_compliant: bool = Field(default=True)
    report_metadata: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    payment_id: Optional[int] = Field(default=None)
    is_auto_weekly: bool = Field(default=False)
    expires_at: Optional[datetime] = None
    error_message: Optional[str] = Field(default=None, max_length=1000)
    data: Dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_column_kwargs={"server_default": func.now()})

class AddOn(SQLModel, table=True):
    __tablename__ = "addon"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    setup_fee: int = 0
    annual_fee: int = 0
    best_for: str = ""

class ALCService(SQLModel, table=True):
    __tablename__ = "alcservice"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    price: int = 0
    best_for: str = ""

class UserSubscription(SQLModel, table=True):
    __tablename__ = "usersubscription"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="user.id")
    tenant_id: Optional[str] = Field(index=True, default=None)
    module_name: Optional[str] = Field(index=True, default=None)
    plan_name: str = Field(default="FREE", index=True)
    plan_code: str = Field(default="FREE", index=True)
    payment_reference: Optional[str] = Field(default=None)
    lead_credits: int = 0
    api_credits: int = 0
    status: str = Field(default="active", index=True)
    starts_at: Optional[datetime] = Field(default=None)
    expires_at: Optional[datetime] = Field(default=None, index=True)
    renews_at: Optional[datetime] = Field(default=None)
    default_county: Optional[str] = None
    default_sub_county: Optional[str] = None
    default_ward: Optional[str] = None

class Subscription(SQLModel, table=True):
    __tablename__ = "subscription"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    plan: str = "FREE"
    billing: str = "monthly"
    status: str = Field(default="Pending")
    credits: int = 0
    expires_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class GeoFilter(SQLModel, table=True):
    __tablename__ = "geofilter"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    country: str = "Kenya"
    county: Optional[str] = Field(index=True, default=None)
    sub_county: Optional[str] = Field(index=True, default=None)
    ward: Optional[str] = Field(index=True, default=None)
    sector_id: int = Field(foreign_key="sector.id")

class Module(SQLModel, table=True):
    __tablename__ = "module"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    module_number: int = 0
    lane: str = ""
    name: str = ""
    usage: str = ""
    how_it_helps: str = ""
    sector_examples: str = ""
    min_plan: str = Field(default="FREE", index=True)
    geo_enabled: bool = True

class GeoData(SQLModel, table=True):
    __tablename__ = "geo_data"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=100)
    type: str = Field(default="county", index=True, max_length=20)
    parent: Optional[str] = Field(default=None, index=True, max_length=100)
    county: Optional[str] = Field(default=None, index=True, max_length=100)
    code: Optional[str] = Field(default=None, index=True, max_length=10)
    region: Optional[str] = Field(default=None, index=True, max_length=50)
    headquarters: Optional[str] = Field(default=None, max_length=100)

class Company(SQLModel, table=True):
    __tablename__ = "company"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    sector: str
    county: str

class MarketMetric(SQLModel, table=True):
    __tablename__ = "market_metrics"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id")
    product: Optional[str] = None
    county: Optional[str] = None
    subcounty: Optional[str] = None
    sector: Optional[str] = None
    company_name: Optional[str] = None
    avg_price_kes: Optional[float] = None
    demand_score: Optional[float] = None
    source: Optional[str] = None
    source_url: Optional[str] = None
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

class NewsArticle(SQLModel, table=True):
    __tablename__ = "news_articles"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    title: Optional[str] = None
    summary: Optional[str] = None
    source: Optional[str] = None
    category: Optional[str] = Field(default=None, index=True)
    url: Optional[str] = None
    county: Optional[str] = None
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    published_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class SectorReport(SQLModel, table=True):
    __tablename__ = "sector_reports"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    sector: str = Field(index=True, max_length=100)
    county: Optional[str] = Field(default=None, index=True, max_length=50)
    title: str = Field(max_length=255)
    summary: str = ""
    key_insights: List[dict] = Field(default=[], sa_column=Column(JSON))
    market_size_kes: Optional[float] = Field(default=None)
    growth_rate_percent: Optional[float] = Field(default=None)
    top_challenges: List[dict] = Field(default=[], sa_column=Column(JSON))
    opportunities: List[dict] = Field(default=[], sa_column=Column(JSON))
    data_sources: List[dict] = Field(default=[], sa_column=Column(JSON))
    generated_by: str = Field(default="EvidLens AI RAG", max_length=100)
    version: str = Field(default="v1.0", max_length=20)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_column_kwargs={"server_default": func.now()})
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_column_kwargs={"server_default": func.now(), "onupdate": func.now()})

class Deal(SQLModel, table=True):
    __tablename__ = "deals"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    funder_id: Optional[int] = Field(default=None, foreign_key="funder.id")
    title: str = ""
    company_name: str = ""
    amount: float = 0
    deal_type: str = ""
    stage: str = ""
    status: str = Field(default="pending")
    description: Optional[str] = None
    terms: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    closed_at: Optional[datetime] = None

class Policy(SQLModel, table=True):
    __tablename__ = "policy"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = ""
    summary: str = ""
    impact_statement: str = ""
    category: str = ""
    sector: str = ""
    county: str = ""
    impact: str = ""
    url: str = ""
    published_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaLensSurvey(SQLModel, table=True):
    __tablename__ = "kenyalens_survey"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(index=True, default=None)
    tenant_id: Optional[str] = Field(index=True, default=None)
    business_id: Optional[int] = Field(index=True, foreign_key="kenyalens_business.id", default=None)
    title: str = ""
    status: str = "draft"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaLensResponse(SQLModel, table=True):
    __tablename__ = "kenyalens_response"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: Optional[str] = Field(index=True, default=None)
    survey_id: int = Field(index=True)
    respondent_phone: Optional[str] = None
    data: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaTenant(SQLModel, table=True):
    __tablename__ = "kenya_tenants"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaLensMember(SQLModel, table=True):
    __tablename__ = "kenyalens_member"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(index=True, default=None)
    tenant_id: Optional[str] = Field(index=True, default=None)
    email: str = ""
    role: str = Field(default="member")
    status: str = Field(default="pending")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaLensAlert(SQLModel, table=True):
    __tablename__ = "kenya_lens_alerts"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(index=True, default=None)
    tenant_id: Optional[str] = Field(index=True, default=None)
    title: str = ""
    description: str = ""
    module: str = ""
    severity: str = Field(default="info")
    is_read: bool = Field(default=False)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaLensApiUsage(SQLModel, table=True):
    __tablename__ = "kenya_lens_api_usage"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(index=True, default="")
    api_key: str = Field(index=True, default="")
    endpoint: str = ""
    tenant_id: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class Notification(SQLModel, table=True):
    __tablename__ = "notifications"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True)
    message: str = ""
    type: str = ""
    channel: str = ""
    status: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class PriceData(SQLModel, table=True):
    __tablename__ = "price_data"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: Optional[str] = Field(index=True, default=None)
    product_name: str = ""
    county: str = ""
    sector: str = ""
    price: Optional[float] = None
    source_url: Optional[str] = None
    source_name: Optional[str] = None
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

class ExportOpportunity(SQLModel, table=True):
    __tablename__ = "export_opportunities"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: Optional[str] = Field(index=True, default=None)
    country: str = ""
    product: str = ""
    opportunity_score: Optional[float] = None
    destination: Optional[str] = None
    county: Optional[str] = None
    description: Optional[str] = None
    source_url: Optional[str] = None
    source_name: Optional[str] = None
    last_verified_at: Optional[datetime] = None
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class MarketSearch(SQLModel, table=True):
    __tablename__ = "market_searches"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="user.id")
    query: str = ""
    sector: Optional[str] = Field(default=None, index=True)
    county: Optional[str] = Field(default=None, index=True)
    product: Optional[str] = Field(default=None, index=True)
    filters: Optional[Dict] = Field(default={}, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KnowledgeChunk(SQLModel, table=True):
    __tablename__ = "knowledge_chunks"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    sector: str = Field(index=True, max_length=100)
    county: Optional[str] = Field(default=None, index=True, max_length=50)
    chunk_text: str = ""
    chunk_type: str = Field(default="", max_length=50)
    source: str = Field(default="", max_length=100)
    embedding: Optional[Dict] = Field(default=None, sa_column=Column(JSON))
    chunk_metadata: Dict = Field(default={}, sa_column=Column(JSON))
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class ConsumerFeedback(SQLModel, table=True):
    __tablename__ = "consumer_feedback"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(index=True, default=None)
    text: str = ""
    sentiment: Optional[str] = None
    county: Optional[str] = None
    sector: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class SentimentSummary(SQLModel, table=True):
    __tablename__ = "sentiment_summaries"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    sector: str = ""
    county: str = ""
    sentiment: str = ""
    count: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class DataSource(SQLModel, table=True):
    __tablename__ = "data_sources"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = ""
    url: Optional[str] = None
    last_fetched: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KenyaLensSubscription(SQLModel, table=True):
    __tablename__ = "kenyalens_subscription"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    plan: str = Field(default="FREE", index=True)
    status: str = Field(default="active")
    renews_at: Optional[datetime] = Field(default=None)
    api_credits: int = Field(default=10)
    features_json: str = Field(default="[]")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class SocialMention(SQLModel, table=True):
    __tablename__ = "social_mentions"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    platform: Optional[str] = Field(default=None, index=True, max_length=50)
    content: Optional[str] = None
    author: Optional[str] = Field(default=None, max_length=255)
    url: Optional[str] = None
    sentiment: Optional[str] = Field(default=None, max_length=50)
    county: Optional[str] = Field(default=None, index=True, max_length=50)
    sector: Optional[str] = Field(default=None, index=True, max_length=100)
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class Funding(SQLModel, table=True):
    __tablename__ = "fundings"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    deal_id: int = Field(foreign_key="deals.id")
    funder_id: int = Field(foreign_key="funder.id")
    user_id: int = Field(foreign_key="user.id")
    amount: float = 0
    status: str = Field(default="applied")
    application_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    funding_date: Optional[datetime] = None

class Competitor(SQLModel, table=True):
    __tablename__ = "competitor"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = ""
    sector: str = ""
    county: str = ""
    lat: float = 0
    lng: float = 0
    workspace_id: Optional[str] = Field(default="default", index=True, max_length=50)

class DetailedAnalysisRequest(BaseModel):
    product: str
    sector: str
    county: str
    subcounties: List[str] = Field(default=["All"])
    budget_kes: float = 0
    business_model: str = "Retail"
    @field_validator("product", "sector", "county")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v
    model_config = {"extra": "allow"}

class Buyer(SQLModel, table=True):
    __tablename__ = "buyers"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    company: str = ""
    country: str = ""
    product: str = ""
    hs: str = Field(default="", index=True, max_length=20)
    source: str = Field(default="Volza", max_length=50)
    shipments: Optional[int] = None
    last_shipment: Optional[str] = None
    contact_locked: bool = Field(default=True)
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class BuyerSearchCache(SQLModel, table=True):
    __tablename__ = "buyer_search_cache"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    product: str = ""
    hs: str = Field(default="", index=True, max_length=20)
    country: str = Field(default="", index=True)
    result_json: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class KeprobaRequest(SQLModel, table=True):
    __tablename__ = "keproba_requests"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    user_email: str = ""
    company: str = ""
    product: str = ""
    hs: str = Field(default="", max_length=20)
    country: str = ""
    volume: str = ""
    message: str = ""
    status: str = Field(default="pending", index=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

class SavedFair(SQLModel, table=True):
    __tablename__ = "saved_fairs"
    __table_args__ = {"extend_existing": True}
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)
    user_email: str = ""
    fair_name: str = ""
    city: str = ""
    remind: bool = Field(default=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
