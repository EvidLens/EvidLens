# app/modules/report_builder/products.py
REPORT_TYPES = {
    "executive": {"label": "Executive Intelligence Brief", "desc": "Decision-focused briefing for senior leadership.", "audience": "Boards, CEOs, senior management", "sections": ["Executive brief", "Priority signals", "Decision agenda", "Evidence & limitations"]},
    "market": {"label": "Market Intelligence Report", "desc": "Industry conditions, demand, supply and opportunity.", "audience": "Commercial teams, investors, manufacturers", "sections": ["Market landscape", "Market signals", "Consumer & stakeholder insight", "Opportunity assessment", "Outlook"]},
    "brand": {"label": "Brand & Reputation Intelligence", "desc": "Reputation, sentiment, campaign and stakeholder narratives.", "audience": "PR, marketing, communications, corporate affairs", "sections": ["Reputation overview", "Sentiment drivers", "Narrative themes", "Issues & response", "Brand recommendations"]},
    "competitive": {"label": "Competitive Intelligence Report", "desc": "Competitor visibility, positioning and strategic activity.", "audience": "Strategy, business development, commercial teams", "sections": ["Competitive landscape", "Share of voice", "Competitor signals", "Benchmarking", "Strategic implications"]},
    "policy": {"label": "Public Affairs & Policy Intelligence", "desc": "Policy, public sentiment, stakeholders and regulatory developments.", "audience": "Public sector, NGOs, development partners", "sections": ["Policy landscape", "Stakeholder positions", "Public narrative", "Regulatory signals", "Engagement priorities"]},
    "risk": {"label": "Risk & Early Warning Report", "desc": "Signals, threats, exposure, scenarios and mitigation.", "audience": "Risk, compliance, executive teams", "sections": ["Risk overview", "Signals & anomalies", "Risk matrix", "Scenarios", "Mitigation and monitoring"]},
}
REPORT_FOCUS_MODULES = {
    "executive": ["What changed since last briefing", "Top 3 implications", "Decisions required", "Owner and deadline", "Confidence and evidence"],
    "market": ["Market size and growth (licensed/verified data only)", "Demand and supply", "Price and channel signals", "Segment and geography", "Opportunity and outlook"],
    "brand": ["Brand visibility", "Sentiment and sentiment drivers", "Campaign and message resonance", "Reputation issues", "Response recommendations"],
    "competitive": ["Competitor profiles", "Share of voice", "Positioning and message themes", "Product/campaign activity", "Relative strengths and gaps"],
    "policy": ["Policy and legislative tracker", "Stakeholder mapping", "Public and media discourse", "Regulatory timeline", "Engagement and advocacy options"],
    "risk": ["Risk taxonomy", "Signal detection", "Likelihood-impact assessment", "Scenarios", "Mitigation", "Trigger thresholds and escalation"],
}
# Backwards-compatible names for your old imports
reportProducts = [{"type": k, "title": v["label"], "audience": v["audience"], "sections": v["sections"]} for k, v in REPORT_TYPES.items()]
reportFocusModules = REPORT_FOCUS_MODULES
