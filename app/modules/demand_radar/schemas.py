# app/modules/demand_radar/schemas.py - FULL FINAL
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class DemandSignalCreate(BaseModel):
    title: str
    description: Optional[str] = None
    signal_type: str = "search"
    sector: str = "both"
    source: Optional[str] = None
    source_url: Optional[str] = None
    keywords: List[str] = []
    volume: int = 0
    growth_rate: float = 0.0
    intent_score: float = 0.0
    competition_score: float = 0.0
    commercial_value: float = 0.0
    confidence: float = 0.0
    buying_stage: str = "unknown"
    location: Optional[str] = None
    company: Optional[str] = None
    tags: List[str] = []

class DemandSignalOut(DemandSignalCreate):
    id: str
    tenant_id: str
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class WatchlistCreate(BaseModel):
    name: str
    keywords: List[str] = []
    signal_types: List[str] = []
    min_intent_score: float = 50.0
    sector: Optional[str] = None
    notify_email: bool = False

class WatchlistOut(WatchlistCreate):
    id: str
    tenant_id: str
    class Config:
        from_attributes = True
