from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import uuid

from .models import DemandSignal, Opportunity, Account, Watchlist, AuditLog, BuyingStage
from .schemas import DemandSignalCreate, WatchlistCreate
from .scoring import calculate_score, get_recommended_action, calculate_freshness_score
from .config import settings
from .audit import write_audit

class DemandRadarService:
    def __init__(self, db: Session, tenant_id: str, user: dict = None):
        self.db = db
        self.tenant_id = tenant_id
        self.user = user or {}

    def create_signal(self, data: DemandSignalCreate, request=None) -> DemandSignal:
        signal = DemandSignal(
            id=str(uuid.uuid4()),
            tenant_id=self.tenant_id,
            **data.model_dump()
        )
        self.db.add(signal)
        self.db.commit()
        self.db.refresh(signal)

        # Update account if present
        if signal.company:
            self._upsert_account(signal)

        write_audit(
            self.db, self.tenant_id, self.user.get("id"),
            "create_signal", "signal", signal.id, {"title": signal.title},
            request
        )

        # Trigger async rebuild (or do it sync for now)
        self.rebuild_opportunities()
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
                name=f"{tag.replace('-', ' ').title()} Opportunity",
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

    # ... (get_signals, get_opportunities, get_dashboard, watchlist methods stay similar
    # but always filter by self.tenant_id)
