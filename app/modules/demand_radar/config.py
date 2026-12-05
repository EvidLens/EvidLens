# app/modules/demand_radar/config.py - FULL FINAL - REAL / PRODUCTION
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List

class DemandRadarSettings(BaseSettings):
    # Scoring weights (tunable) - MUST sum to 1.0
    weight_volume: float = 0.30
    weight_growth: float = 0.25
    weight_intent: float = 0.25
    weight_competition: float = 0.20

    # Freshness
    signal_half_life_days: int = 14          # score decays over time
    opportunity_rebuild_interval_hours: int = 6

    # Multi-tenancy
    enable_multi_tenancy: bool = True

    # Features
    enable_audit_log: bool = True
    enable_buying_stage: bool = True
    enable_account_scoring: bool = True

    # Dev mode - ONLY for local. NEVER true on Render / production.
    dev_mode: bool = False

    # RSS Ingestion - used by ingestion.py
    feeds: str = "https://www.businessdailyafrica.com/rss,https://www.theeastafrican.co.ke/rss,https://www.capitalfm.co.ke/business/rss,https://feeds.reuters.com/reuters/businessNews,https://www.cnbcafrica.com/rss"
    rss_timeout: int = 15
    rss_max_per_feed: int = 20

    @field_validator("weight_volume", "weight_growth", "weight_intent", "weight_competition")
    @classmethod
    def _check_weight_range(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("Weights must be between 0 and 1")
        return v

    @field_validator("signal_half_life_days")
    @classmethod
    def _check_half_life(cls, v: int) -> int:
        if v < 1:
            raise ValueError("signal_half_life_days must be >= 1")
        return v

    def validate_weights_sum(self):
        total = self.weight_volume + self.weight_growth + self.weight_intent + self.weight_competition
        if abs(total - 1.0) > 0.001:
            raise ValueError(f"Scoring weights must sum to 1.0, got {total}")

    class Config:
        env_prefix = "DEMAND_RADAR_"

settings = DemandRadarSettings()
# Fail fast on startup if weights are misconfigured - do not silently ship wrong scores
settings.validate_weights_sum()
