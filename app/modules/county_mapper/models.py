"""SQLAlchemy 2.x persistence models for County Mapper."""
from datetime import datetime, timezone
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, Text, Boolean, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON
try:
    from app.core.db import Base
except ImportError:
    from app.database import Base

def now_utc():
    return datetime.now(timezone.utc)

class County(Base):
    __tablename__ = "cm_counties"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    capital: Mapped[str | None] = mapped_column(String(120), nullable=True)
    area_km2: Mapped[float | None] = mapped_column(Float, nullable=True)
    population: Mapped[int | None] = mapped_column(Integer, nullable=True)
    geometry: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class Dataset(Base):
    __tablename__ = "cm_datasets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40), index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_name: Mapped[str | None] = mapped_column(String(250), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    reference_period: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    columns_json: Mapped[list] = mapped_column(JSON, default=list)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class Indicator(Base):
    __tablename__ = "cm_indicators"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("cm_datasets.id", ondelete="CASCADE"), index=True)
    county_id: Mapped[int | None] = mapped_column(ForeignKey("cm_counties.id"), index=True, nullable=True)
    geography_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    geography_level: Mapped[str] = mapped_column(String(30), default="county")
    indicator: Mapped[str] = mapped_column(String(150), index=True)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(60), nullable=True)
    category: Mapped[str] = mapped_column(String(40), default="custom")
    source: Mapped[str | None] = mapped_column(String(250), nullable=True)
    reference_period: Mapped[str | None] = mapped_column(String(80), nullable=True)
    extra_json: Mapped[dict] = mapped_column(JSON, default=dict)
    __table_args__ = (Index("ix_cm_indicator_geo", "indicator", "county_id"),)

class GeoFeature(Base):
    __tablename__ = "cm_geo_features"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("cm_datasets.id", ondelete="CASCADE"), index=True)
    county_name: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    feature_type: Mapped[str] = mapped_column(String(50), default="feature")
    geometry: Mapped[dict] = mapped_column(JSON)
    properties: Mapped[dict] = mapped_column(JSON, default=dict)

class BusinessLocation(Base):
    __tablename__ = "cm_business_locations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    county_name: Mapped[str] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(150), nullable=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    source: Mapped[str | None] = mapped_column(String(250), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class MapLayer(Base):
    __tablename__ = "cm_map_layers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(150))
    layer_type: Mapped[str] = mapped_column(String(40))
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("cm_datasets.id"), nullable=True)
    style_json: Mapped[dict] = mapped_column(JSON, default=dict)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class SavedMap(Base):
    __tablename__ = "cm_saved_maps"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(150))
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

class RiskAssessment(Base):
    __tablename__ = "cm_risk_assessments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    county_name: Mapped[str] = mapped_column(String(100), index=True)
    risk_type: Mapped[str] = mapped_column(String(100))
    likelihood: Mapped[int] = mapped_column(Integer)
    impact: Mapped[int] = mapped_column(Integer)
    score: Mapped[int] = mapped_column(Integer)
    mitigation: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
