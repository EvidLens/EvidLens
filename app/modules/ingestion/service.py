# app/modules/ingestion/service.py
# NO feedparser - stdlib only, so Render can never fail on missing module
import httpx
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from sqlmodel import Session, select
from app.core.models import NewsArticle

RSS_FEEDS = [
    ("Business Daily", "https://www.businessdailyafrica.com/rss"),
    ("Nation", "https://nation.africa/rss"),
    ("Citizen Digital", "https://www.citizen.digital/feed/"),
    ("Capital FM", "https://www.capitalfm.co.ke/feed/"),
    ("KBC", "https://www.kbc.co.ke/feed/"),
    ("Kenyans.co.ke", "https://www.kenyans.co.ke/feed"),
]

def _parse_rss_xml(text: str):
    # Returns list of (title, summary, link, pub_dt)
    out = []
    try:
        root = ET.fromstring(text)
    except Exception:
        return out
    # RSS 2.0: channel/item | Atom: entry
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        summary = re.sub(r"<[^>]+>", "", item.findtext("description") or "")[:1000]
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        pub_dt = datetime.utcnow()
        # try parse RFC822 date, else now
        try:
            from email.utils import parsedate_to_datetime
            if pub_raw:
                pub_dt = parsedate_to_datetime(pub_raw)
                if pub_dt.tzinfo is not None:
                    pub_dt = pub_dt.replace(tzinfo=None)
        except Exception:
            pass
        if title:
            out.append((title, summary, link, pub_dt))
    for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
        ns = {"a": "http://www.w3.org/2005/Atom"}
        title_el = entry.find("a:title", ns)
        sum_el = entry.find("a:summary", ns)
        link_el = entry.find("a:link", ns)
        upd_el = entry.find("a:updated", ns)
        title = (title_el.text or "").strip() if title_el is not None else ""
        summary = re.sub(r"<[^>]+>", "", (sum_el.text or "") if sum_el is not None else "")[:1000]
        link = link_el.get("href", "") if link_el is not None else ""
        pub_dt = datetime.utcnow()
        try:
            if upd_el is not None and upd_el.text:
                pub_dt = datetime.fromisoformat(upd_el.text.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            pass
        if title:
            out.append((title, summary, link, pub_dt))
    return out

def fetch_news(session: Session):
    inserted = 0
    for source, url in RSS_FEEDS:
        try:
            r = httpx.get(url, timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200:
                continue
            for title, summary, link, pub_dt in _parse_rss_xml(r.text)[:30]:
                exists = session.exec(select(NewsArticle).where(NewsArticle.title == title)).first()
                if exists:
                    continue
                text = (title + " " + summary).lower()
                county = "Kenya"
                for c in ["mombasa","kisumu","nakuru","eldoret","nyeri","kiambu","nairobi","meru","embu","kakamega","kisii","migori","machakos","kilifi","garissa","isiolo","narok","kajiado","kericho","bomet","bungoma","busia","siaya","homa bay","nyamira","kitui","makueni","nyandarua","kirinyaga","muranga","turkana","west pokot","samburu","trans nzoia","uasin gishu","elgeyo marakwet","nandi","baringo","laikipia","kwale","tana river","lamu","taita taveta","wajir","mandera","marsabit","tharaka nithi"]:
                    if c in text:
                        county = c.title()
                        break
                n = NewsArticle(title=title, summary=summary, source=source, url=link, county=county, published_at=pub_dt)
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
    try:
        r = httpx.get("https://www.centralbank.go.ke/forex/", timeout=20)
        m = re.search(r"USD[^0-9]{0,20}([\d,\.]+)", r.text)
        usd = float(m.group(1).replace(",", "")) if m else None
        return {"source": "CBK https://www.centralbank.go.ke/forex/", "usd_kes": usd, "fetched_at": datetime.utcnow().isoformat()}
    except Exception as e:
        return {"source": "CBK", "usd_kes": None, "error": str(e)}

def fetch_kamis_prices(session: Session):
    try:
        r = httpx.get("https://kilimo.go.ke/", timeout=20)
        return {"source": "KAMIS / Kilimo", "status": "checked", "fetched_at": datetime.utcnow().isoformat(), "note": "Add your KAMIS scraper here or upload CSV via /ingestion/upload-prices"}
    except Exception as e:
        return {"source": "KAMIS", "error": str(e)}
