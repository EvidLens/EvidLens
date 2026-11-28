import os
import re
import json
import requests
from collections import Counter
from sqlmodel import Session, select
from .models import ConsumerFeedback, SentimentSummary, Sentiment, Source

# --- NO client created at import time. If no key, we just use lexicon. Never crashes. ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")

def _get_groq_client():
    if not GROQ_API_KEY:
        return None
    try:
        from groq import Groq
        return Groq(api_key=GROQ_API_KEY)
    except Exception:
        return None

# --- RULE-BASED SENTIMENT: same lexicon as router.py. Fast, free, offline ---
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

def _lexicon_sentiment(text: str):
    t = (text or "").lower()
    words = re.findall(r"[a-z]+", t)
    pos = sum(1 for w in words if w in POSITIVE_WORDS)
    neg = sum(1 for w in words if w in NEGATIVE_WORDS)
    if "not good" in t or "not poa" in t or "not safi" in t or "si poa" in t:
        pos, neg = neg, pos + 1
    if pos > neg:
        return Sentiment.positive, 0.6, [], []
    if neg > pos:
        return Sentiment.negative, -0.6, [], []
    return Sentiment.neutral, 0.0, [], []

KENYA_COUNTIES = [
    "Nairobi", "Mombasa", "Kisumu", "Nakuru", "Nyeri", "Kirinyaga", "Murang'a",
    "Kiambu", "Machakos", "Meru", "Embu", "Kakamega", "Bungoma", "Busia",
    "Siaya", "Homa Bay", "Migori", "Kisii", "Nyamira", "Kericho", "Bomet",
    "Narok", "Kajiado", "Uasin Gishu", "Elgeyo-Marakwet", "Nandi", "Baringo",
    "Laikipia", "Nyandarua", "Turkana", "West Pokot", "Samburu", "Trans Nzoia",
    "Vihiga", "Makueni", "Kitui", "Mombasa", "Kwale", "Kilifi", "Tana River",
    "Lamu", "Taita-Taveta", "Garissa", "Wajir", "Mandera", "Marsabit", "Isiolo",
]

def extract_county_with_groq(text: str) -> str:
    # Renamed in behaviour: NO Groq call. Regex county match - free, instant, offline.
    # Kept same function name so old imports still work.
    t = (text or "").lower()
    for c in KENYA_COUNTIES:
        if c.lower() in t:
            return c
    return "Kenya"

def get_reddit_token():
    if not REDDIT_CLIENT_ID or not REDDIT_CLIENT_SECRET:
        return None
    try:
        auth = requests.auth.HTTPBasicAuth(REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET)
        data = {"grant_type": "client_credentials"}
        headers = {"User-Agent": "EvidLens/1.0"}
        res = requests.post("https://www.reddit.com/api/v1/access_token", auth=auth, data=data, headers=headers, timeout=10)
        if res.status_code != 200:
            return None
        return res.json().get("access_token")
    except Exception:
        return None

def fetch_reddit_data(db: Session, sector: str, product_or_topic: str, limit: int = 50) -> int:
    # Returns 0 if no Reddit keys - never crashes, never blocks page load
    token = get_reddit_token()
    if not token:
        return 0
    try:
        headers = {"Authorization": f"Bearer {token}", "User-Agent": "EvidLens/1.0"}
        query = f"{sector} {product_or_topic} Kenya"
        url = f"https://oauth.reddit.com/search?q={query}&limit={limit}&sort=new"
        res = requests.get(url, headers=headers, timeout=10)
        if res.status_code != 200:
            return 0
        count = 0
        posts = res.json().get("data", {}).get("children", [])
        for post in posts:
            data = post.get("data", {})
            permalink = data.get("permalink", "")
            source_url = f"https://reddit.com{permalink}" if permalink else ""
            if source_url:
                exists = db.exec(select(ConsumerFeedback).where(ConsumerFeedback.source_url == source_url)).first()
                if exists:
                    continue
            content = f"{data.get('title', '')} {data.get('selftext', '')}".strip()
            if not content or len(content) < 20:
                continue
            # Lexicon first - no Groq per post
            sentiment, score, likes, complaints = _lexicon_sentiment(content)
            county = extract_county_with_groq(content)
            feedback = ConsumerFeedback(
                sector=sector,
                product_or_topic=product_or_topic,
                county=county,
                source=Source.reddit,
                source_url=source_url or None,
                author=data.get("author"),
                content=content[:2000],
                sentiment=sentiment,
                sentiment_score=score,
                likes_mentioned=json.dumps(likes),
                complaints_mentioned=json.dumps(complaints)
            )
            db.add(feedback)
            count += 1
        db.commit()
        return count
    except Exception as e:
        print(f"fetch_reddit_data failed: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return 0

def analyze_with_groq(text: str):
    # Kept same name for backwards compat, but now: lexicon by default.
    # Groq is ONLY used if you explicitly want it AND key exists - never on every page load.
    # To enable Groq, set USE_GROQ_SENTIMENT=1 in Render env vars.
    if os.getenv("USE_GROQ_SENTIMENT", "") != "1":
        return _lexicon_sentiment(text)
    client = _get_groq_client()
    if not client:
        return _lexicon_sentiment(text)
    prompt = f'Analyze this Kenyan consumer comment. Text: "{text}". Return JSON only: {{"sentiment": "positive|neutral|negative", "score": float, "likes": [], "complaints": []}}'
    try:
        chat_completion = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-70b-versatile",
            temperature=0.2,
            response_format={"type": "json_object"}
        )
        result = json.loads(chat_completion.choices[0].message.content)
        s = str(result.get("sentiment", "neutral")).lower()
        sentiment = Sentiment.positive if s == "positive" else (Sentiment.negative if s == "negative" else Sentiment.neutral)
        return sentiment, float(result.get("score", 0.0) or 0.0), result.get("likes", []), result.get("complaints", [])
    except Exception:
        return _lexicon_sentiment(text)

def aggregate_sentiment(db: Session, sector: str, product_or_topic: str, county: str = None):
    # DO NOT auto-fetch Reddit on every call - that was the slowdown.
    # Caller should call fetch_reddit_data() explicitly (e.g. cron / refresh button).
    stmt = select(ConsumerFeedback).where(
        ConsumerFeedback.sector == sector,
        ConsumerFeedback.product_or_topic == product_or_topic
    )
    if county:
        stmt = stmt.where(ConsumerFeedback.county == county)
    feedbacks = db.exec(stmt).all()
    total = len(feedbacks)
    pos = sum(1 for f in feedbacks if f.sentiment == Sentiment.positive)
    neu = sum(1 for f in feedbacks if f.sentiment == Sentiment.neutral)
    neg = sum(1 for f in feedbacks if f.sentiment == Sentiment.negative)
    scores = [f.sentiment_score for f in feedbacks if f.sentiment_score is not None]
    avg_score = sum(scores) / len(scores) if scores else 0.0
    all_likes = []
    all_complaints = []
    for f in feedbacks:
        try:
            all_likes.extend(json.loads(f.likes_mentioned or "[]"))
        except Exception:
            pass
        try:
            all_complaints.extend(json.loads(f.complaints_mentioned or "[]"))
        except Exception:
            pass
    top_likes = [item for item, count in Counter(all_likes).most_common(5)]
    top_complaints = [item for item, count in Counter(all_complaints).most_common(5)]
    summary = SentimentSummary(
        sector=sector,
        county=county,
        product_or_topic=product_or_topic,
        total_mentions=total,
        positive_count=pos,
        neutral_count=neu,
        negative_count=neg,
        avg_sentiment_score=avg_score,
        top_likes=json.dumps(top_likes),
        top_complaints=json.dumps(top_complaints)
    )
    db.add(summary)
    db.commit()
    db.refresh(summary)
    return {
        "sector": sector,
        "county": county,
        "product_or_topic": product_or_topic,
        "total_mentions": total,
        "positive": pos,
        "neutral": neu,
        "negative": neg,
        "avg_sentiment_score": round(avg_score, 2),
        "top_likes": top_likes,
        "top_complaints": top_complaints
    }

def get_sentiment_summary(db: Session, sector: str, product_or_topic: str, county: str = None):
    """Wrapper for aggregate_sentiment so market_engine can import it"""
    return aggregate_sentiment(db, sector, product_or_topic, county)
