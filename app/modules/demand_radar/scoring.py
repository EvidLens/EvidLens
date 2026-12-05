from datetime import datetime, timezone
from typing import Dict, Any
from .models import DemandSignal
from .config import settings

def calculate_freshness_score(created_at: datetime, half_life_days: int = None) -> float:
    if not created_at:
        return 50.0
    half_life = half_life_days or settings.signal_half_life_days
    age_days = (datetime.now(timezone.utc) - created_at).total_seconds() / 86400
    # Exponential decay
    score = 100 * (0.5 ** (age_days / half_life))
    return round(max(5.0, score), 1)

def calculate_score(signal: DemandSignal) -> Dict[str, Any]:
    volume_score = min(signal.volume / 1000 * 100, 100) * settings.weight_volume
    growth_score = min(max(signal.growth_rate, 0) / 2, 100) * settings.weight_growth
    intent_score = signal.intent_score * settings.weight_intent
    competition_penalty = signal.competition_score * settings.weight_competition

    freshness = calculate_freshness_score(signal.created_at)

    raw_total = volume_score + growth_score + intent_score - competition_penalty
    # Apply freshness
    total = raw_total * (freshness / 100)
    total = max(0, min(100, total))

    return {
        "total_score": round(total, 1),
        "volume_score": round(volume_score, 1),
        "growth_score": round(growth_score, 1),
        "intent_score": round(intent_score, 1),
        "competition_score": round(competition_penalty, 1),
        "freshness_score": freshness,
        "explanation": {
            "volume_contribution": round(volume_score, 1),
            "growth_contribution": round(growth_score, 1),
            "intent_contribution": round(intent_score, 1),
            "competition_penalty": round(competition_penalty, 1),
            "freshness_multiplier": round(freshness / 100, 2),
        }
    }

def get_recommended_action(score: float, growth: float, intent: float, stage: str) -> str:
    if score >= 80 and intent >= 85:
        return "Immediate Action – High-intent opportunity"
    if score >= 70 and growth > 40:
        return "High Priority – Fast-growing demand"
    if stage in ["decision", "purchase"]:
        return "Sales Ready – Engage accounts now"
    if score >= 55 and intent > 70:
        return "Strong Opportunity – Validate with team"
    if growth > 60:
        return "Emerging Trend – Monitor & prepare"
    return "Watch – Collect more evidence"
