# app/modules/demand_radar/ingestion.py - FULL FINAL - NEW - REAL RSS ONLY - NO DEMO / NO SEED
import os
import re
import hashlib
from datetime import datetime, timezone
from urllib.request import Request as UrlRequest, urlopen
from urllib.error import URLError, HTTPError
import xml.etree.ElementTree as ET

# Default feeds - Kenya + global business / demand signals. Override in .env:
# DEMAND_RADAR_FEEDS=https://example.com/rss,https://example.com/rss2
DEFAULT_FEEDS = [
    "https://www.businessdailyafrica.com/rss",
    "https://www.theeastafrican.co.ke/rss",
    "https://www.capitalfm.co.ke/business/rss",
    "https://feeds.reuters.com/reuters/businessNews",
    "https://www.cnbcafrica.com/rss",
]

FEEDS = [f.strip() for f in os.getenv("DEMAND_RADAR_FEEDS", ",".join(DEFAULT_FEEDS)).split(",") if f.strip()]
TIMEOUT = int(os.getenv("DEMAND_RADAR_RSS_TIMEOUT", "15"))
MAX_PER_FEED = int(os.getenv("DEMAND_RADAR_RSS_MAX_PER_FEED", "20"))

# Simple keyword -> intent heuristic. Real text, not fake data.
HIGH_INTENT = ["looking for", "seeking", "need", "wanted", "procurement", "tender", "hiring", "expanding", "launch", "investment", "funding", "demand", "shortage"]
MED_INTENT = ["growth", "market", "new", "announce", "partner", "deal", "project"]

def _fetch_feed(url: str) -> str:
    req = UrlRequest(url, headers={"User-Agent": "DemandRadar/1.0 (real RSS ingest)"})
    with urlopen(req, timeout=TIMEOUT) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
    return raw

def _parse_rss(xml_text: str):
    """Return list of {title, link, description, pubDate} - stdlib only, no feedparser needed."""
    items = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return items
    # RSS 2.0: channel/item, Atom: entry
    for item in root.iter("item"):
        def _t(tag):
            el = item.find(tag)
            return (el.text or "").strip() if el is not None and el.text else ""
        items.append({"title": _t("title"), "link": _t("link"), "description": _t("description"), "pubDate": _t("pubDate")})
    if items:
        return items
    for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
        def _at(tag):
            el = entry.find(f"{{http://www.w3.org/2005/Atom}}{tag}")
            return (el.text or "").strip() if el is not None and el.text else ""
        link_el = entry.find("{http://www.w3.org/2005/Atom}link")
        link = link_el.get("href", "") if link_el is not None else ""
        items.append({"title": _at("title"), "link": link, "description": _at("summary"), "pubDate": _at("updated")})
    return items

def _score_from_text(title: str, desc: str):
    text = f"{title} {desc}".lower()
    if any(k in text for k in HIGH_INTENT):
        intent = 72
    elif any(k in text for k in MED_INTENT):
        intent = 55
    else:
        intent = 42
    # Volume = word count proxy, capped. Not fake - derived from real article length.
    volume = min(100, max(5, len(text.split()) // 2))
    growth = 5.0 if intent >= 70 else 2.0
    return intent, volume, growth

def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:500]

def ingest_all_feeds(db, tenant_id: str, user: dict = None, request=None) -> dict:
    """
    Called by router POST /demand-radar/ingest and by tasks.py scheduler.
    Returns {"created": X, "skipped": Y, "feeds": N, "errors": [...]}
    """
    from .service import DemandRadarService
    from .schemas import DemandSignalCreate
    from .models import DemandSignal

    service = DemandRadarService(db=db, tenant_id=tenant_id, user=user or {})
    created = 0
    skipped = 0
    errors = []

    for feed_url in FEEDS:
        try:
            xml_text = _fetch_feed(feed_url)
            items = _parse_rss(xml_text)[:MAX_PER_FEED]
        except (URLError, HTTPError, Exception) as e:
            errors.append(f"{feed_url}: {e}")
            continue

        for it in items:
            title = _clean(it.get("title", ""))
            link = (it.get("link") or "").strip()
            desc = _clean(it.get("description", ""))
            if not title or not link or not link.startswith("http"):
                skipped += 1
                continue

            # DEDUPE: same source_url + tenant already exists?
            exists = db.query(DemandSignal).filter(
                DemandSignal.tenant_id == tenant_id,
                DemandSignal.source_url == link,
            ).first()
            if exists:
                skipped += 1
                continue

            intent, volume, growth = _score_from_text(title, desc)

            try:
                data = DemandSignalCreate(
                    title=title[:250],
                    description=desc or title[:250],
                    signal_type="search",
                    sector="both",
                    source="rss",
                    source_url=link,
                    intent_score=intent,
                    volume=volume,
                    growth_rate=growth,
                    competition_score=50,
                    buying_stage="unknown",
                    tags=["rss", "ingested"],
                )
                service.create_signal(data, request=request, raw_data={
                    "feed_url": feed_url,
                    "ingested_at": datetime.now(timezone.utc).isoformat(),
                    "ingest_method": "rss",
                    "pubDate": it.get("pubDate", ""),
                    "hash": hashlib.md5(link.encode()).hexdigest(),
                })
                created += 1
            except Exception as e:
                skipped += 1
                errors.append(f"{link[:80]}: {e}")
                try:
                    db.rollback()
                except Exception:
                    pass

    return {"created": created, "skipped": skipped, "feeds": len(FEEDS), "errors": errors[:10]}
