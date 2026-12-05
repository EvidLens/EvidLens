# app/modules/demand_radar/service.py - FULL FINAL
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import uuid

from .models import DemandSignal, Opportunity, Account, Watchlist, AuditLog, BuyingStage, SignalType, Sector
from .schemas import DemandSignalCreate, WatchlistCreate
from .scoring import calculate_score, get_recommended_action, calculate_freshness_score
from .config import settings
from .audit import write_audit

def _to_enum(val, enum_cls, default):
    """Convert 'search' string -> SignalType.SEARCH, keep enum as-is."""
    if val is None:
        return default
    if isinstance(val, enum_cls):
        return val
    try:
        return enum_cls(str(val).lower())
    except Exception:
        return default

class DemandRadarService:
    def __init__(self, db: Session, tenant_id: str, user: dict = None):
        self.db = db
        self.tenant_id = tenant_id
        self.user = user or {}

    def create_signal(self, data: DemandSignalCreate, request=None) -> DemandSignal:
        d = data.model_dump()
        # FIX: Convert strings to enums before inserting into DB
        d["signal_type"] = _to_enum(d.get("signal_type"), SignalType, SignalType.SEARCH)
        d["sector"] = _to_enum(d.get("sector"), Sector, Sector.BOTH)
        d["buying_stage"] = _to_enum(d.get("buying_stage"), BuyingStage, BuyingStage.UNKNOWN)

        signal = DemandSignal(
            id=str(uuid.uuid4()),
            tenant_id=self.tenant_id,
            **d
        )
        self.db.add(signal)
        self.db.commit()
        self.db.refresh(signal)

        # Update account if present
        if signal.company:
            try:
                self._upsert_account(signal)
            except Exception:
                self.db.rollback()

        write_audit(
            self.db, self.tenant_id, self.user.get("id"),
            "create_signal", "signal", signal.id, {"title": signal.title},
            request
        )

        # Trigger async rebuild (or do it sync for now)
        try:
            self.rebuild_opportunities()
        except Exception:
            self.db.rollback()
        return signal

    def _upsert_account(self, signal: DemandSignal):
        account = self.db.query(Account).filter(
            Account.tenant_id == self.tenant_id,
            Account.name == signal.company
        ).first()

        if not account:
            account = Account(
                id=str(uuid.uuid4()),
                tenant_id=self.tenant_id,
                name=signal.company,
                intent_score=signal.intent_score,
                total_signals=1,
                last_signal_at=datetime.now(timezone.utc),
                buying_stage=signal.buying_stage or BuyingStage.UNKNOWN
            )
            self.db.add(account)
        else:
            account.total_signals += 1
            account.intent_score = max(account.intent_score, signal.intent_score)
            account.last_signal_at = datetime.now(timezone.utc)
            if signal.buying_stage and signal.buying_stage != BuyingStage.UNKNOWN:
                account.buying_stage = signal.buying_stage

        signal.account_id = account.id
        self.db.commit()

    def get_signals(self, q: str = "", signal_type: Optional[str] = None, sector: Optional[str] = None, limit: int = 50) -> List[DemandSignal]:
        """Was missing in your paste - now completed. Always filtered by tenant."""
        query = self.db.query(DemandSignal).filter(
            DemandSignal.tenant_id == self.tenant_id,
            DemandSignal.is_active == True
        )
        if q:
            query = query.filter(DemandSignal.title.ilike(f"%{q}%"))
        if signal_type:
            try:
                query = query.filter(DemandSignal.signal_type == _to_enum(signal_type, SignalType, SignalType.SEARCH))
            except Exception:
                pass
        if sector:
            try:
                query = query.filter(DemandSignal.sector == _to_enum(sector, Sector, Sector.BOTH))
            except Exception:
                pass
        return query.order_by(DemandSignal.created_at.desc()).limit(limit).all()

    def get_opportunities(self, limit: int = 20) -> List[Opportunity]:
        """Was missing in your paste - now completed."""
        return self.db.query(Opportunity).filter(
            Opportunity.tenant_id == self.tenant_id,
            Opportunity.is_active == True
        ).order_by(Opportunity.total_score.desc()).limit(limit).all()

    def get_dashboard(self) -> dict:
        """Was missing in your paste - now completed."""
        signals = self.get_signals(limit=100)
        opps = self.get_opportunities(limit=20)
        avg_intent = round(sum(s.intent_score for s in signals) / len(signals), 1) if signals else 0
        return {
            "signals_count": len(signals),
            "opportunities_count": len(opps),
            "avg_intent": avg_intent,
            "top_opportunities": [{"name": o.name, "total_score": o.total_score} for o in opps[:5]],
        }

    def create_watchlist(self, data: WatchlistCreate) -> Watchlist:
        """Was missing in your paste - now completed."""
        wl = Watchlist(
            id=str(uuid.uuid4()),
            tenant_id=self.tenant_id,
            created_by=self.user.get("id"),
            name=data.name,
            keywords=data.keywords or [],
            signal_types=data.signal_types or [],
            min_intent_score=data.min_intent_score,
            sector=_to_enum(data.sector, Sector, None) if data.sector else None,
            notify_email=data.notify_email,
            active=True,
        )
        self.db.add(wl)
        self.db.commit()
        self.db.refresh(wl)
        return wl

    def get_watchlists(self) -> List[Watchlist]:
        return self.db.query(Watchlist).filter(
            Watchlist.tenant_id == self.tenant_id,
            Watchlist.active == True
        ).all()

    def rebuild_opportunities(self):
        # Delete old opportunities for this tenant
        self.db.query(Opportunity).filter(Opportunity.tenant_id == self.tenant_id).delete()

        signals = self.db.query(DemandSignal).filter(
            DemandSignal.tenant_id == self.tenant_id,
            DemandSignal.is_active == True
        ).all()

        groups = defaultdict(list)
        for s in signals:
            key = s.tags[0] if s.tags else s.signal_type.value
            groups[key].append(s)

        for tag, group in groups.items():
            if not group:
                continue

            avg_intent = sum(s.intent_score for s in group) / len(group)
            avg_growth = sum(s.growth_rate for s in group) / len(group)
            total_volume = sum(s.volume for s in group)
            avg_comp = sum(s.competition_score for s in group) / len(group)
            avg_freshness = sum(calculate_freshness_score(s.created_at) for s in group) / len(group)

            # Use a representative signal for scoring
            temp = DemandSignal(
                volume=total_volume,
                growth_rate=avg_growth,
                intent_score=avg_intent,
                competition_score=avg_comp,
                created_at=datetime.now(timezone.utc)
            )
            scores = calculate_score(temp)
            scores["freshness_score"] = round(avg_freshness, 1)

            # Determine dominant buying stage
            stages = [s.buying_stage for s in group if s.buying_stage != BuyingStage.UNKNOWN]
            dominant_stage = max(set(stages), key=stages.count) if stages else BuyingStage.UNKNOWN

            opp = Opportunity(
                id=str(uuid.uuid4()),
                tenant_id=self.tenant_id,
                name=f"{str(tag).replace('-', ' ').title()} Opportunity",
                summary=f"Aggregated from {len(group)} signals",
                sector=group[0].sector,
                total_score=scores["total_score"],
                volume_score=scores["volume_score"],
                growth_score=scores["growth_score"],
                intent_score=scores["intent_score"],
                competition_score=scores["competition_score"],
                freshness_score=scores["freshness_score"],
                signals_count=len(group),
                top_signals=[s.title for s in sorted(group, key=lambda x: x.intent_score, reverse=True)[:5]],
                recommended_action=get_recommended_action(
                    scores["total_score"], avg_growth, avg_intent, dominant_stage.value
                ),
                buying_stage=dominant_stage,
                confidence=min(0.95, 0.5 + (len(group) * 0.05)),
                last_calculated_at=datetime.now(timezone.utc)
            )
            self.db.add(opp)

        self.db.commit()
