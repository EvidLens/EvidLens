from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select, func, desc, or_
from datetime import datetime, timedelta
from collections import Counter
from io import BytesIO
import statistics
import os
import re
from pydantic import BaseModel
from typing import List, Optional, Any
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
    HAS_REPORTLAB = True
except Exception:
    HAS_REPORTLAB = False
    A4 = None
    colors = None
    mm = 1
    getSampleStyleSheet = None
    ParagraphStyle = None
    SimpleDocTemplate = None
    Paragraph = None
    Spacer = None
    Table = None
    TableStyle = None
    Image = None
    PageBreak = None
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    HAS_MATPLOTLIB = True
except Exception:
    HAS_MATPLOTLIB = False
    plt = None
from app.core.db import get_session as get_db
from app.core.db import get_session
from app.core.models import MarketMetric, PriceData, NewsArticle, SocialMention, UserSubscription
router = APIRouter(prefix="/analysis", tags=["Analysis - Trending & Search"])
api_router = APIRouter(prefix="/api", tags=["Analysis - API"])
class _DummyColor:
    def __init__(self, *a, **k):
        pass
def _hex_color(code: str):
    if HAS_REPORTLAB and colors is not None:
        return colors.HexColor(code)
    return _DummyColor()
NAVY = _hex_color("#0B3D5C")
TEAL = _hex_color("#1A6B9A")
LIGHT_TEAL = _hex_color("#F7FAFC")
GOLD = _hex_color("#E8A838")
GREEN = _hex_color("#16A34A")
YELLOW = _hex_color("#E8A838")
RED = _hex_color("#DC2626")
STOPWORDS = {"should","i","want","start","starting","open","opening","do","does","is","it","a","good","idea","business","in","at","for","with","and","the","to","of","my","me","please","help","analyse","analyze","analysis","quick","check","tell","about","how","much","can","will","kenya","county","town","area","near","around","kes","ksh","shillings","budget","capital","money","profitable","viable","worth","best","shop","store"}
PRODUCT_ALIASES = {"coffee":"coffee","kahawa":"coffee","arabica":"coffee","robusta":"coffee","tea":"tea","chai":"tea","maize":"maize","corn":"maize","avocado":"avocado","ovacado":"avocado","dairy":"dairy","milk":"dairy","poultry":"poultry","chicken":"poultry","eggs":"poultry","potato":"potato","potatoes":"potato","banana":"banana","bananas":"banana","tomato":"tomato","tomatoes":"tomato","onion":"onion","onions":"onion","cabbage":"cabbage","beans":"beans","rice":"rice","wheat":"wheat","sugarcane":"sugarcane","macadamia":"macadamia","mango":"mango","passion":"passion fruit"}
KENYA_COUNTIES = ["mombasa","kwale","kilifi","tana river","lamu","taita taveta","garissa","wajir","mandera","marsabit","isiolo","meru","tharaka nithi","embu","kitui","machakos","makueni","nyandarua","nyeri","kirinyaga","muranga","murang'a","kiambu","turkana","west pokot","samburu","trans nzoia","uasin gishu","elgeyo marakwet","nandi","baringo","laikipia","nakuru","narok","kajiado","kericho","bomet","kakamega","vihiga","bungoma","busia","siaya","kisumu","homa bay","migori","kisii","nyamira","nairobi"]
TOWN_TO_COUNTY = {"thika":"Kiambu","githurai":"Kiambu","ruiru":"Kiambu","kikuyu":"Kiambu","juja":"Kiambu","limuru":"Kiambu","karen":"Nairobi","westlands":"Nairobi","kilimani":"Nairobi","ngong":"Kajiado","kitengela":"Kajiado","ongata rongai":"Kajiado","rongai":"Kajiado","kiserian":"Kajiado","eldoret":"Uasin Gishu","kitale":"Trans Nzoia","kapsabet":"Nandi","kabarnet":"Baringo","iten":"Elgeyo Marakwet","kapenguria":"West Pokot","lodwar":"Turkana","maralal":"Samburu","nanyuki":"Laikipia","nyahururu":"Laikipia","rumuruti":"Laikipia","naivasha":"Nakuru","gilgil":"Nakuru","molo":"Nakuru","njoro":"Nakuru","kericho town":"Kericho","bomet town":"Bomet","narok town":"Narok","kajiado town":"Kajiado","machakos town":"Machakos","kitui town":"Kitui","makueni town":"Makueni","wote":"Makueni","kisumu town":"Kisumu","maseno":"Kisumu","awasi":"Kisumu","homabay town":"Homa Bay","homa bay town":"Homa Bay","migori town":"Migori","kisii town":"Kisii","nyamira town":"Nyamira","siaya town":"Siaya","busia town":"Busia","bungoma town":"Bungoma","kakamega town":"Kakamega","mumias":"Kakamega","vihiga town":"Vihiga","webuye":"Bungoma","mombasa town":"Mombasa","nyali":"Mombasa","likoni":"Mombasa","bamburi":"Mombasa","malindi":"Kilifi","kilifi town":"Kilifi","watamu":"Kilifi","voi":"Taita Taveta","taveta":"Taita Taveta","ukunda":"Kwale","diani":"Kwale","lamu town":"Lamu","garissa town":"Garissa","wajir town":"Wajir","mandera town":"Mandera","marsabit town":"Marsabit","isiolo town":"Isiolo","meru town":"Meru","maua":"Meru","chuka":"Tharaka Nithi","embu town":"Embu","nyeri town":"Nyeri","karatina":"Nyeri","othaya":"Nyeri","kerugoya":"Kirinyaga","muranga town":"Muranga","kangema":"Muranga","kandara":"Muranga","nyandarua town":"Nyandarua","ol kalou":"Nyandarua","engineer":"Nyandarua","nairobi cbd":"Nairobi","embakasi":"Nairobi","kasarani":"Nairobi","roysambu":"Nairobi","kawangware":"Nairobi","kibera":"Nairobi","kileleshwa":"Nairobi","lavington":"Nairobi","parklands":"Nairobi","south c":"Nairobi","umoja":"Nairobi","buruburu":"Nairobi","donholm":"Nairobi","kayole":"Nairobi"}
def _extract_county(text: str) -> str:
    t = (text or "").lower()
    for c in KENYA_COUNTIES:
        if re.search(r"\b" + re.escape(c) + r"\b", t):
            if c == "murang'a":
                return "Muranga"
            return c.title() if c != "homa bay" else "Homa Bay"
    for town, county in TOWN_TO_COUNTY.items():
        if re.search(r"\b" + re.escape(town) + r"\b", t):
            return county
    return ""
def _extract_budget(text: str) -> float:
    if not text:
        return 0.0
    candidates = []
    for m in re.finditer(r"(\d[\d,\.]*)(\s*(k|m|million|kes|shillings|bob))?", (text or "").lower()):
        try:
            v = float(m.group(1).replace(",", ""))
            unit = (m.group(3) or "").strip()
            if unit in ("m", "million"):
                v *= 1_000_000
            elif unit == "k":
                v *= 1_000
            if v >= 1000:
                candidates.append(v)
        except Exception:
            continue
    return max(candidates) if candidates else 0.0
def _extract_product(text: str) -> str:
    t = (text or "").lower()
    for alias, canon in PRODUCT_ALIASES.items():
        if re.search(r"\b" + re.escape(alias) + r"\b", t):
            return canon
    cleaned = t
    county = _extract_county(t)
    if county:
        cleaned = re.sub(r"\b" + re.escape(county.lower()) + r"\b", " ", cleaned)
    for town in TOWN_TO_COUNTY.keys():
        cleaned = re.sub(r"\b" + re.escape(town) + r"\b", " ", cleaned)
    cleaned = re.sub(r"\d[\d,\.]*\s*(k|m|million|kes|shillings|bob)?", " ", cleaned)
    cleaned = re.sub(r"[^a-z\s]", " ", cleaned)
    words = [w for w in cleaned.split() if w not in STOPWORDS and len(w) > 1]
    if not words:
        return ""
    return " ".join(words[:2])
def lock_product(raw: Optional[str]) -> str:
    clean = (raw or "").strip().lower()
    if not clean:
        return ""
    if clean in PRODUCT_ALIASES:
        return PRODUCT_ALIASES[clean]
    extracted = _extract_product(clean)
    if extracted:
        return extracted
    return clean
def _safe_float(v):
    try:
        if v is None or v == "":
            return None
        return float(v)
    except Exception:
        return None
def _parse_budget(v) -> float:
    if v is None or v == "":
        return 0.0
    try:
        if isinstance(v, (int, float)):
            return float(v)
        s = str(v).replace("KES", "").replace("kes", "").replace(",", "").strip()
        return float(s) if s else 0.0
    except Exception:
        return 0.0
def _parse_subcounties(v) -> list:
    if v is None or v == "":
        return ["All"]
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()] or ["All"]
    if isinstance(v, str):
        s = v.strip()
        if s.lower() in ("all", "all counties", "all subcounties", "all sub-counties"):
            return ["All"]
        return [p.strip() for p in re.split(r"[,;|]", s) if p.strip()] or ["All"]
    return ["All"]
def _norm_demand(v):
    return _safe_float(v)
def _demand_10(v):
    f = _safe_float(v)
    if f is None:
        return None
    if f > 10:
        return round(f / 10.0, 2)
    return round(f, 2)
def _rollback(session):
    try:
        session.rollback()
    except Exception:
        pass
class DetailedAnalysisRequest(BaseModel):
    product: Optional[Any] = None
    query: Optional[Any] = None
    q: Optional[Any] = None
    topic: Optional[Any] = None
    timeframe: Optional[Any] = None
    county: Optional[Any] = None
    subcounties: Optional[Any] = None
    sub_counties: Optional[Any] = None
    sub_county: Optional[Any] = None
    sector: Optional[Any] = None
    budget_kes: Optional[Any] = None
    budget: Optional[Any] = None
    business_model: Optional[Any] = None
    model_config = {"extra": "allow"}
    def get_product(self):
        if self.product and len(str(self.product).split()) <= 3:
            p = lock_product(str(self.product))
            if p:
                return p
        for field in (self.query, self.q, self.topic, self.product):
            p = _extract_product(str(field or ""))
            if p:
                return p
        return ""
    def get_county(self):
        base = (str(self.county) if self.county else "").strip()
        if base and base.lower() not in ("kenya", "all", ""):
            return base
        for field in (self.query, self.q, self.topic, self.product):
            c = _extract_county(str(field or ""))
            if c:
                return c
        return "Kenya"
    def get_sector(self):
        return (str(self.sector) if self.sector else "Agriculture").strip() or "Agriculture"
    def get_subcounties(self):
        for v in (self.subcounties, self.sub_counties, self.sub_county):
            if v is not None and v != "":
                return _parse_subcounties(v)
        return ["All"]
    def get_budget(self):
        if self.budget_kes is not None and self.budget_kes != "":
            b = _parse_budget(self.budget_kes)
            if b:
                return b
        if self.budget is not None and self.budget != "":
            b = _parse_budget(self.budget)
            if b:
                return b
        for field in (self.query, self.q, self.topic):
            b = _extract_budget(str(field or ""))
            if b:
                return b
        return 0.0
    def get_business_model(self):
        return str(self.business_model) if self.business_model else "Retail"
def create_chart(fig_func):
    if not HAS_MATPLOTLIB or not HAS_REPORTLAB:
        return Spacer(1, 10)
    buf = BytesIO()
    fig_func()
    plt.savefig(buf, format="png", dpi=200, bbox_inches="tight", transparent=True)
    plt.close()
    buf.seek(0)
    return Image(buf, width=80*mm, height=50*mm)
def donut_chart(data, labels, title):
    def _plot():
        fig, ax = plt.subplots(figsize=(3, 3))
        ax.pie(data, labels=labels, autopct="%1.0f%%", startangle=90, wedgeprops=dict(width=0.4), colors=["#0B3D5C", "#1A6B9A", "#E8A838", "#718096", "#EDF2F7"])
        ax.set_title(title, fontsize=10, color="#0B3D5C", fontweight="bold")
    return create_chart(_plot)
def bar_chart(data, labels, title):
    def _plot():
        fig, ax = plt.subplots(figsize=(4, 3))
        ax.barh(labels, data, color="#1A6B9A")
        ax.set_title(title, fontsize=10, color="#0B3D5C", fontweight="bold")
        ax.invert_yaxis()
        for i, v in enumerate(data):
            ax.text(v, i, f" {v}", va="center", fontsize=8)
        plt.tight_layout()
    return create_chart(_plot)
def _build_via_report_builder(analysis_data: dict, req: DetailedAnalysisRequest):
    try:
        build_fn = None
        last_err = None
        for mod_path, fn_name in [("app.modules.report_builder.service", "build_product_report"),("app.modules.reports.service", "build_product_report"),("app.modules.report_builder.router", "build_product_report"),("app.modules.report_builder.service", "build_report"),("app.modules.report_builder.service", "generate_report"),("app.modules.reports.service", "generate_report")]:
            try:
                import importlib
                mod = importlib.import_module(mod_path)
                if hasattr(mod, fn_name):
                    build_fn = getattr(mod, fn_name)
                    break
            except Exception as e:
                last_err = e
                continue
        if build_fn is None:
            print(f"Report Builder not found: {last_err}")
            return None
        payload = {"product": req.get_product(), "county": req.get_county(), "sector": req.get_sector(), "subcounties": req.get_subcounties(), "budget_kes": req.get_budget(), "business_model": req.get_business_model(), "analysis": analysis_data}
        return build_fn(payload)
    except Exception as e:
        print(f"Report Builder failed: {e}")
        return None
def _run_analysis(req: DetailedAnalysisRequest, session: Session):
    product = req.get_product()
    if not product:
        raise HTTPException(status_code=400, detail="Product is required. Example: product='coffee', county='Nyeri'")
    county = req.get_county()
    sector = req.get_sector()
    subcounties = req.get_subcounties()
    budget_kes = req.get_budget()
    business_model = req.get_business_model()
    now = datetime.utcnow()
    last_30_days = now - timedelta(days=30)
    last_90_days = now - timedelta(days=90)
    last_7_days = now - timedelta(days=7)
    county_filter = MarketMetric.county.ilike(f"%{county}%") if county.lower() not in ["kenya", "all", ""] else True
    subcounty_filter = True
    if subcounties and "All" not in subcounties:
        try:
            subcounty_filter = MarketMetric.subcounty.in_(subcounties)
        except Exception:
            subcounty_filter = True
    product_filter = MarketMetric.product.ilike(f"%{product}%")
    price_history_stmt = select(MarketMetric).where(product_filter, county_filter, subcounty_filter, MarketMetric.created_at >= last_90_days).order_by(MarketMetric.created_at.asc())
    price_history = session.exec(price_history_stmt).all()
    prices = [p.avg_price_kes for p in price_history if p.avg_price_kes is not None]
    data_source = "MarketMetric" if prices else "No live data"
    data_freshness = price_history[-1].created_at.isoformat() if price_history else None
    if price_history and (now - price_history[-1].created_at).days > 7:
        data_source = "MarketMetric (STALE >7 days)"
    if not prices:
        try:
            pd_rows = session.exec(select(PriceData).where(PriceData.product_name.ilike(f"%{product}%")).limit(20)).all()
            pd_prices = [_safe_float(getattr(p, "price", None)) for p in pd_rows]
            pd_prices = [x for x in pd_prices if x is not None]
            if pd_prices:
                prices = pd_prices
                data_source = "PriceData"
        except Exception:
            pass
    current_price = prices[-1] if prices else None
    avg_price_30d = statistics.mean(prices[-30:]) if len(prices) >= 30 else statistics.mean(prices) if prices else None
    price_trend = None
    if len(prices) >= 2:
        price_trend = "Rising" if prices[-1] > prices[0] * 1.05 else "Falling" if prices[-1] < prices[0] * 0.95 else "Stable"
    price_volatility = statistics.stdev(prices) if len(prices) > 1 else None
    forecast_90d = round(current_price * 1.03, 2) if price_trend == "Rising" and current_price is not None else current_price
    demand_stmt = select(MarketMetric).where(product_filter, county_filter, subcounty_filter, MarketMetric.created_at >= last_30_days)
    sector_data = session.exec(demand_stmt).all()
    demand_scores = [d.demand_score for d in sector_data if d.demand_score is not None]
    avg_demand_raw = statistics.mean(demand_scores) if demand_scores else None
    avg_demand = _demand_10(avg_demand_raw) if avg_demand_raw is not None else None
    is_estimated = False
    demand_level = "Unknown" if avg_demand is None else "Low" if avg_demand < 4 else "Medium" if avg_demand < 7 else "High"
    product_records = len(sector_data)
    seasonal_stmt = select(MarketMetric).where(product_filter, county_filter).order_by(MarketMetric.created_at.desc()).limit(12)
    seasonal_data = session.exec(seasonal_stmt).all()
    seasonality = None
    if len(seasonal_data) >= 6:
        first_avg = statistics.mean([_demand_10(d.demand_score) or 0 for d in seasonal_data[:3]])
        last_avg = statistics.mean([_demand_10(d.demand_score) or 0 for d in seasonal_data[-3:]])
        seasonality = "Peak Season" if first_avg > last_avg else "Off Season"
    competitor_stmt = select(MarketMetric.subcounty).where(product_filter, county_filter).distinct().limit(10)
    competitor_locations = session.exec(competitor_stmt).all()
    top_competitors = [c for c in competitor_locations if c][:5]
    supply_risk_keywords = ["shortage", "transport", "drought", "flood", "strike"]
    supply_candidates = session.exec(select(NewsArticle).where(NewsArticle.county.ilike(f"%{county}%"), NewsArticle.published_at >= last_30_days)).all()
    supply_news = [n for n in supply_candidates if product in ((n.title or "") + " " + (n.summary or "") + " " + (getattr(n, "content", "") or "")).lower() and any(k in ((n.title or "") + (n.summary or "")).lower() for k in supply_risk_keywords)]
    supply_chain_risk = "High" if len(supply_news) > 3 else "Medium" if len(supply_news) > 0 else "Low"
    if business_model == "Retail":
        distribution_channels = ["Dukas", "Supermarkets", "Open Markets"]
    elif business_model == "Wholesale":
        distribution_channels = ["Distributors", "Bulk Buyers", "Institutions"]
    else:
        distribution_channels = ["E-commerce", "Direct to Consumer"]
    estimated_cost_price = current_price * 0.75 if current_price is not None else None
    estimated_margin_percent = 25.0 if current_price is not None else None
    estimated_profit_per_unit = current_price - estimated_cost_price if current_price is not None and estimated_cost_price is not None else None
    news_candidates = session.exec(select(NewsArticle).where(NewsArticle.county.ilike(f"%{county}%"), NewsArticle.published_at >= last_30_days).order_by(NewsArticle.published_at.desc()).limit(50)).all()
    news = [n for n in news_candidates if product in ((n.title or "") + " " + (n.summary or "") + " " + (getattr(n, "content", "") or "")).lower()][:10]
    risk_keywords = ["ban", "shortage", "tax", "drought", "protest", "inflation", "disease", "policy"]
    risk_news = [n for n in news if any(k in ((n.title or "") + (n.summary or "")).lower() for k in risk_keywords)]
    risk_score = min(10, len(risk_news) * 2)
    social_candidates = session.exec(select(SocialMention).where(SocialMention.county.ilike(f"%{county}%"), SocialMention.created_at >= last_7_days).order_by(SocialMention.created_at.desc()).limit(100)).all()
    social = [s for s in social_candidates if product in ((getattr(s, "content", "") or "") + " " + (getattr(s, "author", "") or "")).lower()][:20]
    platforms = Counter([s.platform for s in social if s.platform])
    sentiment_score = 6.5 if social else None
    units_possible = int(budget_kes / current_price) if current_price is not None and budget_kes > 0 else 0
    estimated_revenue = units_possible * current_price if current_price is not None else 0
    estimated_profit = units_possible * estimated_profit_per_unit if estimated_profit_per_unit is not None else 0
    roi_percent = (estimated_profit / budget_kes * 100) if budget_kes > 0 and estimated_profit is not None else 0
    score = 0
    reasons = []
    if avg_demand is not None and avg_demand > 7:
        score += 3
        reasons.append(f"High demand for {product} in {county}")
    elif avg_demand is not None and avg_demand >= 6:
        score += 2
        reasons.append(f"Moderate demand for {product} in {county} ({avg_demand}/10)")
    if price_trend == "Rising":
        score += 2
        reasons.append(f"{product.capitalize()} prices trending up")
    if risk_score < 4:
        score += 2
        reasons.append("Low regulatory risk")
    if units_possible > 20:
        score += 2
        reasons.append("Budget sufficient for scale")
    if supply_chain_risk == "Low":
        score += 1
        reasons.append("Stable supply chain")
    if seasonality == "Peak Season":
        score += 1
        reasons.append("Currently peak season")
    if score >= 9:
        recommendation = "STRONG BUY - Enter Market Now"
    elif score >= 6:
        recommendation = "BUY - Good Opportunity"
    elif score >= 4:
        recommendation = "HOLD - Monitor 30 days"
    else:
        recommendation = "AVOID - High risk"
    if current_price is None:
        recommendation = "INSUFFICIENT DATA - No live price for this product in this county"
        reasons = [f"No live price for {product} in {county} in last 7 days. Upload real prices via /ingestion/upload-prices or wait for refresh."]
        score = 0
    result = {
        "status": "success",
        "timestamp": now.isoformat(),
        "data_source": data_source,
        "is_estimated": False,
        "data_freshness": data_freshness,
        "raw_query": str(req.query or req.q or req.topic or req.product or ""),
        "sources": {
            "price": {
                "source": "MarketMetric.avg_price_kes / PriceData.price" if prices else "No live data",
                "fetched_at": data_freshness,
                "records": len(prices),
            },
            "demand": {
                "source": "MarketMetric.demand_score",
                "records": product_records,
            },
            "news_risk": {
                "source": "NewsArticle from RSS: Business Daily, Nation, Citizen, Capital FM, KBC",
                "records": len(news),
                "urls": [getattr(n, "url", "") for n in risk_news[:3] if getattr(n, "url", "")],
            },
            "social": {
                "source": "SocialMention",
                "records": len(social),
            },
            "financials": {
                "source": "Calculated from live price + your budget - NOT a source",
                "formula": "cost = price*0.75, margin=25%, units=budget/price",
            },
        },
        "input_parameters": {
            "product": product,
            "county": county,
            "sector": sector,
            "subcounties": subcounties,
            "budget_kes": budget_kes,
            "business_model": business_model,
        },
        "market_overview": {
            "product": product,
            "sector": sector,
            "location": {"county": county, "subcounties": subcounties},
        },
        "current_price_kes": round(current_price, 2) if current_price is not None else None,
        "30_day_avg_kes": round(avg_price_30d, 2) if avg_price_30d is not None else None,
        "90_day_forecast_kes": forecast_90d,
        "price_trend": price_trend,
        "volatility": round(price_volatility, 2) if price_volatility is not None else None,
        "seasonality": seasonality,
        "demand_competition": {
            "demand_level": demand_level,
            "avg_demand_score": round(avg_demand, 2) if avg_demand is not None else None,
            "product_records_in_sector": product_records,
            "top_products_in_sector": [],
            "top_competitors": top_competitors,
        },
        "financials": {
            "budget_kes": budget_kes,
            "business_model": business_model,
            "estimated_cost_per_unit": round(estimated_cost_price, 2) if estimated_cost_price is not None else None,
            "estimated_margin_percent": estimated_margin_percent,
            "estimated_profit_per_unit": round(estimated_profit_per_unit, 2) if estimated_profit_per_unit is not None else None,
            "units_you_can_buy": units_possible,
            "estimated_monthly_revenue": round(estimated_revenue, 2),
            "estimated_monthly_profit": round(estimated_profit, 2),
            "estimated_roi_percent": round(roi_percent, 2),
        },
        "operations": {
            "recommended_distribution": distribution_channels,
            "supply_chain_risk": supply_chain_risk,
            "supply_risk_events": len(supply_news),
        },
        "risk_intelligence": {
            "risk_score_10": risk_score,
            "risk_level": "High" if risk_score > 6 else "Medium" if risk_score > 3 else "Low",
            "recent_risks": [
                {
                    "title": n.title,
                    "date": n.published_at.isoformat() if getattr(n, "published_at", None) else None,
                    "source": getattr(n, "source", ""),
                    "url": getattr(n, "url", ""),
                }
                for n in risk_news[:3]
            ],
        },
        "social_intelligence": {
            "mentions_7d": len(social),
            "platforms": dict(platforms),
            "sentiment_score_10": sentiment_score,
        },
        "final_verdict": {
            "overall_score_10": score if current_price is not None else None,
            "recommendation": recommendation,
            "key_reasons": reasons,
            "next_steps": [
                f"Source {product} suppliers in {county}",
                "Lock pricing for 30 days if trend is rising",
                "Monitor news for policy changes",
            ] if score >= 6 else [
                "Wait and re-evaluate in 30 days",
                "Test with smaller budget",
                f"Look at alternative products to {product}",
            ],
        },
    }
    return result
@api_router.post("/analyze")
def analyze_api(req: DetailedAnalysisRequest, session: Session = Depends(get_session)):
    try:
        _rollback(session)
        return _run_analysis(req, session)
    except Exception as e:
        _rollback(session)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
@router.post("/detailed")
def detailed_analysis(req: DetailedAnalysisRequest, session: Session = Depends(get_session)):
    try:
        _rollback(session)
        return _run_analysis(req, session)
    except Exception as e:
        _rollback(session)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
@router.post("/download-pdf")
def download_pdf(req: DetailedAnalysisRequest, session: Session = Depends(get_session)):
    if not HAS_REPORTLAB:
        raise HTTPException(status_code=503, detail="PDF export not available - reportlab not installed")
    _rollback(session)
    analysis_data = _run_analysis(req, session)
    result = _build_via_report_builder(analysis_data, req)
    if result is not None:
        if hasattr(result, "body") or hasattr(result, "status_code"):
            return result
        if isinstance(result, tuple) and len(result) == 2:
            buffer, filename = result
            buffer.seek(0)
            return StreamingResponse(buffer, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={filename}"})
        try:
            result.seek(0)
            fname = f"EvidLens_Report_{req.get_product()}_{req.get_county()}.pdf"
            return StreamingResponse(result, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={fname}"})
        except Exception:
            pass
    raise HTTPException(status_code=503, detail="Report Builder module not found - check _build_via_report_builder import paths")
@router.get("/trending")
def get_trending(scope: str = Query("kenya_wide"), county: str = Query("Kenya"), sector: str = Query(None), session: Session = Depends(get_session)):
    try:
        _rollback(session)
        scope_norm = (scope or "kenya_wide").lower().strip().replace("-", "_").replace(" ", "_")
        if scope_norm in ("my_markets", "markets", "my_market", "local"):
            scope_norm = "my_markets"
        elif scope_norm in ("my_competitors", "competitors", "competitor", "my_competitor"):
            scope_norm = "my_competitors"
        else:
            scope_norm = "kenya_wide"
        county_norm = (county or "Kenya").strip()
        county_lower = county_norm.lower()
        two_weeks_ago = datetime.utcnow() - timedelta(days=14)
        articles = session.exec(select(NewsArticle).where(NewsArticle.published_at >= two_weeks_ago).order_by(desc(NewsArticle.published_at)).limit(200)).all()
        TRUSTED_SOURCES = ["business daily", "standard", "capital fm", "capital business", "nation", "citizen digital", "kbc", "kenyans.co.ke", "central bank of kenya", "cbk", "capital markets authority", "nairobi securities exchange", "nse", "kenya revenue authority", "competition authority", "tenders.go.ke", "mygov"]
        KENYA_ENTITIES = ["kenya", "nairobi", "safaricom", "equity", "kcb", "co-operative bank", "absa kenya", "ncba", "kenya airways", "kenya power", "kengen", "eabl", "britam", "jubilee", "centum", "nse", "cbk", "kra", "cma"]
        CORPORATE_ACTIONS = ["tender", "procurement", "rfp", "contract award", "regulation", "regulatory", "gazette", "bill", "act", "directive", "compliance", "licence", "license", "policy", "tax", "finance bill", "interest rate", "inflation", "launches", "expands", "acquires", "merger", "partnership", "earnings", "profit", "results", "breach", "fraud", "strike", "shortage"]
        def is_kenya_corp(n, text: str) -> bool:
            t = (text or "").lower()
            source = (getattr(n, "source", "") or getattr(n, "publisher", "") or "").lower()
            url = (getattr(n, "url", "") or getattr(n, "source_url", "") or getattr(n, "link", "") or "").lower()
            if any(s in source or s in url for s in TRUSTED_SOURCES):
                return any(a in t for a in CORPORATE_ACTIONS)
            has_entity = any(e in t for e in KENYA_ENTITIES)
            has_action = any(a in t for a in CORPORATE_ACTIONS)
            return has_entity and has_action
        def classify(text: str) -> str:
            t = (text or "").lower()
            if any(k in t for k in ["tender", "procurement", "rfp", "contract award"]):
                return "TENDER"
            if any(k in t for k in ["cbk", "central bank", "capital markets", "gazette", "bill", "act", "compliance", "licence", "license", "directive", "kra", "competition authority"]):
                return "REGULATORY"
            if any(k in t for k in ["policy", "tax", "finance bill", "interest rate", "inflation", "parliament", "treasury"]):
                return "POLICY"
            if any(k in t for k in ["launches", "expands", "acquires", "merger", "partnership", "earnings", "profit", "results"]):
                return "COMPETITOR"
            if any(k in t for k in ["shortage", "strike", "breach", "fraud", "scam"]):
                return "RISK"
            return ""
        def impact_for(signal_type: str, text: str) -> str:
            t = (text or "").lower()
            if signal_type in ("REGULATORY", "TENDER"):
                return "HIGH"
            if any(k in t for k in ["ban", "tax", "breach", "fraud", "strike"]):
                return "HIGH"
            if signal_type in ("POLICY", "COMPETITOR"):
                return "MEDIUM"
            return "LOW"
        trending_list = []
        seen = set()
        for n in articles:
            title = (getattr(n, "title", "") or "").strip()
            if not title or title.lower() in seen:
                continue
            summary = getattr(n, "summary", "") or getattr(n, "content", "") or ""
            full = f"{title} {summary}"
            if not is_kenya_corp(n, full):
                continue
            signal_type = classify(full)
            if not signal_type:
                continue
            if sector:
                art_sector = (getattr(n, "sector", "") or "").lower()
                if art_sector and sector.lower() not in art_sector and art_sector not in sector.lower():
                    continue
            seen.add(title.lower())
            trending_list.append({"title": title, "signal_type": signal_type, "category": signal_type, "sector": getattr(n, "sector", "") or "", "county": getattr(n, "county", "") or "Kenya", "impact": impact_for(signal_type, full), "summary": summary[:280] if summary else "", "source": getattr(n, "source", "") or getattr(n, "publisher", "") or "Market Index", "url": getattr(n, "url", "") or getattr(n, "source_url", "") or getattr(n, "link", "") or "", "published_at": str(getattr(n, "published_at", "") or ""), "fetched_at": str(getattr(n, "published_at", "") or ""), "updated_at": str(getattr(n, "published_at", "") or ""), "source_count": 1, "confidence": "High" if getattr(n, "source", "") else "Medium", "_search_text": full.lower()})
            if len(trending_list) >= 100:
                break
        if scope_norm == "my_competitors":
            trending_list = [x for x in trending_list if x["signal_type"] == "COMPETITOR"]
        elif scope_norm == "my_markets":
            if county_lower not in ("kenya", "all", ""):
                filtered = []
                for x in trending_list:
                    art_county = (x.get("county") or "").lower()
                    txt = x.get("_search_text") or ""
                    if art_county == county_lower or county_lower in txt:
                        filtered.append(x)
                    elif art_county in ("kenya", "") and county_lower in txt:
                        filtered.append(x)
                trending_list = filtered
        for x in trending_list:
            x.pop("_search_text", None)
        return {"trending": trending_list[:20], "scope": scope_norm, "county": county_norm}
    except Exception as e:
        print(f"trending failed {e}")
        _rollback(session)
        return {"trending": [], "scope": scope_norm if 'scope_norm' in locals() else "kenya_wide", "county": county if 'county' in locals() else "Kenya"}
@router.get("/search")
def search_insights(q: str = Query("", min_length=0), county: str = Query(None), sector: str = Query(None), min_demand: float = Query(0), session: Session = Depends(get_session)):
    try:
        _rollback(session)
        if not q and not county and not sector:
            return {"results": [], "total": 0}
        stmt = select(MarketMetric)
        filters = []
        if q:
            search_term = f"%{q}%"
            filters.append(or_(MarketMetric.product.ilike(search_term), MarketMetric.county.ilike(search_term), MarketMetric.sector.ilike(search_term)))
        if county:
            filters.append(MarketMetric.county == county)
        if sector:
            filters.append(MarketMetric.sector == sector)
        if min_demand > 0:
            filters.append(MarketMetric.demand_score >= (min_demand * 10 if min_demand <= 10 else min_demand))
        if filters:
            stmt = stmt.where(*filters)
        days_old = func.julianday("now") - func.julianday(MarketMetric.created_at)
        recency_score = func.max(0, 30 - days_old)
        relevance = (MarketMetric.demand_score * 0.5) + (recency_score * 0.3)
        stmt = stmt.order_by(desc(relevance)).limit(50)
        results = session.exec(stmt).all()
        formatted = []
        for r in results:
            price = _safe_float(r.avg_price_kes)
            demand = _demand_10(r.demand_score)
            formatted.append({"id": r.id, "product": r.product, "county": r.county, "sector": r.sector, "current_price_kes": price, "avg_price_kes": price, "price": price, "demand_score": demand, "timestamp": r.created_at, "snippet": f"{r.product} in {r.sector} @ {r.county} - Demand {demand if demand is not None else '—'}/10, Avg KES {price if price is not None else '—'}"})
        if not formatted and q:
            like = f"%{q}%"
            prices = session.exec(select(PriceData).where(PriceData.product_name.ilike(like)).limit(5)).all()
            for p in prices:
                p_price = _safe_float(getattr(p, "price", None))
                formatted.append({"id": p.id + 10000, "product": getattr(p, "product_name", ""), "county": getattr(p, "county", ""), "snippet": f"Price: {getattr(p, 'product_name', '')} KES {p_price if p_price is not None else '—'} in {getattr(p, 'county', '')}", "demand_score": None, "current_price_kes": p_price, "avg_price_kes": p_price, "price": p_price})
        return {"results": formatted[:50], "total": len(formatted)}
    except Exception as e:
        print(f"search failed {e}")
        _rollback(session)
        return {"results": [], "total": 0}
@router.get("/{insight_id}")
def get_insight(insight_id: int, db: Session = Depends(get_db)):
    try:
        _rollback(db)
        m = db.get(MarketMetric, insight_id)
        if not m:
            try:
                m = db.get(PriceData, insight_id - 10000)
            except Exception:
                m = None
        if not m:
            return {"id": insight_id, "detail": "Not found"}
        return {"id": insight_id, "data": m}
    except Exception as e:
        print(f"get_insight failed {e}")
        _rollback(db)
        return {"id": insight_id, "detail": "Not found"}
