from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field

class Risk(SQLModel, table=True):
    __tablename__ = "risks"
    id: Optional[int] = Field(default=None, primary_key=True)
    risk_id: str = Field(index=True, unique=True)
    title: str
    description: Optional[str] = None
    risk_type: str
    category: Optional[str] = None
    affected_sector: Optional[str] = None
    geographic_exposure: Optional[str] = None
    country: str = "Kenya"
    county: Optional[str] = None
    market: Optional[str] = None
    likelihood: int = 3
    impact: int = 3
    risk_score: int = 9
    severity: str = "Medium"
    potential_consequences: Optional[str] = None
    recommended_action: Optional[str] = None
    owner: Optional[str] = None
    department: Optional[str] = None
    status: str = "New"
    mitigation_plan: Optional[str] = None
    mitigation_notes: Optional[str] = None
    identified_date: Optional[str] = None
    next_review_date: Optional[str] = None
    last_reviewed: Optional[str] = None
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    evidence_json: str = "[]"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: Optional[str] = None
    updated_by: Optional[str] = None

class RiskAudit(SQLModel, table=True):
    __tablename__ = "risk_audit"
    id: Optional[int] = Field(default=None, primary_key=True)
    risk_id: str = Field(index=True)
    action: str
    field_name: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    changed_by: Optional[str] = None
    changed_at: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None
