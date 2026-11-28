from fastapi import APIRouter, Depends, HTTPException, Query, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from sqlmodel import Session, select, desc
from pydantic import BaseModel
from typing import Optional
import logging
import re
import html
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from .models import ConsumerFeedback, Sentiment, Source
from app.core.models import User
from app.core.db import get_session as get_db
from app.core.guards import require_module, consume_credits, get_current_user

router = APIRouter(prefix="/voice", tags=["Consumer Voice"])
templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger("evidlens.voice")

# --- RULE-BASED SENTIMENT: English + Swahili / Sheng. No transformers, no VADER ---
POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "love", "loved", "best", "happy",
    "affordable", "cheap", "fair", "fresh", "quality", "poa", "safi", "sawa",
    "nice", "beautiful", "profit", "profitable", "growth", "growing", "win",
    "wins", "success", "booming", "increase", "increased", "better",
    "improved", "improving", "delicious", "tasty", "sweet", "strong", "support",
    "recommended", "recommend", "enjoy", "enjoyed", "perfect",
}
NEGATIVE_WORDS = {
    "bad", "poor", "terrible", "awful", "hate", "hated", "worst", "sad",
    "expensive", "costly", "mbaya", "baya", "mbovu", "kali", "hard",
    "difficult", "loss", "losses", "decline", "declined", "fall", "falling",
    "down", "drop", "dropped", "crisis", "shortage", "scam", "fake",
    "rotten", "stale", "spoilt", "spoiled", "complaint", "complain",
    "angry", "frustrated", "disappointed", "overpriced",
    "low", "weak", "failed", "fail", "problem", "problems", "issue", "issues",
}

def classify_lexicon(text: str):
    t = (text or "").lower()
    words = re.findall(r"[a-z]+", t)
    pos = sum(1 for w in words if w in POSITIVE_WORDS)
    neg = sum(1 for w in words if w in NEGATIVE_WORDS)
    if "not good" in t or "not poa" in t or "not safi" in t or "si poa" in t:
        pos, neg = neg, pos + 1
    if pos > neg:
        return "POSITIVE", 0.6
    if neg > pos:
        return "NEGATIVE", -0.6
    return "NEUTRAL", 0.0

def clean_text(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", "", s)
    return s.strip()

def _enum_val(v):
    # Sentiment / Source enums -> "positive" / "google", plain strings pass through
    if v is None:
        return ""
    return getattr(v, "value", v)

# --- GOOGLE NEWS RSS: free, legal, real headlines + real links + real dates ---
# NOTE: NOT saved to DB - kept in-memory only, so source_url unique constraint never breaks
def fetch_google_news(query: str, limit: int = 15):
    out = []
    try:
        q = urllib.parse.quote(f"{query} Kenya")
        url = f"https://news.google.com/rss/search?q={q}&hl=en-KE&gl=KE&ceid=KE:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 EvidLens"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = r.read()
        root = ET.fromstring(data)
        for item in root.findall(".//item")[:limit]:
            title = clean_text(item.findtext("title", ""))
            link = (item.findtext("link", "") or "").strip()
            pub = (item.findtext("pubDate", "") or "").strip()
            source = ""
            src_el = item.find("source")
            if src_el is not None and src_el.text:
                source = clean_text(src_el.text)
            if not title or not link:
                continue
            try:
                dt = datetime.strptime(pub, "%a, %d %b %Y %H:%M:%S %Z")
            except Exception:
                dt = datetime.now(timezone.utc)
            sentiment, score = classify_lexicon(title)
            out.append({
                "id": None, "text": title, "content": title, "feedback": title,
                "sentiment": sentiment, "sentiment_label": sentiment,
                "author": source or "Google News", "source": "google", "platform": "Google News",
                "sector": "", "county": "", "product_or_topic": query,
                "created_at": dt, "score": score, "sentiment_score": score,
                "url": link, "link": link, "source_url": link,
            })
    except Exception as e:
        logger.warning(f"Google News RSS failed for '{query}': {e}")
    return out

def _is_seed_row(f) -> bool:
    author = str(getattr(f, "author", "") or "").strip().lower()
    text = str(getattr(f, "content", "") or "").strip().lower()
    seed_texts = {
        "new supermarket opening in nyeri town",
        "milk prices up in nairobi",
        "maize prices in nyeri are fair this week",
    }
    return author in ["kenya consumer", "consumer", "@kenya consumer"] or text in seed_texts

def _normalize_feedback(f):
    text = getattr(f, "content", "") or ""
    stored_raw = getattr(f, "sentiment", None)
    stored = _enum_val(stored_raw).upper() if stored_raw else ""
    author = getattr(f, "author", None) or "Community Post"
    is_seed = _is_seed_row(f)
    if stored in ("POSITIVE", "NEGATIVE", "NEUTRAL") and not is_seed:
        sentiment = stored
        score = getattr(f, "sentiment_score", None)
    else:
        sentiment, score = classify_lexicon(text)
    if is_seed:
        author = "Community Post"
    src = _enum_val(getattr(f, "source", None)) or "manual"
    # Display label: google -> Google News, manual -> Market Report
    platform = "Google News" if src == "google" else ("Market Report" if src in ("manual", "market_report") else src)
    return {
        "id": getattr(f, "id", None),
        "text": text, "content": text, "feedback": text,
        "sentiment": sentiment, "sentiment_label": sentiment,
        "author": author,
        "source": src, "platform": platform,
        "sector": getattr(f, "sector", "") or "",
        "county": getattr(f, "county", "") or "",
        "product_or_topic": getattr(f, "product_or_topic", "") or "",
        "created_at": getattr(f, "created_at", None),
        "score": score, "sentiment_score": score,
        "url": getattr(f, "source_url", "") or "", "link": getattr(f, "source_url", "") or "",
        "source_url": getattr(f, "source_url", "") or "",
    }

def get_combined_feedback(db: Session, sector: Optional[str], county: Optional[str], topic: str):
    feedback = []
    try:
        stmt = select(ConsumerFeedback).order_by(desc(ConsumerFeedback.created_at)).limit(100)
        if sector:
            stmt = stmt.where(ConsumerFeedback.sector == sector)
        if county:
            stmt = stmt.where(ConsumerFeedback.county == county)
        rows = db.exec(stmt).all()
        for r in rows:
            if _is_seed_row(r):
                continue
            feedback.append(_normalize_feedback(r))
    except Exception as e:
        logger.exception(f"voice DB fetch failed: {e}")
        try:
            db.rollback()
        except Exception:
            pass
    q = (topic or sector or "Research").strip() or "Research"
    news = fetch_google_news(q, limit=15)
    seen = {(x["text"] or "").lower().strip()[:120] for x in feedback}
    for n in news:
        k = (n["text"] or "").lower().strip()[:120]
        if k and k not in seen:
            seen.add(k)
            feedback.append(n)
    feedback.sort(key=lambda x: x.get("created_at") or datetime.min, reverse=True)
    return feedback[:30]

class SentimentRequest(BaseModel):
    sector: str = ""
    county: Optional[str] = None
    product_or_topic: Optional[str] = None
    product: Optional[str] = None
    text: Optional[str] = None
    model_config = {"extra": "allow"}

class SentimentResponse(BaseModel):
    sector: str = ""
    county: Optional[str] = None
    product_or_topic: Optional[str] = None
    sentiment: Optional[str] = None
    score: Optional[float] = None
    avg_sentiment_score: Optional[float] = None
    positive: Optional[int] = None
    negative: Optional[int] = None
    neutral: Optional[int] = None
    total: Optional[int] = None
    total_mentions: Optional[int] = None
    summary: Optional[dict] = None
    model_config = {"extra": "allow"}

@router.get("/", response_class=HTMLResponse)
async def voice_page(request: Request, sector: Optional[str] = Query(None), county: Optional[str] = Query(None), q: Optional[str] = Query(None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    topic = (q or sector or (current_user.sector if current_user and getattr(current_user, "sector", None) else "") or "Research")
    sector_filter = sector or (current_user.sector if current_user and getattr(current_user, "sector", None) else None)
    feedback = get_combined_feedback(db, sector_filter, county, topic)
    positive = len([x for x in feedback if x["sentiment"] == "POSITIVE"])
    neutral = len([x for x in feedback if x["sentiment"] == "NEUTRAL"])
    negative = len([x for x in feedback if x["sentiment"] == "NEGATIVE"])
    total = len(feedback)
    scored = [x["score"] for x in feedback if x.get("score") is not None]
    avg_score = round(sum(scored) / len(scored), 3) if scored else None
    top_likes = [x["text"] for x in feedback if x["sentiment"] == "POSITIVE"][:3]
    top_complaints = [x["text"] for x in feedback if x["sentiment"] == "NEGATIVE"][:3]
    return templates.TemplateResponse("voice.html", {"request": request, "current_user": current_user, "user": current_user, "feedback": feedback, "posts": feedback, "items": feedback, "positive": positive, "neutral": neutral, "negative": negative, "positive_count": positive, "neutral_count": neutral, "negative_count": negative, "total_mentions": total, "total": total, "count": total, "avg_sentiment_score": avg_score, "sentiment_counts": {"positive": positive, "neutral": neutral, "negative": negative, "total": total}, "summary": {"positive": positive, "neutral": neutral, "negative": negative, "total": total, "avg_sentiment_score": avg_score}, "top_likes": top_likes, "top_complaints": top_complaints, "has_data": total > 0, "sector": sector_filter or "", "county": county or "", "query": topic, "topic": topic})

@router.get("/api/pulse")
def pulse_api(q: str = "Research", sector: Optional[str] = None, county: Optional[str] = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    feedback = get_combined_feedback(db, sector, county, q)
    positive = len([x for x in feedback if x["sentiment"] == "POSITIVE"])
    neutral = len([x for x in feedback if x["sentiment"] == "NEUTRAL"])
    negative = len([x for x in feedback if x["sentiment"] == "NEGATIVE"])
    items = []
    for it in feedback:
        items.append({"platform": it.get("platform", ""), "content": it.get("text", ""), "author": it.get("author", ""), "url": it.get("url", ""), "sentiment": it.get("sentiment", ""), "source": it.get("source", ""), "created_at": it.get("created_at").isoformat() if hasattr(it.get("created_at"), "isoformat") else str(it.get("created_at"))})
    return {"query": q, "counts": {"positive": positive, "neutral": neutral, "negative": negative}, "total": len(feedback), "items": items}

@router.post("/api/report")
def report_mention(request: Request, content: str = Form(...), county: str = Form("Nyeri"), author: str = Form("Market reporter"), sector: str = Form(""), product_or_topic: str = Form("General"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    text = (content or "").strip()
    if not text or len(text) < 5:
        return JSONResponse({"ok": False, "error": "Write what you heard, at least 5 characters."}, status_code=400)
    sentiment_str, score = classify_lexicon(text)
    try:
        m = ConsumerFeedback(
            sector=(sector or (user.sector if user and getattr(user, "sector", None) else "") or "General"),
            county=(county or "Nyeri")[:100],
            product_or_topic=(product_or_topic or "General")[:200],
            source=Source.manual,
            source_url=None,
            author=(author or "Market reporter")[:100],
            content=text[:500],
            sentiment=Sentiment(sentiment_str.lower()),
            sentiment_score=score,
        )
        db.add(m)
        db.commit()
        return {"ok": True, "sentiment": sentiment_str}
    except Exception as e:
        logger.exception(f"Report save failed: {e}")
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

@router.post("/analyze", response_model=SentimentResponse, dependencies=[Depends(require_module(module_number=2)), Depends(consume_credits(3))])
def analyze_consumer_sentiment(request: Request, req: SentimentRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        topic = req.product_or_topic or req.product or ""
        if req.text:
            sentiment, score = classify_lexicon(req.text)
            return SentimentResponse(sector=req.sector, county=req.county, product_or_topic=topic, sentiment=sentiment, score=score, avg_sentiment_score=score, positive=1 if sentiment == "POSITIVE" else 0, negative=1 if sentiment == "NEGATIVE" else 0, neutral=1 if sentiment == "NEUTRAL" else 0, total=1, total_mentions=1, summary={"positive": 1 if sentiment == "POSITIVE" else 0, "negative": 1 if sentiment == "NEGATIVE" else 0, "neutral": 1 if sentiment == "NEUTRAL" else 0, "total": 1})
        feedback = get_combined_feedback(db, req.sector or None, req.county, topic or req.sector or "Research")
        positive = len([x for x in feedback if x["sentiment"] == "POSITIVE"])
        negative = len([x for x in feedback if x["sentiment"] == "NEGATIVE"])
        neutral = len([x for x in feedback if x["sentiment"] == "NEUTRAL"])
        scored = [x["score"] for x in feedback if x.get("score") is not None]
        avg = round(sum(scored) / len(scored), 3) if scored else 0.0
        return SentimentResponse(sector=req.sector, county=req.county, product_or_topic=topic, avg_sentiment_score=avg, positive=positive, negative=negative, neutral=neutral, total=len(feedback), total_mentions=len(feedback), summary={"positive": positive, "negative": negative, "neutral": neutral, "total": len(feedback), "avg_sentiment_score": avg})
    except Exception as e:
        logger.exception(f"analyze_consumer_sentiment failed: {e}")
        raise HTTPException(status_code=500, detail="Analysis failed. Please try again.")

@router.get("/feedback/{sector}", dependencies=[Depends(require_module(module_number=2))])
def get_feedback_by_sector(request: Request, sector: str, county: Optional[str] = Query(None), limit: int = Query(50), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(ConsumerFeedback).where(ConsumerFeedback.sector == sector)
    if county:
        stmt = stmt.where(ConsumerFeedback.county == county)
    stmt = stmt.order_by(desc(ConsumerFeedback.created_at)).limit(limit)
    results = db.exec(stmt).all()
    return [_normalize_feedback(r) for r in results if not _is_seed_row(r)]

@router.get("/summary/{sector}/{product}", dependencies=[Depends(require_module(module_number=2))])
def get_summary(request: Request, sector: str, product: str, county: Optional[str] = Query(None), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    feedback = get_combined_feedback(db, sector, county, product)
    if not feedback:
        raise HTTPException(status_code=404, detail="No summary found")
    pos = len([r for r in feedback if r["sentiment"] == "POSITIVE"])
    neg = len([r for r in feedback if r["sentiment"] == "NEGATIVE"])
    neu = len([r for r in feedback if r["sentiment"] == "NEUTRAL"])
    return {"sector": sector, "product_or_topic": product, "county": county, "positive": pos, "negative": neg, "neutral": neu, "total": len(feedback)}
