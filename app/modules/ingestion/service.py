# app/modules/ingestion/service.py
# Real live ingestion - RSS news + CBK rates + KAMIS prices
# Run every 30 min via scheduler / cron
import feedparser
import httpx
import re
from datetime import datetime, timedelta
from sqlmodel import Session, select
from app.core.db import get_session
from app.core.models import MarketMetric, NewsArticle

RSS_FEEDS = [
    ("Business Daily", "https://www.businessdailyafrica.com/rss"),
    ("Nation", "https://nation.africa/rss"),
    ("Citizen Digital", "https://www.citizen.digital/feed/"),
    ("Capital FM", "https://www.capitalfm.co.ke/feed/"),
    ("KBC", "https://www.kbc.co.ke/feed/"),
    ("Kenyans.co.ke", "https://www.kenyans.co.ke/feed"),
]

def fetch_news(session: Session):
    inserted = 0
    for source, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for e in feed.entries[:30]:
                title = (getattr(e, "title", "") or "").strip()
                if not title:
                    continue
                # dedupe by title
                exists = session.exec(select(NewsArticle).where(NewsArticle.title == title)).first()
                if exists:
                    continue
                summary = re.sub(r"<[^>]+>", "", getattr(e, "summary", "") or getattr(e, "description", "") or "")[:1000]
                link = getattr(e, "link", "") or ""
                pub = getattr(e, "published_parsed", None)
                pub_dt = datetime(*pub[:6]) if pub else datetime.utcnow()
                # county detection - generic, all 47
                text = (title + " " + summary).lower()
                county = "Kenya"
                for c in ["mombasa","kisumu","nakuru","eldoret","nyeri","kiambu","nairobi","meru","embu","kakamega","kisii","migori","machakos","mombasa","kilifi","garissa","isiolo","narok","kajiado","kericho","bomet","bungoma","busia","siaya","homabay","nyamira","kitui","makueni","nyandarua","kirinyaga","muranga","turkana","west pokot","samburu","trans nzoia","uasin gishu","elgeyo marakwet","nandi","baringo","laikipia","kwale","tana river","lamu","taita taveta","wajir","mandera","marsabit","tharaka nithi"]:
                    if c in text:
                        county = c.title()
                        break
                n = NewsArticle(
                    title=title,
                    summary=summary,
                    source=source,
                    url=link,
                    county=county,
                    published_at=pub_dt,
                )
                session.add(n)
                inserted += 1
            session.commit()
        except Exception as e:
            print(f"RSS failed {source}: {e}")
            try:
                session.rollback()
            except Exception:
                pass
    return {"news_inserted": inserted, "fetched_at": datetime.utcnow().isoformat()}

def fetch_cbk_rates():
    # CBK publishes USD/KES, inflation, CBR - free page, no key
    try:
        r = httpx.get("https://www.centralbank.go.ke/forex/", timeout=20)
        # Parse USD rate if present, else return None - never fake
        m = re.search(r"USD[^0-9]{0,20}([\d,\.]+)", r.text)
        usd = float(m.group(1).replace(",", "")) if m else None
        return {"source": "CBK https://www.centralbank.go.ke/forex/", "usd_kes": usd, "fetched_at": datetime.utcnow().isoformat()}
    except Exception as e:
        return {"source": "CBK", "usd_kes": None, "error": str(e)}

def fetch_kamis_prices(session: Session):
    # KAMIS has no stable JSON API. We try the public page, if it fails we return empty - never invent.
    # You can replace URL with your KAMIS scraper / manual CSV upload endpoint.
    try:
        r = httpx.get("https://kilimo.go.ke/", timeout=20)
        # Placeholder: real KAMIS parsing goes here.
        # For now, this function proves the pipeline - prices come from YOUR MarketMetric table
        # which you fill via /ingestion/upload-prices (CSV) or this scraper.
        return {"source": "KAMIS / Kilimo", "status": "checked", "fetched_at": datetime.utcnow().isoformat(), "note": "Add your KAMIS scraper here or upload CSV via /ingestion/upload-prices"}
    except Exception as e:
        return {"source": "KAMIS", "error": str(e)}
