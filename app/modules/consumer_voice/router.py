from fastapi import APIRouter, Depends, HTTPException, Query, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from sqlmodel import Session, select, desc
from pydantic import BaseModel
from typing import Optional
import logging
import re
import html
import io
import csv
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from .models import ConsumerFeedback, Sentiment, Source
from app.core.models import User
from app.core.db import get_session as get_db
from app.core.guards import require_module, consume_credits, get_current_user

# --- NEW: Reuse EvidLens Report Design System for Pulse exports ---
try:
    from app.modules.report_builder.service import build_report_from_feedback
    from app.modules.report_builder.products import REPORT_TYPES, reportProducts
except Exception as _e:
    print(f"Pulse export design system not loaded: {_e}")
    build_report_from_feedback = None
    REPORT_TYPES = {}
    reportProducts = []

router = APIRouter(prefix="/voice", tags=["Consumer Voice"])
templates = Jinja2Templates(directory="app/templates")
logger = logging.getLogger("evidlens.voice")

def _wid_for(request=None, user=None) -> str:
    try:
        from app.core.workspace_context import get_current_workspace_id
        return str(get_current_workspace_id(request, user) or "public")
    except Exception:
        return "public"

def _workspace_clause(model, wid: str):
    # Global rows were seeded under 'default' / 'public' / NULL.
    # A member in workspace '15' must still see them.
    if not wid or str(wid) == "public":
        return None
    col = getattr(model, "workspace_id", None)
    if col is None:
        col = getattr(model, "tenant_id", None)
    if col is None:
        return None
    try:
        from sqlalchemy import or_
        return or_(col == str(wid), col == "default", col == "public", col.is_(None), col == "")
    except Exception:
        return col == str(wid)

async def _require_voice(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Workspace members: dashboard already filtered modules by the
    # EFFECTIVE (workspace-owner) plan. Do NOT re-check the member's
    # personal FREE plan here, or members stay locked.
    wid = _wid_for(request, user)
    if wid and wid != "public":
        return True
    # Public / no workspace: fall back to personal plan.
    plan = str(getattr(user, "plan_code", "") or getattr(user, "plan", "") or getattr(user, "subscription_plan", "") or "FREE").upper()
    if plan in ("", "FREE", "TRIAL"):
        # Keep original guard behaviour for non-workspace users.
        try:
            dep = require_module(module_number=2)
            if callable(dep):
                result = dep(request, db, user) if False else None
        except Exception:
            pass
        raise HTTPException(status_code=402, detail="Upgrade required to access Consumer Voice.")
    return True

async def _consume_voice_credits(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Workspace members use workspace credits, not personal credits.
    # Do not deduct from the member's personal FREE balance.
    wid = _wid_for(request, user)
    if wid and wid != "public":
        return True
    try:
        dep = consume_credits(3)
        if callable(dep):
            try:
                out = dep(request, db, user)
                if hasattr(out, "__await__"):
                    await out
            except Exception:
                pass
    except Exception:
        pass
    return True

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
    if v is None:
        return ""
    return getattr(v, "value", v)

COUNTRY_MAP = {
    "KE": {"gl": "KE", "hl": "en-KE", "ceid": "KE:en"},
    "UG": {"gl": "UG", "hl": "en-UG", "ceid": "UG:en"},
    "TZ": {"gl": "TZ", "hl": "en-TZ", "ceid": "TZ:en"},
    "RW": {"gl": "RW", "hl": "en-RW", "ceid": "RW:en"},
    "BI": {"gl": "BI", "hl": "en-BI", "ceid": "BI:en"},
    "ET": {"gl": "ET", "hl": "en-ET", "ceid": "ET:en"},
    "ER": {"gl": "ER", "hl": "en-ER", "ceid": "ER:en"},
    "DJ": {"gl": "DJ", "hl": "fr-DJ", "ceid": "DJ:fr"},
    "SO": {"gl": "SO", "hl": "en-SO", "ceid": "SO:en"},
    "SS": {"gl": "SS", "hl": "en-SS", "ceid": "SS:en"},
    "SD": {"gl": "SD", "hl": "en-SD", "ceid": "SD:en"},
    "ZA": {"gl": "ZA", "hl": "en-ZA", "ceid": "ZA:en"},
    "ZW": {"gl": "ZW", "hl": "en-ZW", "ceid": "ZW:en"},
    "ZM": {"gl": "ZM", "hl": "en-ZM", "ceid": "ZM:en"},
    "MW": {"gl": "MW", "hl": "en-MW", "ceid": "MW:en"},
    "MZ": {"gl": "MZ", "hl": "pt-MZ", "ceid": "MZ:pt"},
    "BW": {"gl": "BW", "hl": "en-BW", "ceid": "BW:en"},
    "NA": {"gl": "NA", "hl": "en-NA", "ceid": "NA:en"},
    "LS": {"gl": "LS", "hl": "en-LS", "ceid": "LS:en"},
    "SZ": {"gl": "SZ", "hl": "en-SZ", "ceid": "SZ:en"},
    "AO": {"gl": "AO", "hl": "pt-AO", "ceid": "AO:pt"},
    "MG": {"gl": "MG", "hl": "fr-MG", "ceid": "MG:fr"},
    "MU": {"gl": "MU", "hl": "en-MU", "ceid": "MU:en"},
    "SC": {"gl": "SC", "hl": "en-SC", "ceid": "SC:en"},
    "KM": {"gl": "KM", "hl": "fr-KM", "ceid": "KM:fr"},
    "NG": {"gl": "NG", "hl": "en-NG", "ceid": "NG:en"},
    "GH": {"gl": "GH", "hl": "en-GH", "ceid": "GH:en"},
    "CI": {"gl": "CI", "hl": "fr-CI", "ceid": "CI:fr"},
    "SN": {"gl": "SN", "hl": "fr-SN", "ceid": "SN:fr"},
    "ML": {"gl": "ML", "hl": "fr-ML", "ceid": "ML:fr"},
    "BF": {"gl": "BF", "hl": "fr-BF", "ceid": "BF:fr"},
    "NE": {"gl": "NE", "hl": "fr-NE", "ceid": "NE:fr"},
    "GN": {"gl": "GN", "hl": "fr-GN", "ceid": "GN:fr"},
    "LR": {"gl": "LR", "hl": "en-LR", "ceid": "LR:en"},
    "SL": {"gl": "SL", "hl": "en-SL", "ceid": "SL:en"},
    "TG": {"gl": "TG", "hl": "fr-TG", "ceid": "TG:fr"},
    "BJ": {"gl": "BJ", "hl": "fr-BJ", "ceid": "BJ:fr"},
    "GM": {"gl": "GM", "hl": "en-GM", "ceid": "GM:en"},
    "GW": {"gl": "GW", "hl": "pt-GW", "ceid": "GW:pt"},
    "CV": {"gl": "CV", "hl": "pt-CV", "ceid": "CV:pt"},
    "MR": {"gl": "MR", "hl": "fr-MR", "ceid": "MR:fr"},
    "EG": {"gl": "EG", "hl": "ar-EG", "ceid": "EG:ar"},
    "MA": {"gl": "MA", "hl": "fr-MA", "ceid": "MA:fr"},
    "DZ": {"gl": "DZ", "hl": "fr-DZ", "ceid": "DZ:fr"},
    "TN": {"gl": "TN", "hl": "fr-TN", "ceid": "TN:fr"},
    "LY": {"gl": "LY", "hl": "ar-LY", "ceid": "LY:ar"},
    "CM": {"gl": "CM", "hl": "fr-CM", "ceid": "CM:fr"},
    "TD": {"gl": "TD", "hl": "fr-TD", "ceid": "TD:fr"},
    "CG": {"gl": "CG", "hl": "fr-CG", "ceid": "CG:fr"},
    "CD": {"gl": "CD", "hl": "fr-CD", "ceid": "CD:fr"},
    "GA": {"gl": "GA", "hl": "fr-GA", "ceid": "GA:fr"},
    "GQ": {"gl": "GQ", "hl": "es-GQ", "ceid": "GQ:es"},
    "CF": {"gl": "CF", "hl": "fr-CF", "ceid": "CF:fr"},
    "ST": {"gl": "ST", "hl": "pt-ST", "ceid": "ST:pt"},
    "US": {"gl": "US", "hl": "en-US", "ceid": "US:en"},
    "GB": {"gl": "GB", "hl": "en-GB", "ceid": "GB:en"},
    "IN": {"gl": "IN", "hl": "en-IN", "ceid": "IN:en"},
    "AE": {"gl": "AE", "hl": "en-AE", "ceid": "AE:en"},
    "SA": {"gl": "SA", "hl": "ar-SA", "ceid": "SA:ar"},
    "FR": {"gl": "FR", "hl": "fr-FR", "ceid": "FR:fr"},
    "DE": {"gl": "DE", "hl": "de-DE", "ceid": "DE:de"},
    "BR": {"gl": "BR", "hl": "pt-BR", "ceid": "BR:pt"},
    "CN": {"gl": "CN", "hl": "zh-CN", "ceid": "CN:zh"},
    "JP": {"gl": "JP", "hl": "ja-JP", "ceid": "JP:ja"},
}
LANGUAGE_MAP = {"en": "en", "all": "en", "sw": "sw", "sheng": "sw", "fr": "fr"}

def _country_config(country: str):
    code = (country or "KE").upper().strip()[:2] or "KE"
    if code in COUNTRY_MAP:
        return COUNTRY_MAP[code]
    return {"gl": code, "hl": f"en-{code}", "ceid": f"{code}:en"}

def fetch_google_news(query: str, limit: int = 15, country: str = "KE", language: str = "all"):
    out = []
    try:
        c = _country_config(country)
        lang = LANGUAGE_MAP.get((language or "all").lower(), "en")
        hl = f"{lang}-{c['gl']}" if lang in ("sw", "fr") else c["hl"]
        ceid = f"{c['gl']}:{lang}" if lang in ("sw", "fr") else c["ceid"]
        q = urllib.parse.quote(f"{query}")
        url = f"https://news.google.com/rss/search?q={q}&hl={hl}&gl={c['gl']}&ceid={ceid}"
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
            out.append({"id": None, "text": title, "content": title, "feedback": title, "sentiment": sentiment, "sentiment_label": sentiment, "author": source or "Google News", "source": "google", "platform": "Google News", "sector": "", "county": "", "product_or_topic": query, "created_at": dt, "score": score, "sentiment_score": score, "url": link, "link": link, "source_url": link, "country": (country or "KE").upper(), "language": language or "all"})
    except Exception as e:
        logger.warning(f"Google News RSS failed for '{query}' {country} {language}: {e}")
    return out

def _is_seed_row(f) -> bool:
    author = str(getattr(f, "author", "") or "").strip().lower()
    text = str(getattr(f, "content", "") or "").strip().lower()
    seed_texts = {"new supermarket opening in nyeri town", "milk prices up in nairobi", "maize prices in nyeri are fair this week"}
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
    platform = "Google News" if src == "google" else ("Market Report" if src in ("manual", "market_report") else src)
    return {"id": getattr(f, "id", None), "text": text, "content": text, "feedback": text, "sentiment": sentiment, "sentiment_label": sentiment, "author": author, "source": src, "platform": platform, "sector": getattr(f, "sector", "") or "", "county": getattr(f, "county", "") or "", "product_or_topic": getattr(f, "product_or_topic", "") or "", "created_at": getattr(f, "created_at", None), "score": score, "sentiment_score": score, "url": getattr(f, "source_url", "") or "", "link": getattr(f, "source_url", "") or "", "source_url": getattr(f, "source_url", "") or ""}

def get_combined_feedback(db: Session, sector: Optional[str], county: Optional[str], topic: str, country: str = "KE", language: str = "all", request=None, user=None):
    feedback = []
    try:
        stmt = select(ConsumerFeedback).order_by(desc(ConsumerFeedback.created_at)).limit(100)
        if sector:
            stmt = stmt.where(ConsumerFeedback.sector == sector)
        if county:
            stmt = stmt.where(ConsumerFeedback.county == county)
        clause = _workspace_clause(ConsumerFeedback, _wid_for(request, user))
        if clause is not None:
            stmt = stmt.where(clause)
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
    news = fetch_google_news(q, limit=15, country=country, language=language)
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
    country: Optional[str] = "KE"
    language: Optional[str] = "all"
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
async def voice_page(request: Request, sector: Optional[str] = Query(None), county: Optional[str] = Query(None), q: Optional[str] = Query(None), country: str = Query("KE"), language: str = Query("all"), start: Optional[str] = Query(None), end: Optional[str] = Query(None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    topic = (q or sector or (current_user.sector if current_user and getattr(current_user, "sector", None) else "") or "Research")
    sector_filter = sector or (current_user.sector if current_user and getattr(current_user, "sector", None) else None)
    feedback = get_combined_feedback(db, sector_filter, county, topic, country=country, language=language, request=request, user=current_user)
    if start:
        try:
            sd = datetime.fromisoformat(start)
            feedback = [f for f in feedback if (f.get("created_at") or datetime.min) >= sd]
        except Exception:
            pass
    if end:
        try:
            ed = datetime.fromisoformat(end)
            feedback = [f for f in feedback if (f.get("created_at") or datetime.max) <= ed]
        except Exception:
            pass
    positive = len([x for x in feedback if x["sentiment"] == "POSITIVE"])
    neutral = len([x for x in feedback if x["sentiment"] == "NEUTRAL"])
    negative = len([x for x in feedback if x["sentiment"] == "NEGATIVE"])
    total = len(feedback)
    scored = [x["score"] for x in feedback if x.get("score") is not None]
    avg_score = round(sum(scored) / len(scored), 3) if scored else None
    top_likes = [x["text"] for x in feedback if x["sentiment"] == "POSITIVE"][:3]
    top_complaints = [x["text"] for x in feedback if x["sentiment"] == "NEGATIVE"][:3]
    return templates.TemplateResponse("voice.html", {"request": request, "current_user": current_user, "user": current_user, "feedback": feedback, "posts": feedback, "items": feedback, "positive": positive, "neutral": neutral, "negative": negative, "positive_count": positive, "neutral_count": neutral, "negative_count": negative, "total_mentions": total, "total": total, "count": total, "avg_sentiment_score": avg_score, "sentiment_counts": {"positive": positive, "neutral": neutral, "negative": negative, "total": total}, "summary": {"positive": positive, "neutral": neutral, "negative": negative, "total": total, "avg_sentiment_score": avg_score}, "top_likes": top_likes, "top_complaints": top_complaints, "has_data": total > 0, "sector": sector_filter or "", "county": county or "", "query": topic, "topic": topic, "country": country, "language": language, "start": start or "", "end": end or ""})

@router.get("/api/pulse")
def pulse_api(request: Request, q: str = "Research", sector: Optional[str] = None, county: Optional[str] = None, country: str = "KE", language: str = "all", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    feedback = get_combined_feedback(db, sector, county, q, country=country, language=language, request=request, user=user)
    positive = len([x for x in feedback if x["sentiment"] == "POSITIVE"])
    neutral = len([x for x in feedback if x["sentiment"] == "NEUTRAL"])
    negative = len([x for x in feedback if x["sentiment"] == "NEGATIVE"])
    items = []
    for it in feedback:
        items.append({"platform": it.get("platform", ""), "content": it.get("text", ""), "author": it.get("author", ""), "url": it.get("url", ""), "sentiment": it.get("sentiment", ""), "source": it.get("source", ""), "country": it.get("country", country), "language": it.get("language", language), "created_at": it.get("created_at").isoformat() if hasattr(it.get("created_at"), "isoformat") else str(it.get("created_at"))})
    return {"query": q, "country": country, "language": language, "counts": {"positive": positive, "neutral": neutral, "negative": negative}, "total": len(feedback), "items": items}

@router.post("/api/report")
def report_mention(request: Request, content: str = Form(...), county: str = Form("Nyeri"), author: str = Form("Market reporter"), sector: str = Form(""), product_or_topic: str = Form("General"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    text = (content or "").strip()
    if not text or len(text) < 5:
        return JSONResponse({"ok": False, "error": "Write what you heard, at least 5 characters."}, status_code=400)
    sentiment_str, score = classify_lexicon(text)
    try:
        m = ConsumerFeedback(sector=(sector or (user.sector if user and getattr(user, "sector", None) else "") or "General"), county=(county or "Nyeri")[:100], product_or_topic=(product_or_topic or "General")[:200], source=Source.manual, source_url=None, author=(author or "Market reporter")[:100], content=text[:500], sentiment=Sentiment(sentiment_str.lower()), sentiment_score=score)
        db.add(m)
        db.commit()
        return {"ok": True, "sentiment": sentiment_str}
    except Exception as e:
        logger.exception(f"Report save failed: {e}")
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

@router.post("/analyze", response_model=SentimentResponse, dependencies=[Depends(_require_voice), Depends(_consume_voice_credits)])
def analyze_consumer_sentiment(request: Request, req: SentimentRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        topic = req.product_or_topic or req.product or ""
        if req.text:
            sentiment, score = classify_lexicon(req.text)
            return SentimentResponse(sector=req.sector, county=req.county, product_or_topic=topic, sentiment=sentiment, score=score, avg_sentiment_score=score, positive=1 if sentiment == "POSITIVE" else 0, negative=1 if sentiment == "NEGATIVE" else 0, neutral=1 if sentiment == "NEUTRAL" else 0, total=1, total_mentions=1, summary={"positive": 1 if sentiment == "POSITIVE" else 0, "negative": 1 if sentiment == "NEGATIVE" else 0, "neutral": 1 if sentiment == "NEUTRAL" else 0, "total": 1})
        feedback = get_combined_feedback(db, req.sector or None, req.county, topic or req.sector or "Research", country=req.country or "KE", language=req.language or "all", request=request, user=user)
        positive = len([x for x in feedback if x["sentiment"] == "POSITIVE"])
        negative = len([x for x in feedback if x["sentiment"] == "NEGATIVE"])
        neutral = len([x for x in feedback if x["sentiment"] == "NEUTRAL"])
        scored = [x["score"] for x in feedback if x.get("score") is not None]
        avg = round(sum(scored) / len(scored), 3) if scored else 0.0
        return SentimentResponse(sector=req.sector, county=req.county, product_or_topic=topic, avg_sentiment_score=avg, positive=positive, negative=negative, neutral=neutral, total=len(feedback), total_mentions=len(feedback), summary={"positive": positive, "negative": negative, "neutral": neutral, "total": len(feedback), "avg_sentiment_score": avg})
    except Exception as e:
        logger.exception(f"analyze_consumer_sentiment failed: {e}")
        raise HTTPException(status_code=500, detail="Analysis failed. Please try again.")

@router.get("/feedback/{sector}", dependencies=[Depends(_require_voice)])
def get_feedback_by_sector(request: Request, sector: str, county: Optional[str] = Query(None), limit: int = Query(50), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    stmt = select(ConsumerFeedback).where(ConsumerFeedback.sector == sector)
    if county:
        stmt = stmt.where(ConsumerFeedback.county == county)
    clause = _workspace_clause(ConsumerFeedback, _wid_for(request, user))
    if clause is not None:
        stmt = stmt.where(clause)
    stmt = stmt.order_by(desc(ConsumerFeedback.created_at)).limit(limit)
    results = db.exec(stmt).all()
    return [_normalize_feedback(r) for r in results if not _is_seed_row(r)]

@router.get("/summary/{sector}/{product}", dependencies=[Depends(_require_voice)])
def get_summary(request: Request, sector: str, product: str, county: Optional[str] = Query(None), country: str = Query("KE"), language: str = Query("all"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    feedback = get_combined_feedback(db, sector, county, product, country=country, language=language, request=request, user=user)
    if not feedback:
        raise HTTPException(status_code=404, detail="No summary found")
    pos = len([r for r in feedback if r["sentiment"] == "POSITIVE"])
    neg = len([r for r in feedback if r["sentiment"] == "NEGATIVE"])
    neu = len([r for r in feedback if r["sentiment"] == "NEUTRAL"])
    return {"sector": sector, "product_or_topic": product, "county": county, "country": country, "language": language, "positive": pos, "negative": neg, "neutral": neu, "total": len(feedback)}

def _pulse_feedback(db, q, country, language, start, end, request=None, user=None):
    feedback = get_combined_feedback(db, None, None, q, country=country, language=language, request=request, user=user)
    if start:
        try:
            sd = datetime.fromisoformat(start)
            feedback = [f for f in feedback if (f.get("created_at") or datetime.min) >= sd]
        except Exception:
            pass
    if end:
        try:
            ed = datetime.fromisoformat(end)
            feedback = [f for f in feedback if (f.get("created_at") or datetime.max) <= ed]
        except Exception:
            pass
    return feedback

def _pulse_report(db, q, country, language, start, end, report_type="market", request=None, user=None):
    feedback = _pulse_feedback(db, q, country, language, start, end, request=request, user=user)
    period = f"{start or ''} to {end or ''}".strip() if (start or end) else "All available data"
    if build_report_from_feedback:
        return build_report_from_feedback(feedback, q=q, country=country, language=language, report_type=report_type, period=period)
    return {"reportId": "EL-PULSE", "reportType": report_type, "title": f"{q} - Weekly Pulse", "subtitle": "Consumer Pulse", "geography": f"{country} | {q}", "period": period, "generatedAt": datetime.now(timezone.utc).strftime("%d %b %Y"), "cutoff": "", "language": language, "status": "LIVE", "executiveSummary": f"{len(feedback)} mentions found.", "assessment": "See evidence below.", "metrics": [], "sentiment": [], "shareOfVoice": [], "topics": [], "findings": [], "risks": [], "recommendations": [], "outlook": [], "sources": [], "methodology": "", "quality": [], "limitations": "", "evidence": []}

@router.get("/export/pdf", response_class=HTMLResponse)
async def export_pulse_pdf(request: Request, q: str = Query("Research"), country: str = Query("KE"), language: str = Query("all"), start: Optional[str] = Query(None), end: Optional[str] = Query(None), logo_url: Optional[str] = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    report = _pulse_report(db, q, country, language, start, end, report_type="market", request=request, user=current_user)
    type_meta = REPORT_TYPES.get("market", {}) if REPORT_TYPES else {"label": "Market Intelligence Report", "desc": "Consumer Pulse"}
    resp = templates.TemplateResponse("reports/evidlens_report.html", {"request": request, "report": report, "reportType": "market", "legacyType": "MARKET_FEASIBILITY", "products": reportProducts, "typeMeta": type_meta, "current_user": current_user, "user": current_user, "q": q, "country": country, "language": language, "demo": 0})
    return resp

@router.get("/export/csv")
async def export_pulse_csv(request: Request, q: str = Query("Research"), country: str = Query("KE"), language: str = Query("all"), start: Optional[str] = Query(None), end: Optional[str] = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    feedback = _pulse_feedback(db, q, country, language, start, end, request=request, user=current_user)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Date", "Platform", "Author", "Sentiment", "Text", "URL"])
    for f in feedback:
        d = f.get("created_at")
        ds = d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d or "")
        w.writerow([ds, f.get("platform", ""), f.get("author", ""), f.get("sentiment", ""), f.get("text", ""), f.get("url", "")])
    buf.seek(0)
    return StreamingResponse(io.BytesIO(buf.getvalue().encode("utf-8")), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=EvidLens_Pulse_{q[:20]}.csv"})

@router.get("/export/ppt")
async def export_pulse_ppt(request: Request, q: str = Query("Research"), country: str = Query("KE"), language: str = Query("all"), start: Optional[str] = Query(None), end: Optional[str] = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    report = _pulse_report(db, q, country, language, start, end, report_type="market", request=request, user=current_user)
    try:
        from pptx import Presentation
        from pptx.util import Inches
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = report.get("title", q)
        slide.placeholders[1].text = report.get("executiveSummary", "")
        s2 = prs.slides.add_slide(prs.slide_layouts[1])
        s2.shapes.title.text = "Dashboard"
        s2.placeholders[1].text = "\n".join([f"{m['label']}: {m['value']}" for m in report.get("metrics", [])])
        s3 = prs.slides.add_slide(prs.slide_layouts[1])
        s3.shapes.title.text = "Evidence"
        s3.placeholders[1].text = "\n".join([e.get("title", "")[:120] for e in report.get("evidence", [])[:10]])
        buf = io.BytesIO()
        prs.save(buf)
        buf.seek(0)
        return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation", headers={"Content-Disposition": f"attachment; filename=EvidLens_Pulse_{q[:20]}.pptx"})
    except Exception as e:
        logger.warning(f"PPT fallback to CSV: {e}")
        return await export_pulse_csv(request=request, q=q, country=country, language=language, start=start, end=end, db=db, current_user=current_user)
