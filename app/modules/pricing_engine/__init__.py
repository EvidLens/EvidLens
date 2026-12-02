"""
EvidLens Price Oracle Module
Pricing intelligence system for crops, livestock, FMCGs and agro-inputs.
Covers: Fair Price, Arbitrage, Landed Cost, Margin, Forecast, Seasonality,
Budget, Hold/Sell, Substitution, Recipe Cost, Export/Import Parity,
Volatility, Scenario, Supplier Scorecard, Contract Tracker, Loss Tracker,
Food Basket Index, Production Guides, Consortium, Decision Log,
Peer Benchmarking, Forward/Basis, Quality-Adjusted Price, ESG Appendix.
"""

from .router import router as pricing_router

__all__ = ["pricing_router"]
