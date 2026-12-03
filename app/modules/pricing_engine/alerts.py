"""
EvidLens Price Oracle - Alerts
User: "Alert me when maize in Nyeri drops below 5000"
Check rules -> trigger -> notify (SMS / WhatsApp / in-app).
Never spam: one trigger per rule per day, cooldown 24h.
"""
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from statistics import median
from typing import Optional

from .models import AlertRule, Commodity, Market, PricePoint
from .units import norm_product, norm_county, price_per_kg

# FIX: Do NOT import from .service at top level - circular import
# service.py imports alerts.py, so alerts importing service = crash
# Lazy loader instead - imports only when called
def get_latest_prices(db, commodity_code=None, market_code=None, county=None, days_back=10, **kwargs):
    """Lazy loader - avoids circular import with service.py"""
    try:
        from .live import get_live_prices as _fn
        return _fn(db, commodity_code=commodity_code, market_code=market_code, county=county, days_back=days_back, **kwargs)
    except Exception:
        pass
    try:
        from .service import get_latest_prices as _fn2
        return _fn2(db, commodity_code=commodity_code, market_code=market_code, county=county, days_back=days_back, **kwargs)
    except Exception:
        return []

try:
    from .audit import log_action
except Exception:
    def log_action(*a, **k):
        pass

def _current_price(db: Session, product: str, county: str) -> tuple[float | None, float | None, str]:
    """Returns (price_per_unit, price_per_kg, unit) for latest median."""
    rows = get_latest_prices(db, product, county=county, days_back=3)
    if not rows:
        rows = get_latest_prices(db, product, days_back=7)
    if not rows:
        return None, None, "bag"
    ppks = [r.price_per_kg or price_per_kg(r.price, r.unit_qty_kg) for r in rows]
    ppks = [v for v in ppks if v and v > 0]
    if not ppks:
        return None, None, "bag"
    med_ppk = median(ppks)
    # Convert to standard unit for display (e.g. 90kg bag)
    from .units import detect_unit
    _, kg = detect_unit(product, rows[0].unit)
    return round(med_ppk * (kg or 1.0), 2), round(med_ppk, 2), rows[0].unit or "bag"

def check_user_alerts(db: Session, user_id: int) -> list[dict]:
    rules = (
        db.query(AlertRule)
        .filter(AlertRule.user_id == user_id, AlertRule.is_active == True)
        .all()
    )
    # Also support .active field if model uses it
    if not rules:
        try:
            rules = db.query(AlertRule).filter(
                AlertRule.user_id == user_id, AlertRule.active == True
            ).all()
        except Exception:
            rules = []
    triggered = []

    for rule in rules:
        # Cooldown: don't re-trigger same rule within 24h
        last = getattr(rule, "last_triggered", None)
        if last and (datetime.utcnow() - last).total_seconds() < 24 * 3600:
            continue
        product = getattr(rule, "product", None) or ""
        if not product and getattr(rule, "commodity_id", None):
            commodity = db.query(Commodity).get(rule.commodity_id)
            product = commodity.code if commodity else ""
        if not product:
            continue
        county = getattr(rule, "county", "") or ""
        current, current_ppk, unit = _current_price(db, product, county)
        if current is None:
            continue
        # Rule threshold is in per-unit price (bag) - compare like-for-like
        # If threshold looks like per-kg (<200), compare per-kg instead
        compare_val = current_ppk if rule.threshold and rule.threshold < 200 else current
        should_trigger = False
        cond = str(rule.condition or "").lower()
        if cond == "above" and compare_val > rule.threshold:
            should_trigger = True
        elif cond == "below" and compare_val < rule.threshold:
            should_trigger = True
        elif cond in ("rise", "drop", "change"):
            # Change alerts need prior price - handled by check_all_alerts()
            continue
        if should_trigger:
            triggered.append({
                "rule_id": rule.id,
                "commodity": norm_product(product),
                "product": norm_product(product),
                "county": norm_county(county) if county else "",
                "current_price": current,
                "current_price_per_kg": current_ppk,
                "threshold": rule.threshold,
                "condition": cond,
                "unit": unit,
                "message": _alert_message(product, county, current, rule.threshold, cond, unit),
            })
            rule.last_triggered = datetime.utcnow()
            db.add(rule)
            try:
                log_action(db, user_id=user_id, action="alert_triggered",
                           entity="AlertRule", entity_id=rule.id,
                           details=f"{product} {cond} {rule.threshold} in {county}")
            except Exception:
                pass
    if triggered:
        db.commit()
    return triggered

def _alert_message(product: str, county: str, current: float, threshold: float, cond: str, unit: str) -> str:
    arrow = "dropped below" if cond == "below" else "rose above"
    return f"{product.title()} in {county or 'Kenya'} has {arrow} KES {threshold:,.0f}/{unit} - now KES {current:,.0f}/{unit}. Check EvidLens Oracle before buying."

def create_alert(db: Session, user_id: int, product: str, county: str,
                 condition: str, threshold: float, tenant_id: str = "public") -> AlertRule:
    """Create alert. condition: above / below. threshold: price per standard unit."""
    cond = condition.lower()
    if cond not in ("above", "below"):
        raise ValueError("condition must be 'above' or 'below'")
    rule = AlertRule(
        user_id=user_id, tenant_id=tenant_id,
        product=norm_product(product), county=norm_county(county),
        condition=cond, threshold=float(threshold),
        is_active=True,
    )
    # Support models that use .active instead of .is_active
    if not hasattr(rule, "is_active"):
        rule.active = True
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule

def list_alerts(db: Session, user_id: int) -> list[dict]:
    rules = db.query(AlertRule).filter(AlertRule.user_id == user_id).all()
    out = []
    for r in rules:
        current, ppk, unit = _current_price(db, r.product or "", r.county or "")
        out.append({
            "id": r.id, "product": r.product, "county": r.county,
            "condition": r.condition, "threshold": r.threshold,
            "is_active": getattr(r, "is_active", getattr(r, "active", True)),
            "current_price": current, "last_triggered": r.last_triggered.isoformat() if getattr(r, "last_triggered", None) else None,
        })
    return out

def delete_alert(db: Session, user_id: int, alert_id: int) -> bool:
    r = db.query(AlertRule).filter(AlertRule.id == alert_id, AlertRule.user_id == user_id).first()
    if not r:
        return False
    db.delete(r)
    db.commit()
    return True

def check_all_alerts(db: Session) -> list[dict]:
    """Background job: check every active rule, return all triggered."""
    try:
        user_ids = [r[0] for r in db.query(AlertRule.user_id).distinct().all()]
    except Exception:
        return []
    all_triggered = []
    for uid in user_ids:
        try:
            all_triggered.extend(check_user_alerts(db, uid))
        except Exception:
            continue
    return all_triggered
