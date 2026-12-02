"""
EvidLens Price Oracle - Schemas (Pydantic v2)
Request / Response contracts for every calculator, guide, consortium,
decision log, peer benchmark, export and API endpoint.
"""
from datetime import date, datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

# ------------------------------------------------------------------
# Base
# ------------------------------------------------------------------
class OracleBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

# ------------------------------------------------------------------
# Commodities / Markets / Prices
# ------------------------------------------------------------------
class CommodityOut(OracleBase):
    id: int
    code: str
    name: str
    category: str
    default_unit: str

class MarketOut(OracleBase):
    id: int
    code: str
    name: str
    county: str

class PricePointOut(OracleBase):
    id: int
    commodity_code: str
    commodity_name: str
    market_code: Optional[str] = None
    market_name: Optional[str] = None
    county: Optional[str] = None
    grade_code: Optional[str] = None
    price_date: date
    unit: str
    unit_qty_kg: Optional[float] = None
    price: float
    price_per_kg: Optional[float] = None
    source_type: str
    source_name: Optional[str] = None
    is_verified: bool = False
    confidence: float = 0.5
    freshness: str = "STALE"
    collected_at: datetime

class PriceHistoryPoint(BaseModel):
    price_date: date
    price: float
    price_per_kg: Optional[float] = None
    unit: str
    source_name: Optional[str] = None
    market_name: Optional[str] = None

# ------------------------------------------------------------------
# Fair Price
# ------------------------------------------------------------------
class FairPriceRequest(BaseModel):
    commodity_code: str
    market_code: Optional[str] = None
    county: Optional[str] = None
    grade_code: Optional[str] = None
    on_date: Optional[date] = None
    quoted_price: Optional[float] = None

class FairPriceResponse(BaseModel):
    commodity_code: str
    market: Optional[str] = None
    grade: Optional[str] = None
    date: date
    fair_low: float
    fair_high: float
    median: float
    unit: str
    unit_qty_kg: Optional[float] = None
    price_per_kg: Optional[float] = None
    sample_size: int
    confidence: float
    freshness: str = "STALE"
    recommendation: str
    verdict: str = "FAIR"
    diff_pct: Optional[float] = None

class QualityAdjustedRequest(BaseModel):
    base_price: float
    moisture_pct: float = 14.0
    aflatoxin_ppb: float = 10.0
    grade: str = "A"

class QualityAdjustedResponse(BaseModel):
    base: float
    adjusted: float
    discount_pct: float
    reason: str

# ------------------------------------------------------------------
# Landed Cost / Margin / Arbitrage
# ------------------------------------------------------------------
class LandedCostRequest(BaseModel):
    commodity_code: str
    farmgate_price: float
    unit: str = "bag"
    distance_km: float = 0.0
    transport_rate_per_km: float = 15.0
    cess_per_unit: float = 0.0
    loading_cost: float = 0.0
    storage_days: int = 0
    storage_cost_per_day: float = 0.0
    loss_pct: float = 3.0
    finance_cost_pct: float = 0.0

class LandedCostResponse(BaseModel):
    landed_cost: float
    landed_per_kg: Optional[float] = None
    breakdown: Dict[str, float]
    unit: str

class MarginRequest(BaseModel):
    buy_price: float
    sell_price: float
    transport: float = 0.0
    packaging: float = 0.0
    labour: float = 0.0
    loss_pct: float = 3.0

class MarginResponse(BaseModel):
    cost: float
    gross: float
    margin_pct: float
    break_even: float
    verdict: str

class ArbitrageOpportunity(BaseModel):
    commodity_code: str
    buy_market: str
    sell_market: str
    buy_price: float
    sell_price: float
    transport_estimate: float
    net_margin: float
    margin_pct: float
    unit: str
    verdict: str = "PROFITABLE"

class ArbitrageRequest(BaseModel):
    buy_price: float
    sell_price: float
    transport: float = 0.0
    cess: float = 0.0
    loading: float = 0.0
    storage: float = 0.0
    loss_pct: float = 3.0

# ------------------------------------------------------------------
# Budget / Hold-Sell / Substitution / Recipe / Parity / Scenario
# ------------------------------------------------------------------
class BudgetRequest(BaseModel):
    monthly_bags: float
    months: int
    current_price: float
    seasonality_factor: float = 1.0

class BudgetResponse(BaseModel):
    total_bags: float
    current_price: float
    budget: float
    monthly_budget: float
    best_buy_month: Optional[int] = None

class HoldSellRequest(BaseModel):
    current_price: float
    expected_price: float
    storage_per_bag: float = 100.0
    months: int = 2

class HoldSellResponse(BaseModel):
    current: float
    expected: float
    gain: float
    storage_cost: float
    net: float
    verdict: str

class SubstituteOut(BaseModel):
    substitute: str
    saving_pct: float

class RecipeIngredient(BaseModel):
    product: str
    pct: float = Field(..., ge=0, le=1)

class RecipeRequest(BaseModel):
    ingredients: List[RecipeIngredient]
    prices_per_kg: Dict[str, float]

class RecipeResponse(BaseModel):
    lines: List[Dict[str, Any]]
    cost_50kg: float
    cost_per_kg: float

class ExportParityRequest(BaseModel):
    local_per_bag: float
    bag_kg: float = 90.0
    usd_kes: float = 130.0
    safex_usd_per_tonne: float = 380.0
    freight_usd_per_tonne: float = 80.0

class ExportParityResponse(BaseModel):
    local_usd_tonne: float
    parity_usd_tonne: float
    diff_pct: float
    window: str

class ImportParityRequest(BaseModel):
    local_per_bag: float
    import_per_bag: float

class ImportParityResponse(BaseModel):
    local: float
    import_price: float
    diff_pct: float
    verdict: str

class ScenarioRequest(BaseModel):
    base_price: float
    diesel_pct: float = 0.0
    tanzania_ban: bool = False
    rains_fail: bool = False

class ScenarioResponse(BaseModel):
    base: float
    scenario_price: float
    change_pct: float

class VolatilityResponse(BaseModel):
    volatility: str
    spread_pct: float
    min: float
    max: float
    history_count: int

class SeasonalityResponse(BaseModel):
    cheapest_month: Optional[int] = None
    expensive_month: Optional[int] = None
    harvest: List[int] = []

class ForecastPoint(BaseModel):
    month_ahead: int
    price: float
    low: float
    high: float

class ForecastResponse(BaseModel):
    forecast: List[ForecastPoint]
    confidence: int
    seasonality: SeasonalityResponse
    disclaimer: str

class ForwardCurveResponse(BaseModel):
    spot: float
    forward: List[Dict[str, Any]]
    note: str

# ------------------------------------------------------------------
# Supplier / Contract / Loss
# ------------------------------------------------------------------
class SupplierCreate(BaseModel):
    name: str
    county: str
    phone: str = ""

class SupplierOut(OracleBase):
    id: int
    name: str
    county: str
    phone: str
    on_time_pct: float
    quality: float

class SupplierQuoteCreate(BaseModel):
    supplier_id: int
    product: str
    county: str
    price: float
    unit: str = "bag"

class ContractCreate(BaseModel):
    product: str
    county: str
    price: float
    qty_bags: float
    start_date: date
    end_date: date
    supplier_id: Optional[int] = None

class ContractOut(OracleBase):
    id: int
    product: str
    county: str
    price_kes: float
    qty_bags: float
    start_date: date
    end_date: date
    status: str

class LossRequest(BaseModel):
    qty: float
    price: float
    loss_pct: float = 0.12

class LossResponse(BaseModel):
    loss_qty: float
    loss_value: float
    saving_if_2day_cycle: float

# ------------------------------------------------------------------
# Watchlist / Alerts
# ------------------------------------------------------------------
class WatchlistCreate(BaseModel):
    product: str
    county: str
    market: str = ""

class WatchlistOut(OracleBase):
    id: int
    product: str
    county: str
    market: str

class AlertRuleCreate(BaseModel):
    commodity_code: str
    market_code: Optional[str] = None
    county: Optional[str] = None
    condition: str = Field(..., pattern="^(above|below|change_pct)$")
    threshold: float
    channel: str = "in-app"

class AlertRuleOut(OracleBase):
    id: int
    product: str
    county: str
    condition: str
    threshold: float
    channel: str
    active: bool

# ------------------------------------------------------------------
# Production Guide
# ------------------------------------------------------------------
class ProductionStage(BaseModel):
    day: str
    name: str
    inputs: List[str] = []
    practice: str
    why: str

class ProductionGuideResponse(BaseModel):
    product: str
    category: str
    overview: str
    cycle_days: int
    stages: List[ProductionStage]
    expected_output: str
    kpis: List[str] = []
    risks: List[str] = []
    market_timing: str
    consortium: str
    input_calculator: Dict[str, Any] = {}

class InputCalcResponse(BaseModel):
    product: str
    quantity: float
    requirements: Dict[str, float]
    note: str

# ------------------------------------------------------------------
# Consortium
# ------------------------------------------------------------------
class ConsortiumBenchmarkResponse(BaseModel):
    members: int
    member_median: float
    market: float
    members_vs_market_pct: float
    verdict: str

class CollectiveBuyResponse(BaseModel):
    members: int
    total_qty: float
    total_cost: float
    bulk_saving: float
    cost_per_member: float

class CollectiveSellResponse(BaseModel):
    individual_total: float
    collective_total: float
    extra_gain: float
    gain_per_member: float

class MemberScorecardResponse(BaseModel):
    member: str
    on_time: float
    quality: float
    volume: float
    vs_market_pct: float
    score: float
    tier: str

# ------------------------------------------------------------------
# Decision Log / Peer / Basket / ESG
# ------------------------------------------------------------------
class DecisionLogCreate(BaseModel):
    product: str
    county: str
    question: str
    recommendation: str
    reasoning: str = ""
    data_used: str = ""

class DecisionLogOut(OracleBase):
    id: int
    product: str
    county: str
    question: str
    recommendation: str
    reasoning: str
    outcome: str
    created_at: datetime

class PeerBenchmarkResponse(BaseModel):
    your_price: float
    peer_median: float
    peer_min: float
    peer_max: float
    peers: int
    diff_pct: float
    percentile: float
    verdict: str

class BasketLine(BaseModel):
    product: str
    weight: float
    price_per_kg: float
    contribution: float

class BasketResponse(BaseModel):
    index_per_kg: float
    lines: List[BasketLine]
    note: str

class EsgAppendixResponse(BaseModel):
    product: str
    county: str
    origin: str
    sustainable_flag: bool
    note: str
    disclaimer: str

class FairPriceResponse(BaseModel):
    product: str
    county: str = ""
    fair_price: float | None = None
    fair_price_per_kg: float | None = None
    unit: str = "bag"
    price_range: list[float] = []
    n_prices: int = 0
    confidence: str = "LOW"
    verdict: str = "NO_DATA"

class LandedCostResponse(BaseModel):
    product: str
    qty: float = 1.0
    landed_cost_per_unit: float = 0.0
    total_landed_cost: float = 0.0

class ArbitrageOpportunity(BaseModel):
    commodity_code: str
    buy_market: str = ""
    sell_market: str = ""
    buy_price: float = 0.0
    sell_price: float = 0.0
    margin_pct: float = 0.0
    margin_per_unit: float = 0.0

class AlertRuleCreate(BaseModel):
    product: str
    county: str
    condition: str = "below"
    threshold: float = 0.0

# ------------------------------------------------------------------
# Oracle Full / External API
# ------------------------------------------------------------------
class OracleResponse(BaseModel):
    found: bool
    product: str
    county: str
    price: Optional[float] = None
    unit: Optional[str] = None
    unit_qty_kg: Optional[float] = None
    price_per_kg: Optional[float] = None
    formatted: Optional[str] = None
    source: Optional[str] = None
    market: Optional[str] = None
    stage: Optional[str] = None
    observed_at: Optional[str] = None
    freshness: Optional[str] = None
    age_days: Optional[int] = None
    confidence: Optional[str] = None
    history: List[Dict[str, Any]] = []
    fair: Optional[Dict[str, Any]] = None
    volatility: Optional[Dict[str, Any]] = None
    forecast: Optional[Dict[str, Any]] = None
    substitutes: List[Dict[str, Any]] = []
    scenario: Optional[Dict[str, Any]] = None
    arbitrage: Optional[Dict[str, Any]] = None
    cheapest_county: Optional[Any] = None
    county_comparison: List[Dict[str, Any]] = []

class ApiKeyOut(BaseModel):
    api_key: str
    note: str = "Save it once. It is hashed in DB."
