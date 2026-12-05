# app/modules/demand_radar/__init__.py - FULL FINAL
"""Demand Radar module - real demand signals, opportunities, watchlists. No demo / no seed."""

from .router import router
from .models import DemandSignal, Opportunity, Account, Watchlist, AuditLog
from .service import DemandRadarService
from .config import settings

__all__ = [
    "router",
    "DemandSignal",
    "Opportunity",
    "Account",
    "Watchlist",
    "AuditLog",
    "DemandRadarService",
    "settings",
]
