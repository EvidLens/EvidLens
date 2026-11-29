"""Shared constants for the Competitive Intelligence Engine."""

COMPETITOR_TYPES = (
    "direct",
    "indirect",
    "potential",
    "substitute",
)

INTELLIGENCE_CATEGORIES = (
    "pricing",
    "product",
    "marketing",
    "expansion",
    "partnership",
    "leadership",
    "financial",
    "regulatory",
    "digital",
    "customer",
    "talent",
    "innovation",
    "other",
)

INTELLIGENCE_STATUSES = (
    "new",
    "under_review",
    "monitoring",
    "action_required",
    "closed",
    "rejected",
)

THREAT_TYPES = (
    "threat",
    "opportunity",
)

PRIORITIES = (
    "low",
    "medium",
    "high",
    "critical",
)

CONFIDENCE_LEVELS = (
    "low",
    "medium",
    "high",
    "verified",
)

# ============================================================
# ADDITIONS - from your idea, no existing value changed
# ============================================================

# §8 - SWOT and Strategic Analysis Engine
STRATEGIC_FRAMEWORKS = (
    "swot",
    "pestle",
    "porters_five_forces",
    "bcg_matrix",
    "ansoff_matrix",
    "value_chain",
    "strategic_group_mapping",
    "vrio",
    "gap_analysis",
    "scenario_analysis",
)

STRATEGIC_SUBJECT_TYPES = (
    "organisation",
    "competitor",
    "industry",
    "product",
    "market",
)

# §11 - Competitive Battlecards
BATTLECARD_TYPES = (
    "sales",
    "marketing",
    "procurement",
    "product_development",
    "executive_strategy",
)

# §3 - Competitor Monitoring Engine
MONITORING_FREQUENCIES = (
    "daily",
    "weekly",
    "monthly",
)

# §7 - Customer and Consumer Intelligence / Win-Loss
CUSTOMER_INSIGHT_TYPES = (
    "satisfaction",
    "brand_awareness",
    "brand_preference",
    "loyalty",
    "purchase_intent",
    "switching",
    "win_reason",
    "loss_reason",
    "complaint",
    "unmet_need",
    "review",
    "survey",
    "interview",
    "focus_group",
    "retail_audit",
    "mystery_shopping",
    "social",
)

CUSTOMER_INSIGHT_SOURCES = (
    "survey",
    "interview",
    "focus_group",
    "retail_audit",
    "mystery_shopping",
    "review",
    "social",
    "secondary",
)

# §14 - Alerts / Watchlists
ALERT_SEVERITIES = (
    "info",
    "low",
    "medium",
    "high",
    "critical",
)

ALERT_STATUSES = (
    "new",
    "read",
    "dismissed",
    "actioned",
)

# §12 - Competitive Intelligence Reports
REPORT_TYPES = (
    "competitor_profile",
    "landscape",
    "benchmarking",
    "pricing",
    "product",
    "positioning",
    "customer_perception",
    "swot",
    "industry_competition",
    "market_entry",
    "threat_assessment",
    "opportunity",
    "monthly_briefing",
    "executive_briefing",
)

REPORT_FORMATS = (
    "pdf",
    "docx",
    "pptx",
    "xlsx",
)

# §5 - Market Positioning
POSITIONING_DIMENSIONS = (
    "price_vs_quality",
    "range_vs_coverage",
    "innovation_vs_affordability",
    "premium_vs_mass",
)
