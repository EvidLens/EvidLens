"""Pydantic v2 request/response schemas."""
from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Any

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class CountyOut(ORMModel):
    id: int
    code: str
    name: str
    capital: str | None = None
    area_km2: float | None = None
    population: int | None = None

class DatasetCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category: str = "custom"
    description: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    reference_period: str | None = None

class IndicatorCreate(BaseModel):
    county_name: str = Field(min_length=2, max_length=100)
    indicator: str = Field(min_length=2, max_length=150)
    value: float | None = None
    unit: str | None = None
    category: str = "custom"
    source: str | None = None
    reference_period: str | None = None
    geography_level: str = "county"

class BusinessCreate(BaseModel):
    county_name: str
    name: str
    category: str | None = None
    brand: str | None = None
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    source: str | None = None

class RiskCreate(BaseModel):
    county_name: str
    risk_type: str
    likelihood: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    mitigation: str | None = None
    evidence: str | None = None

class CompareRequest(BaseModel):
    counties: list[str] = Field(min_length=2, max_length=10)
    indicator: str
    reference_period: str | None = None

class SavedMapCreate(BaseModel):
    name: str
    config: dict[str, Any] = Field(default_factory=dict)

class ImportResult(BaseModel):
    dataset_id: int
    imported_rows: int
    skipped_rows: int
    errors: list[str] = []
