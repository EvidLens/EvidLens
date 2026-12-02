"""
EvidLens Price Oracle - Decision Log
Every recommendation EvidLens gives is logged: what price, what source, why.
Audit: "Why did you tell me to sell maize at 5200?" -> show this log.
"""
from datetime import datetime, timezone
from typing import Optional
import json

from sqlmodel import SQLModel, Field, Session, select

class DecisionLog(SQLModel, table=True):
    __tablename__ = "decisionlog"
    id: Optional[int] = Field(default=None, primary_key=True)
    tenant_id: str = Field(index=True)
    user_id: str = Field(index=True)
    product: str = Field(index=True)
    county: str = Field(index=True)
    question: str = Field(default="")
    recommendation: str = Field(default="")
    data_used: str = Field(default="")  # JSON string of prices, sources, confidence
    reasoning: str = Field(default="")
    outcome: str = Field(default="pending")  # pending / followed / ignored / profitable / loss
    outcome_note: str = Field(default="")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

def _to_json(data) -> str:
    if isinstance(data, str):
        return data[:2000]
    try:
        return json.dumps(data, default=str)[:2000]
    except Exception:
        return str(data)[:2000]

def log_decision(db: Session, tenant_id, user_id, product, county, question, recommendation, data_used="", reasoning=""):
    d = DecisionLog(
        tenant_id=str(tenant_id), user_id=str(user_id),
        product=str(product or ""), county=str(county or ""),
        question=str(question or ""), recommendation=str(recommendation or ""),
        data_used=_to_json(data_used), reasoning=str(reasoning or "")[:2000],
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return d

def log_decision_from_quote(db: Session, tenant_id, user_id, product, county, question, quote: dict, reasoning: str = "") -> DecisionLog:
    """Log directly from a service.get_price_quote() / get_price_decision() result."""
    rec = quote.get("recommendation") or quote.get("verdict") or quote.get("decision") or ""
    data = {
        "price": quote.get("price") or quote.get("median_price") or quote.get("current_price"),
        "range": quote.get("price_range") or quote.get("range"),
        "confidence": quote.get("confidence"),
        "source": quote.get("source") or quote.get("sources"),
        "n_prices": quote.get("n_prices") or quote.get("n"),
        "trend": quote.get("trend"),
        "forecast": quote.get("forecast"),
    }
    return log_decision(db, tenant_id, user_id, product, county, question, str(rec), data_used=data, reasoning=reasoning or str(quote.get("why", "")))

def list_decisions(db: Session, tenant_id, user_id: str | None = None, product: str | None = None, limit: int = 100):
    q = select(DecisionLog).where(DecisionLog.tenant_id == str(tenant_id))
    if user_id:
        q = q.where(DecisionLog.user_id == str(user_id))
    if product:
        q = q.where(DecisionLog.product == str(product))
    q = q.order_by(DecisionLog.created_at.desc()).limit(limit)
    return db.exec(q).all()

def get_decision(db: Session, decision_id: int, tenant_id: str | None = None) -> DecisionLog | None:
    d = db.get(DecisionLog, decision_id)
    if not d:
        return None
    if tenant_id and d.tenant_id != str(tenant_id):
        return None
    return d

def mark_outcome(db: Session, decision_id: int, outcome: str, note: str = "") -> DecisionLog | None:
    """outcome: followed / ignored / profitable / loss / pending"""
    d = db.get(DecisionLog, decision_id)
    if not d:
        return None
    if outcome not in ("pending", "followed", "ignored", "profitable", "loss"):
        raise ValueError("outcome must be pending / followed / ignored / profitable / loss")
    d.outcome = outcome
    d.outcome_note = note[:500]
    d.updated_at = datetime.now(timezone.utc)
    db.add(d)
    db.commit()
    db.refresh(d)
    return d

def decision_stats(db: Session, tenant_id: str) -> dict:
    """How good is EvidLens advice? % followed, % profitable."""
    rows = list_decisions(db, tenant_id, limit=500)
    if not rows:
        return {"total": 0, "followed_pct": 0, "profitable_pct": 0}
    total = len(rows)
    followed = sum(1 for r in rows if r.outcome in ("followed", "profitable", "loss"))
    profitable = sum(1 for r in rows if r.outcome == "profitable")
    loss = sum(1 for r in rows if r.outcome == "loss")
    return {
        "total": total,
        "followed": followed,
        "followed_pct": round(followed / total * 100, 1),
        "profitable": profitable,
        "profitable_pct": round(profitable / total * 100, 1) if total else 0,
        "loss": loss,
        "pending": sum(1 for r in rows if r.outcome == "pending"),
    }

def recent_by_product(db: Session, tenant_id: str, product: str, limit: int = 5) -> list[dict]:
    rows = list_decisions(db, tenant_id, product=product, limit=limit)
    return [{
        "id": r.id, "question": r.question, "recommendation": r.recommendation,
        "outcome": r.outcome, "created_at": r.created_at.isoformat() if r.created_at else "",
        "data_used": r.data_used,
    } for r in rows]
