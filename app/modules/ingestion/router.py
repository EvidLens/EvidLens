# app/modules/ingestion/router.py
from fastapi import APIRouter, Depends, UploadFile, File
from sqlmodel import Session
from app.core.db import get_session
from app.core.models import MarketMetric
from datetime import datetime
import csv, io
from .service import fetch_news, fetch_cbk_rates, fetch_kamis_prices

router = APIRouter(prefix="/ingestion", tags=["Ingestion - Real Live Data"])

@router.post("/refresh")
def refresh(session: Session = Depends(get_session)):
    news = fetch_news(session)
    cbk = fetch_cbk_rates()
    kamis = fetch_kamis_prices(session)
    return {"status": "ok", "news": news, "cbk": cbk, "kamis": kamis}

@router.post("/upload-prices")
async def upload_prices(file: UploadFile = File(...), session: Session = Depends(get_session)):
    # CSV: product,county,avg_price_kes,demand_score,sector
    # This is how salon / mitumba / car wash become REAL - you or your team upload real market prices
    content = await file.read()
    rows = list(csv.DictReader(io.StringIO(content.decode("utf-8"))))
    inserted = 0
    for r in rows:
        try:
            m = MarketMetric(
                product=(r.get("product") or "").strip().lower(),
                county=(r.get("county") or "Kenya").strip(),
                sector=(r.get("sector") or "Agriculture").strip(),
                avg_price_kes=float(r.get("avg_price_kes") or 0),
                demand_score=float(r.get("demand_score") or 0),
                created_at=datetime.utcnow(),
            )
            session.add(m)
            inserted += 1
        except Exception:
            continue
    session.commit()
    return {"inserted": inserted, "source": "CSV upload - real market survey", "fetched_at": datetime.utcnow().isoformat()}
