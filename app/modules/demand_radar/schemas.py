# app/modules/demand_radar/schemas.py - FULL FINAL - REAL / PRODUCTION
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from datetime import datetime

class DemandSignalCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=250)
    description: Optional[str] = None
    signal_type: str = "search"
    sector: str = "both"
    source: Optional[str] = None
    source_url: Optional[str] = None
    keywords: List[str] = []
    volume: int = Field(default=0, ge=0)
    growth_rate: float = Field(default=0.0, ge=-100.0, le=1000.0)
    intent_score: float = Field(default=0.0, ge=0.0, le=100.0)
    competition_score: float = Field(default=0.0, ge=0.0, le=100.0)
    commercial_value: float = Field(default=0.0, ge=0.0)
    confidence: float = Field(default=0.0, ge=0.0, le=100.0)
    buying_stage: str = "unknown"
    location: Optional[str] = None
    company: Optional[str] = None
    tags: List[str] = []

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("title is required")
        return v

    @field_validator("source_url")
    @classmethod
    def _source_url_must_be_http(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if v and not v.startswith("http"):
                raise ValueError("source_url must start with http:// or https://")
            if not v:
                return None
        return v

class DemandSignalOut(DemandSignalCreate):
    id: str
    tenant_id: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class WatchlistCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    keywords: List[str] = []
    signal_types: List[str] = []
    min_intent_score: float = Field(default=50.0, ge=0.0, le=100.0)
    sector: Optional[str] = None
    notify_email: bool = False

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("watchlist name is required")
        return v

class WatchlistOut(WatchlistCreate):
    id: str
    tenant_id: str

    class Config:
        from_attributes = True
