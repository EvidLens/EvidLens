# app/modules/report_builder/demo.py
# ALL figures illustrative - replace with verified data before publication
coffeeWeeklyDemo = {
    "reportId": "EL-COF-KE-2026-048", "reportType": "market", "title": "Coffee Industry",
    "subtitle": "Weekly Intelligence & Market Outlook", "geography": "Kenya | Global Market Context",
    "period": "23-29 November 2026", "generatedAt": "29 November 2026, 09:00 EAT",
    "cutoff": "29 November 2026, 08:30 EAT", "language": "English", "status": "Illustrative demo",
    "executiveSummary": "This demonstration illustrates how EvidLens can move beyond mention summaries to identify shifts, implications and decisions. Replace this text with a grounded synthesis of the actual dataset.",
    "assessment": "Illustrative assessment: monitor pricing, export performance, consumer preferences and access to international markets.",
    "metrics": [
        {"label": "Total mentions", "value": "1,284", "delta": "+18.6%", "trend": "up", "note": "vs. previous period"},
        {"label": "Net sentiment", "value": "+32", "delta": "+5 pts", "trend": "up", "note": "sentiment index"},
        {"label": "Source categories", "value": "6", "delta": "configured", "trend": "neutral", "note": "sources used varies by report"},
        {"label": "Emerging topics", "value": "8", "delta": "3 accelerating", "trend": "up", "note": "illustrative"},
    ],
    "sentiment": [{"name": "Positive", "value": 48}, {"name": "Neutral", "value": 35}, {"name": "Negative", "value": 17}],
    "shareOfVoice": [{"name": "Brand A", "value": 42}, {"name": "Brand B", "value": 28}, {"name": "Brand C", "value": 18}, {"name": "Others", "value": 12}],
    "topics": [
        {"topic": "Pricing and affordability", "mentions": 320, "change": "+21%", "sentiment": "Mixed", "signal": "Growing"},
        {"topic": "Export market access", "mentions": 244, "change": "+16%", "sentiment": "Neutral", "signal": "Growing"},
        {"topic": "Consumer preferences", "mentions": 188, "change": "+9%", "sentiment": "Positive", "signal": "Stable"},
        {"topic": "Supply and production", "mentions": 165, "change": "+4%", "sentiment": "Mixed", "signal": "Stable"},
    ],
    "findings": [
        {"title": "Pricing and affordability", "text": "Describe evidence, sources and trend. Explain why it matters.", "impact": "Commercial", "confidence": "Medium"},
        {"title": "Export access and market dynamics", "text": "Summarise verified signals, contextualise, identify uncertainty.", "impact": "Strategic", "confidence": "Medium"},
        {"title": "Consumer preference shifts", "text": "Capture validated signals. Do not treat online activity as survey data.", "impact": "Customer", "confidence": "Low"},
    ],
    "risks": [
        {"name": "Negative coverage or reputational issue", "likelihood": "High", "impact": "High", "priority": "Critical", "rationale": "Example only; assign after evidence review."},
        {"name": "Supply or export disruption", "likelihood": "Medium", "impact": "High", "priority": "High", "rationale": "Example only; assign after evidence review."},
        {"name": "Consumer complaints", "likelihood": "High", "impact": "Medium", "priority": "High", "rationale": "Example only; assign after evidence review."},
    ],
    "recommendations": [
        {"action": "Validate highest-volume topic against source-level evidence.", "owner": "Research / Insights", "priority": "High", "horizon": "0-7 days"},
        {"action": "Review competitor activity and benchmark vs previous period.", "owner": "Strategy / Marketing", "priority": "Medium", "horizon": "2-4 weeks"},
        {"action": "Track leading indicators and escalate material changes.", "owner": "Intelligence lead", "priority": "Medium", "horizon": "Ongoing"},
    ],
    "outlook": ["Monitor volume and sentiment next period.", "Confirm whether emerging signals persist across sources.", "Review external indicators before causal conclusions."],
    "sources": ["Google News / RSS", "NewsAPI", "Reddit", "YouTube", "Client-submitted reports"],
    "methodology": "Collection from configured sources; timestamping; language identification; deduplication; entity/topic tagging; sentiment classification; aggregation and review.",
    "quality": ["Source links and timestamps recorded where available.", "Duplicates assessed.", "Classification reviewed against sample.", "Gaps and restrictions disclosed."],
    "limitations": "Online sources are not representative of wider population. Demonstration data is not verified.",
    "evidence": [{"date": "29 Nov 2026", "source": "Example source", "platform": "News", "title": "Replace with verified headline", "url": "https://example.com", "verification": "Demo"}],
}
