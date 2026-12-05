from pydantic_settings import BaseSettings
from typing import List

class DemandRadarSettings(BaseSettings):
    # Scoring weights (tunable)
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

    class Config:
        env_prefix = "DEMAND_RADAR_"

settings = DemandRadarSettings()
