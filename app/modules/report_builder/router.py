import os
import time
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select, desc
from pydantic import BaseModel
from sqlalchemy import text

from app.modules.auth.dependencies import get_current_user_optional
from app.core.models import Report, ReportType, ReportFormat, ReportStatus, User, UserSubscription
from app.core.db import get_session as get_db, engine
from app.core import billing

try:
    from .service import generate_report_pdf_file
    from .service import generate_market_report_excel
except ImportError:
    from .service import generate_market_report_pdf_file as generate_report_pdf_file
    from .service import generate_market_report_excel

try:
    from .products import REPORT_TYPES, reportProducts
    from .service import build_report_from_feedback, get_demo_report
except Exception:
    REPORT_TYPES = {}
    reportProducts = []
    build_report_from_feedback = None
    get_demo_report = None

router = APIRouter(prefix="/reports", tags=["Report Builder"])
templates = Jinja2Templates(directory="app/templates")
UTC = timezone.utc
logger = logging.getLogger("evidlens.reports")

ADMIN_USER_IDS = [1]
_RATE: Dict[int, list] = {}

# --- FIX: Feedback cache - 1 Google fetch serves all 6 types ---
_FEEDBACK_CACHE: Dict[str, tuple] = {}
FEEDBACK_TTL = 900  # 15 minutes

def _get_cached_feedback(db, q, country, language):
    key = f"{(q or '').lower().strip()}|{country}|{language}"
    now = time.time()
    if key in _FEEDBACK_CACHE:
        ts, data = _FEEDBACK_CACHE[key]
        if now - ts < FEEDBACK_TTL:
            logger.info(f"feedback cache HIT for {key} - no Google fetch")
            return data
    feedback = []
    try:
        from app.modules.consumer_voice.router import get_combined_feedback
        try:
            feedback = get_combined_feedback(db, None, None, q, country=country, language=language)
        except TypeError:
            try:
                feedback = get_combined_feedback(db, q, country=country, language=language)
            except TypeError:
                feedback = get_combined_feedback(q=q, country=country, language=language)
        if feedback is None:
            feedback = []
    except Exception as e:
        logger.warning(f"intelligence view feedback failed: {e}")
        feedback = []
    # Only cache non-empty - never cache a 429 empty result
    if feedback:
        _FEEDBACK_CACHE[key] = (now, feedback)
    return feedback

# --- FIX: Type-specific sections - forces 6 types to differ ---
TYPE_SECTIONS = {
    "executive": [
        {"heading": "Executive Summary", "key": "summary"},
        {"heading": "Key Decisions", "key": "decisions"},
        {"heading": "What To Do Next", "key": "actions"},
    ],
    "market": [
        {"heading": "Market Size & Demand", "key": "market_size"},
        {"heading": "Price & Supply", "key": "prices"},
        {"heading": "Market Opportunities", "key": "opportunities"},
    ],
    "brand": [
        {"heading": "Consumer Sentiment", "key": "sentiment"},
        {"heading": "Consumer Complaints & Praise", "key": "consumer_voice"},
        {"heading": "Brand Perception", "key": "brand"},
    ],
    "competitive": [
        {"heading": "Competitor Map", "key": "competitors"},
        {"heading": "Competitor Strengths / Weaknesses", "key": "competitor_swot"},
        {"heading": "Your Competitive Edge", "key": "edge"},
    ],
    "policy": [
        {"heading": "Policy & Regulation Changes", "key": "policy"},
        {"heading": "Compliance Requirements", "key": "compliance"},
        {"heading": "Policy Impact On You", "key": "policy_impact"},
    ],
    "risk": [
        {"heading": "Risks & Early Warnings", "key": "risks"},
        {"heading": "Risk Severity", "key": "severity"},
        {"heading": "Mitigation", "key": "mitigation"},
    ],
}

def _wid_for(request=None, user=None) -> str:
    try:
        from app.core.workspace_context import get_current_workspace_id
        return str(get_current_workspace_id(request, user) or "public")
    except Exception:
        return "public"

def _workspace_clause_for_report(wid: str):
    if not wid or str(wid) == "public":
        return None
    col = getattr(Report, "workspace_id", None)
    if col is None:
        col = getattr(Report, "tenant_id", None)
    if col is None:
        return None
    try:
        from sqlalchemy import or_
        return or_(col == str(wid), col == "default", col == "public", col.is_(None), col == "")
    except Exception:
        return col == str(wid)

def _effective_plan(db: Session, user_id: int, request=None, user=None) -> str:
    wid = _wid_for(request, user)
    if wid and str(wid) != "public":
        try:
            from app.core.models import Workspace
            ws = db.exec(select(Workspace).where(Workspace.id == int(wid))).first() if str(wid).isdigit() else db.exec(select(Workspace).where(Workspace.id == wid)).first()
            if ws is not None:
                for attr in ("plan_code", "plan", "subscription_plan"):
                    v = getattr(ws, attr, None)
                    if v:
                        return str(v)
                owner_id = getattr(ws, "owner_id", None) or getattr(ws, "user_id", None) or getattr(ws, "created_by", None)
                if owner_id:
                    return _personal_plan(db, int(owner_id))
        except Exception:
            pass
        return "Pro"
    return _personal_plan(db, user_id)

def _personal_plan(db: Session, user_id: int) -> str:
    try:
        sub = db.exec(select(UserSubscription).where(UserSubscription.user_id == user_id, UserSubscription.status == "active")).first()
        if sub is not None:
            plan_code = getattr(sub, "plan_code", None)
            if plan_code:
                return str(plan_code)
            plan_field = getattr(sub, "plan", None)
            if plan_field:
                return str(plan_field)
            return "Trial"
    except Exception as e:
        logger.warning(f"plan failed {e}")
        try:
            db.rollback()
        except Exception:
            pass
    return "Trial"

SERIES_MAP = {
    "EXEC_BRIEF": "ExecBrief",
    "MARKET_FEASIBILITY": "MarketIntelligence",
    "INDUSTRY_OUTLOOK": "IndustryOutlook",
    "SECTOR_PULSE": "SectorPulse",
    "CONSUMER_ANALYSIS": "ConsumerInsights",
    "PRODUCT_WATCH": "ProductWatch",
    "INVESTOR_PITCH": "InvestorPitch",
    "BUSINESS_PLAN": "BusinessPlan",
    "KRA_TAX": "KRATax",
}

# FIXED: risk was missing, and risk mapped to market
INTEL_MAP = {
    "EXEC_BRIEF": "executive",
    "MARKET_FEASIBILITY": "market",
    "INDUSTRY_OUTLOOK": "market",
    "SECTOR_PULSE": "market",
    "CONSUMER_ANALYSIS": "brand",
    "PRODUCT_WATCH": "competitive",
    "INVESTOR_PITCH": "executive",
    "BUSINESS_PLAN": "market",
    "KRA_TAX": "policy",
    "RISK": "risk",
    "EXECUTIVE": "executive",
    "MARKET": "market",
    "BRAND": "brand",
    "COMPETITIVE": "competitive",
    "POLICY": "policy",
}
INTEL_TO_LEGACY = {
    "executive": "EXEC_BRIEF",
    "market": "MARKET_FEASIBILITY",
    "brand": "CONSUMER_ANALYSIS",
    "competitive": "PRODUCT_WATCH",
    "policy": "KRA_TAX",
    "risk": "RISK",
}

CURATED_FUNDERS = [
    {"name": "Equity Bank - SME Loan", "type": "Bank", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 5000000, "interest_rate": 14.0, "rating": 4.5, "requirements": "ID, Business registration, 6 months statements", "apply_link": "https://equitygroupholdings.com/ke/borrow/"},
    {"name": "KCB Bank - Biashara Loan", "type": "Bank", "sector": "All Sectors", "county": "All Counties", "min_amount": 100000, "max_amount": 10000000, "interest_rate": 13.5, "rating": 4.5, "requirements": "ID, KCB account, M-Pesa statements", "apply_link": "https://ke.kcbgroup.com/for-business/borrow"},
    {"name": "Co-operative Bank - MSME Loan", "type": "Bank", "sector": "Agriculture, Retail", "county": "All Counties", "min_amount": 50000, "max_amount": 3000000, "interest_rate": 14.0, "rating": 4.2, "requirements": "ID, Business registration, 6 months statements", "apply_link": "https://www.co-opbank.co.ke/business-banking/"},
    {"name": "Family Bank - Biashara Boost", "type": "Bank", "sector": "Retail, Services", "county": "All Counties", "min_amount": 30000, "max_amount": 2000000, "interest_rate": 15.0, "rating": 4.0, "requirements": "ID, Business registration", "apply_link": "https://familybank.co.ke/"},
    {"name": "Stima SACCO - Business Loan", "type": "SACCO", "sector": "All Sectors", "county": "All Counties", "min_amount": 50000, "max_amount": 5000000, "interest_rate": 12.0, "rating": 4.3, "requirements": "SACCO membership 6 months, 3x savings", "apply_link": "https://www.stima-sacco.com/"},
    {"name": "Youth Fund", "type": "Grant / Government", "sector": "Youth-led Businesses", "county": "All Counties", "min_amount": 50000, "max_amount": 500000, "interest_rate": 0.0, "rating": 4.0, "requirements": "Age 18-35, ID, group or business registration", "apply_link": "https://www.youthfund.go.ke/"},
    {"name": "Uwezo Fund", "type": "Grant / Government", "sector": "Women, Youth, PWD Groups", "county": "All Counties", "min_amount": 50000, "max_amount": 500000, "interest_rate": 0.0, "rating": 4.0, "requirements": "Registered group, ID, minutes", "apply_link": "https://www.uwezofund.go.ke/"},
    {"name": "Hustler Fund - Business", "type": "Government Loan", "sector": "Micro Businesses", "county": "All Counties", "min_amount": 500, "max_amount": 50000, "interest_rate": 8.0, "rating": 3.8, "requirements": "ID, phone, *254#", "apply_link": "https://www.hustlerfund.go.ke/"},
]

def _soft_rate_check(user_id: int):
    now = time.time()
    lst = _RATE.get(user_id, [])
    lst = [t for t in lst if now - t < 60]
    lst.append(now)
    _RATE[user_id] = lst
    if len(lst) > 20:
        raise HTTPException(status_code=429, detail="Too many reports. Wait 60 seconds and try again.")

def audit(request: Request, user_id: int, action: str, report_id: int = None):
    try:
        ip = request.client.host if request.client else "unknown"
        ua = (request.headers.get("user-agent", "") or "")[:500]
        with engine.connect() as conn:
            conn.execute(text("INSERT INTO audit_logs (user_id, action, report_id, ip, user_agent) VALUES (:u, :a, :r, :ip, :ua)"), {"u": user_id, "a": action, "r": report_id, "ip": ip, "ua": ua})
            conn.commit()
    except Exception as e:
        logger.warning(f"audit skipped: {e}")

class GenerateReportRequest(BaseModel):
    query: Optional[str] = None
    title: Optional[str] = None
    sector: Optional[str] = None
    country: str = "Kenya"
    county: Optional[str] = None
    sub_county: Optional[str] = None
    ward: Optional[str] = None
    town: Optional[str] = None
    budget: Optional[str] = None
    report_type: Optional[str] = "MARKET_FEASIBILITY"
    format: Optional[str] = "PDF"
    def get_query(self):
        if self.query is not None and self.query.strip() != "":
            return self.query.strip()
        if self.title is not None and self.title.strip() != "":
            return self.title.strip()
        return "general market analysis"
    def get_sector(self):
        if self.sector is not None and self.sector.strip() != "":
            return self.sector.strip()
        return "Agriculture"
    def get_report_type_str(self):
        u = (self.report_type or "").upper().strip()
        explicit = {
            "EXEC_BRIEF": "EXEC_BRIEF", "EXEC": "EXEC_BRIEF", "BRIEF": "EXEC_BRIEF",
            "BUSINESS_BRIEF": "EXEC_BRIEF", "BUSINESS_BRIEFS": "EXEC_BRIEF",
            "CONSUMER_ANALYSIS": "CONSUMER_ANALYSIS", "CONSUMER": "CONSUMER_ANALYSIS",
            "CONSUMER_INSIGHTS": "CONSUMER_ANALYSIS",
            "INDUSTRY_OUTLOOK": "INDUSTRY_OUTLOOK", "INDUSTRY": "INDUSTRY_OUTLOOK",
            "SECTOR_PULSE": "SECTOR_PULSE", "PULSE": "SECTOR_PULSE",
            "PRODUCT_WATCH": "PRODUCT_WATCH", "PRODUCT": "PRODUCT_WATCH",
            "INVESTOR_PITCH": "INVESTOR_PITCH", "INVESTOR": "INVESTOR_PITCH",
            "KRA_TAX": "KRA_TAX", "KRA": "KRA_TAX", "TAX": "KRA_TAX",
            "BUSINESS_PLAN": "BUSINESS_PLAN",
            "MARKET_FEASIBILITY": "MARKET_FEASIBILITY",
        }
        if u in explicit and u != "MARKET_FEASIBILITY":
            return explicit[u]
        if "EXEC" in u or "BRIEF" in u:
            return "EXEC_BRIEF"
        if "CONSUMER" in u or "INSIGHT" in u:
            return "CONSUMER_ANALYSIS"
        if "INDUSTRY" in u or "OUTLOOK" in u:
            return "INDUSTRY_OUTLOOK"
        if "PULSE" in u:
            return "SECTOR_PULSE"
        if "PRODUCT" in u or "WATCH" in u:
            return "PRODUCT_WATCH"
        if "INVESTOR" in u or "PITCH" in u:
            return "INVESTOR_PITCH"
        if "KRA" in u or "TAX" in u:
            return "KRA_TAX"
        if "BUSINESS_PLAN" in u or "BANK" in u or "LOAN" in u:
            return "BUSINESS_PLAN"
        s = f"{self.query or ''} {self.title or ''} {self.sector or ''}".lower()
        if any(k in s for k in ["ceo", "board", "c-suite", "executive", "business brief", "brief"]):
            return "EXEC_BRIEF"
        if any(k in s for k in ["sector pulse", "pulse", "bulletin", "quarterly", "periodic", "monitoring"]):
            return "SECTOR_PULSE"
        if "industry outlook" in s or "annual industry" in s:
            return "INDUSTRY_OUTLOOK"
        if "consumer insights" in s or "consumer" in s or "customer" in s or "brand awareness" in s or "satisfaction" in s or "loyalty" in s or "segmentation" in s or "journey" in s or "behaviour" in s or "behavior" in s:
            return "CONSUMER_ANALYSIS"
        if "product watch" in s or "product" in s or "packaging" in s or "lifecycle" in s:
            return "PRODUCT_WATCH"
        if "market intelligence" in s:
            return "MARKET_FEASIBILITY"
        if any(k in s for k in ["industry", "sector performance", "market landscape", "market entry", "market size", "market dynamics", "market share", "competitive intelligence", "supply", "demand", "emerging market"]):
            return "INDUSTRY_OUTLOOK"
        if "kra" in s or "tax" in s or "etim" in s:
            return "KRA_TAX"
        if "investor" in s or "investment" in s:
            return "INVESTOR_PITCH"
        if "business plan" in s or "bank" in s or "loan" in s or "feasibility" in s or "swot" in s or "benchmark" in s or "strategic" in s:
            return "BUSINESS_PLAN"
        return "MARKET_FEASIBILITY"
    def get_format_str(self):
        f = (self.format or "").upper()
        if "EXCEL" in f or "XLSX" in f:
            return "excel"
        return "pdf"

def _as_aware(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt

def get_user_plan(db: Session, user_id: int, request=None, user=None) -> str:
    return _effective_plan(db, user_id, request=request, user=user)

def _is_admin(user_id: int, db: Session = None) -> bool:
    if user_id in ADMIN_USER_IDS:
        return True
    if db is not None:
        try:
            u = db.exec(select(User).where(User.id == user_id)).first()
            if u is not None:
                if getattr(u, "is_admin", False):
                    return True
                if getattr(u, "role", "") in ("admin", "superadmin"):
                    return True
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
    return False

def check_plan_access(plan_name: str, user_id: int, db: Session) -> bool:
    if _is_admin(user_id, db):
        return True
    try:
        allowed = billing.PLAN_MODULES.get(plan_name, billing.PLAN_MODULES["Trial"])
        if "Report Builder" in allowed:
            return True
        return False
    except Exception:
        return True

def resolve_user_id(request: Request, current_user=None) -> int:
    if current_user is not None and getattr(current_user, "id", None):
        return int(current_user.id)
    st = getattr(request.state, "user", None)
    if st is not None and getattr(st, "id", None):
        return int(st.id)
    raise HTTPException(status_code=401, detail="Please log in to generate or view reports")

def _get_report_or_404(db: Session, report_id: int, user_id: int, request=None, user=None):
    if _is_admin(user_id, db):
        r = db.exec(select(Report).where(Report.id == report_id)).first()
    else:
        r = db.exec(select(Report).where(Report.id == report_id, Report.user_id == user_id)).first()
        if not r:
            wid = _wid_for(request, user)
            if wid and str(wid) != "public":
                clause = _workspace_clause_for_report(wid)
                stmt = select(Report).where(Report.id == report_id)
                if clause is not None:
                    stmt = stmt.where(clause)
                r = db.exec(stmt).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    return r

@router.get("/", response_class=HTMLResponse)
async def reports_page(request: Request, current_user=Depends(get_current_user_optional)):
    return templates.TemplateResponse("reports.html", {"request": request, "current_user": current_user, "user": current_user})

@router.get("/funding", response_class=HTMLResponse)
async def funding_page(request: Request, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    funders = CURATED_FUNDERS
    counties = sorted(set([f["county"] for f in funders if f.get("county")]))
    return templates.TemplateResponse("reports_funding.html", {"request": request, "current_user": current_user, "user": current_user, "companies": funders, "funders": funders, "counties": counties, "has_data": True})

@router.get("/view", response_class=HTMLResponse)
async def intelligence_report_view(
    request: Request,
    type: str = Query("market"),
    q: str = Query("Coffee"),
    country: str = Query("KE"),
    language: str = Query("all"),
    demo: int = Query(0),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user_optional),
):
    raw = (type or "market").strip()
    if raw.upper() in INTEL_MAP:
        report_type = INTEL_MAP[raw.upper()]
        legacy_type = raw.upper()
    elif raw.lower() in REPORT_TYPES:
        report_type = raw.lower()
        legacy_type = INTEL_TO_LEGACY.get(report_type, "MARKET_FEASIBILITY")
    else:
        report_type = "market"
        legacy_type = "MARKET_FEASIBILITY"
    if demo and get_demo_report:
        report = get_demo_report(report_type)
        if q and q.lower() != "coffee":
            report = dict(report)
            report["title"] = f"{q.title()} - {REPORT_TYPES.get(report_type, {}).get('label', '')}"
    elif build_report_from_feedback:
        # FIXED: cached feedback - 1 Google fetch for all 6 types
        feedback = _get_cached_feedback(db, q, country, language)
        report = build_report_from_feedback(feedback, q=q, country=country, language=language, report_type=report_type)
    else:
        raise HTTPException(status_code=500, detail="Report design system not installed: missing report_builder/products.py and service.py")
    # FIXED: force type-specific sections so 6 types cannot be identical
    if isinstance(report, dict):
        report["report_type_label"] = report_type.upper()
        report["type_sections"] = TYPE_SECTIONS.get(report_type, TYPE_SECTIONS["market"])
        report["type_headings"] = [s["heading"] for s in TYPE_SECTIONS.get(report_type, TYPE_SECTIONS["market"])]
        # If service returned generic sections, tag them with this type so template can branch
        if "sections" in report and isinstance(report.get("sections"), list):
            wanted = {s["heading"] for s in TYPE_SECTIONS.get(report_type, [])}
            filtered = [s for s in report["sections"] if s.get("heading") in wanted or s.get("key") in {x["key"] for x in TYPE_SECTIONS.get(report_type, [])}]
            if filtered:
                report["sections"] = filtered
    type_meta = REPORT_TYPES.get(report_type, REPORT_TYPES.get("market", {})) if REPORT_TYPES else {}
    return templates.TemplateResponse(
        "reports/evidlens_report.html",
        {
            "request": request,
            "report": report,
            "reportType": report_type,
            "legacyType": legacy_type,
            "products": reportProducts,
            "typeMeta": type_meta,
            "current_user": current_user,
            "user": current_user,
            "q": q,
            "country": country,
            "language": language,
            "demo": demo,
        },
    )

@router.get("/templates/intelligence")
def get_intelligence_templates():
    return {"templates": reportProducts, "map": INTEL_MAP}

@router.post("/generate")
def generate_report(request: Request, req: GenerateReportRequest, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    user_id = resolve_user_id(request, current_user)
    _soft_rate_check(user_id)
    plan_name = get_user_plan(db, user_id, request=request, user=current_user)
    if not check_plan_access(plan_name, user_id, db):
        raise HTTPException(status_code=402, detail=f"Report Builder locked. Plan {plan_name} does not include Report Builder. Upgrade to Pro KES 5000")
    q = req.get_query()
    sec = req.get_sector()
    rtype_str = req.get_report_type_str()
    fmt_str = req.get_format_str()
    location_str = req.town or req.ward or req.sub_county or req.county or req.country
    wid = _wid_for(request, current_user)
    tenant_id = str(wid) if wid and str(wid) != "public" else f"user-{user_id}"
    report = Report(user_id=user_id, title=f"{rtype_str} - {q} @ {location_str}", report_type=rtype_str, format=fmt_str, query=q, sector=sec, country=req.country, county=req.county, sub_county=req.sub_county, ward=req.ward, town=req.town, status="GENERATING", is_branded=(plan_name != "Trial"))
    try:
        if hasattr(report, "tenant_id"):
            report.tenant_id = tenant_id
        if hasattr(report, "workspace_id"):
            report.workspace_id = tenant_id if wid and str(wid) != "public" else None
    except Exception:
        pass
    try:
        db.add(report)
        db.commit()
        db.refresh(report)
    except Exception as e:
        try:
            db.rollback()
        except Exception:
            pass
        logger.exception(f"Report DB save failed: {e}")
        raise HTTPException(status_code=500, detail="Could not save report. Please try again.")
    audit(request, user_id, "REPORT_GENERATE", report.id)
    try:
        if fmt_str == "pdf":
            try:
                filepath = generate_report_pdf_file(rtype_str, q, sec, req.country, req.county, req.sub_county, req.ward, req.town, req.budget, plan_name)
            except TypeError:
                filepath = generate_report_pdf_file(q=q, sector=sec, country=req.country, county=req.county, sub_county=req.sub_county, ward=req.ward, town=req.town, budget=req.budget, plan_name=plan_name)
        else:
            result = generate_market_report_excel(db, sec, req.country, req.county, req.sub_county, req.ward, req.town, q)
            if isinstance(result, (bytes, bytearray)):
                os.makedirs("app/static/reports", exist_ok=True)
                series = SERIES_MAP.get(rtype_str, "MarketIntelligence")
                safe_q = "".join(c for c in q.replace(" ", "") if c.isalnum() or c in "-_")[:40] or "Kenya"
                geo = "".join(c for c in (location_str or "Kenya").replace(" ", "") if c.isalnum() or c in "-_")[:40] or "Kenya"
                year = datetime.now().strftime("%Y")
                filepath = f"app/static/reports/EvidLens_{series}_{safe_q}_{geo}_{year}_v1.0.xlsx"
                with open(filepath, "wb") as f:
                    f.write(bytes(result))
            else:
                filepath = result
        if not filepath:
            raise Exception("Generator returned no file")
        if not os.path.exists(str(filepath)):
            if not str(filepath).startswith("s3://"):
                raise Exception("Generator returned no file")
        report.file_path = str(filepath)
        try:
            report.file_size_kb = os.path.getsize(str(filepath)) // 1024 if os.path.exists(str(filepath)) else 0
        except Exception:
            report.file_size_kb = 0
        report.status = "READY"
        report.error_message = None
        if report.is_branded:
            report.expires_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=30)
        else:
            report.expires_at = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=7)
        db.add(report)
        db.commit()
        audit(request, user_id, "REPORT_READY", report.id)
        return {"report_id": report.id, "status": "READY", "plan": plan_name, "file_size_kb": report.file_size_kb, "message": f"Report {report.id} READY"}
    except Exception as e:
        logger.exception(f"Report generation failed: {e}")
        try:
            report.status = "FAILED"
            report.error_message = str(e)[:1000]
            db.add(report)
            db.commit()
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
        audit(request, user_id, "REPORT_FAILED", report.id)
        return {"report_id": report.id, "status": "FAILED", "error": "Report generation failed. Please try again."}

@router.get("/status/{report_id}")
def report_status(request: Request, report_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    user_id = resolve_user_id(request, current_user)
    r = _get_report_or_404(db, report_id, user_id, request=request, user=current_user)
    return {"report_id": r.id, "status": str(r.status), "title": r.title, "file_path": r.file_path, "error": getattr(r, "error_message", None), "file_size_kb": r.file_size_kb, "created_at": r.created_at}

@router.get("/download/{report_id}")
def download_report(request: Request, report_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    user_id = resolve_user_id(request, current_user)
    r = _get_report_or_404(db, report_id, user_id, request=request, user=current_user)
    if str(r.file_path or "").startswith("s3://"):
        raise HTTPException(status_code=400, detail="Report stored in S3. Local copy missing. Re-generate.")
    if r.file_path and os.path.exists(r.file_path):
        if str(r.status) != "READY":
            r.status = "READY"
            try:
                db.commit()
            except Exception:
                pass
    else:
        if str(r.status) == "FAILED":
            raise HTTPException(status_code=400, detail="Report FAILED. Please regenerate.")
        raise HTTPException(status_code=400, detail=f"Report not ready yet. Status: {r.status}. Try /reports/status/{report_id}")
    exp = _as_aware(getattr(r, "expires_at", None))
    if exp is not None and exp < datetime.now(UTC):
        r.status = "EXPIRED"
        try:
            db.commit()
        except Exception:
            pass
        raise HTTPException(status_code=410, detail="Report expired")
    try:
        r.download_count = (r.download_count or 0) + 1
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    audit(request, user_id, "REPORT_DOWNLOAD", report_id)
    if str(r.format) == "pdf":
        mt = "application/pdf"
    else:
        mt = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return FileResponse(r.file_path, filename=os.path.basename(r.file_path), media_type=mt)

@router.get("/list")
def list_reports(request: Request, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    user_id = resolve_user_id(request, current_user)
    if _is_admin(user_id, db):
        rows = list(db.exec(select(Report).order_by(desc(Report.created_at)).limit(50)))
    else:
        rows = list(db.exec(select(Report).where(Report.user_id == user_id).order_by(desc(Report.created_at)).limit(50)))
        wid = _wid_for(request, current_user)
        if wid and str(wid) != "public":
            clause = _workspace_clause_for_report(wid)
            if clause is not None:
                ws_rows = list(db.exec(select(Report).where(clause).order_by(desc(Report.created_at)).limit(50)))
                seen = {r.id for r in rows}
                for r in ws_rows:
                    if r.id not in seen:
                        rows.append(r)
                        seen.add(r.id)
                rows = sorted(rows, key=lambda r: r.created_at or datetime.min, reverse=True)[:50]
    out = []
    for r in rows:
        out.append({"id": r.id, "title": r.title, "type": str(r.report_type), "report_type": str(r.report_type), "format": str(r.format), "status": str(r.status), "created_at": r.created_at, "downloads": r.download_count, "download_count": r.download_count, "location": r.town or r.ward or r.sub_county or r.county or r.country, "is_branded": r.is_branded, "file_path": r.file_path, "file_size_kb": r.file_size_kb, "error": getattr(r, "error_message", None), "error_message": getattr(r, "error_message", None), "query": r.query, "sector": r.sector, "county": r.county})
    return {"reports": out}

@router.delete("/{report_id}")
def delete_report(request: Request, report_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    user_id = resolve_user_id(request, current_user)
    r = _get_report_or_404(db, report_id, user_id, request=request, user=current_user)
    try:
        if r.file_path and os.path.exists(r.file_path):
            os.remove(r.file_path)
    except Exception as e:
        logger.warning(f"delete file failed {e}")
    audit(request, user_id, "REPORT_DELETE", report_id)
    db.delete(r)
    db.commit()
    return {"ok": True, "deleted": report_id}

@router.post("/cleanup-stuck")
def cleanup_stuck(request: Request, db: Session = Depends(get_db), current_user=Depends(get_current_user_optional)):
    user_id = resolve_user_id(request, current_user)
    if _is_admin(user_id, db):
        rows = list(db.exec(select(Report).where(Report.status == "GENERATING")))
    else:
        rows = list(db.exec(select(Report).where(Report.status == "GENERATING", Report.user_id == user_id)))
        wid = _wid_for(request, current_user)
        if wid and str(wid) != "public":
            clause = _workspace_clause_for_report(wid)
            if clause is not None:
                ws_rows = list(db.exec(select(Report).where(Report.status == "GENERATING").where(clause)))
                seen = {r.id for r in rows}
                for r in ws_rows:
                    if r.id not in seen:
                        rows.append(r)
                        seen.add(r.id)
    fixed = 0
    for r in rows:
        r.status = "FAILED"
        r.error_message = "Stuck GENERATING - regenerate with new synchronous version"
        db.add(r)
        fixed = fixed + 1
    if fixed:
        db.commit()
    return {"ok": True, "fixed": fixed}

@router.get("/templates")
def get_templates():
    return {"templates": [
        {"type": "EXEC_BRIEF", "name": "Executive Intelligence Brief", "series": "EvidLens Business Briefs", "pages": "4-8", "premium": False, "audience": "C-Suite / Board", "template": "Executive Brief"},
        {"type": "MARKET_FEASIBILITY", "name": "Market Intelligence / Comprehensive Research Report", "series": "EvidLens Market Intelligence", "pages": "40-120", "premium": False, "audience": "Strategy / Investment teams", "template": "Comprehensive - 16 chapters"},
        {"type": "INDUSTRY_OUTLOOK", "name": "Industry Outlook / Annual Industry Report", "series": "EvidLens Industry Outlook", "pages": "40-120", "premium": True, "audience": "Strategy / Investment / Public", "template": "Template 04 - 14 chapters"},
        {"type": "SECTOR_PULSE", "name": "Sector Pulse / Market Intelligence Bulletin", "series": "EvidLens Sector Pulse", "pages": "8-15", "premium": False, "audience": "Periodic monitoring", "template": "Short Industry Outlook"},
        {"type": "CONSUMER_ANALYSIS", "name": "Consumer Insights Report", "series": "EvidLens Consumer Insights", "pages": "20-60", "premium": True, "audience": "Marketing / Product / Strategy", "template": "Template 05 - 9 chapters"},
        {"type": "PRODUCT_WATCH", "name": "Product Intelligence Report", "series": "EvidLens Product Watch", "pages": "15-40", "premium": True, "audience": "Product / Brand", "template": "Product-focused Comprehensive"},
        {"type": "INVESTOR_PITCH", "name": "Investment Opportunity Report", "series": "EvidLens Market Intelligence", "pages": "15-30", "premium": True, "audience": "Investors", "template": "Comprehensive - Investment"},
        {"type": "BUSINESS_PLAN", "name": "Business Feasibility / Business Plan - Bank Loan Pack", "series": "EvidLens Market Intelligence", "pages": "20-40", "premium": True, "audience": "Business Owner / Bank", "template": "Comprehensive - Business"},
        {"type": "KRA_TAX", "name": "KRA Tax / Compliance Report", "series": "EvidLens Market Intelligence", "pages": "10-20", "premium": True, "audience": "Business Owner / Accountant", "template": "Comprehensive - Tax"},
    ]}
