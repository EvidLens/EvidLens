import os
import traceback
from typing import Optional
from datetime import datetime
from datetime import timezone
from datetime import timedelta
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI
from fastapi import Request
from fastapi import Depends
from fastapi import Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from sqlmodel import Session
from sqlmodel import select
from sqlmodel import func
from sqlalchemy import text
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.schedulers import SchedulerNotRunningError
from app.core.models import MarketMetric
from app.core.models import Company
from app.core.models import Report
from app.core.models import PriceData
from app.core.models import NewsArticle
from app.core.models import SocialMention
from app.core.models import KnowledgeChunk
from app.core.models import ExportOpportunity
from app.core.models import Competitor
from app.core.config import settings
from app.core.db import init_db
from app.core.db import engine
from app.core.scheduler import start_scheduler as core_start_scheduler
from app.core.scheduler import shutdown_scheduler
from app.modules.auth.models import AuthUser
from app.modules.database import get_session as get_db
from app.routers.pages import router as pages_router
from app.modules.data_layer.router import router as data_router
from app.modules.billing.router import router as billing_page_router
from app.modules.analysis.router import router as analysis_router, api_router as analysis_api_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.middleware import AuthMiddleware
from app.core.router import router as core_router
from app.modules.competitive_engine.router import router as competitive_router
from app.modules.pricing_engine.router import router as pricing_engine_router
from app.modules.market_engine.router import router as market_router
from app.modules.consumer_voice.router import router as voice_router
from app.modules.knowledge_base.router import router as kb_router
from app.modules.report_builder.router import router as reports_router
from app.modules.core_os.router import router as core_os_router
from app.modules.core_os.seed import ensure_core_os_seed
from app.modules.ai_insights.router import router as ai_insights_router
from app.modules.ai_insights.router import router_api as ai_api_router
from app.modules.business_os.router import router as business_os_router
from app.modules.rag.router import router as rag_router
from app.modules.payments.router import router as payments_router
from app.modules.api.routes import router as api_router
from app.modules.cron.router import router as cron_router
from app.modules.storage.router import router as storage_router
from app.modules.api import data
from app.modules.api import meta
from app.core import billing
from app.modules.workspaces.router import router as workspaces_router
from app.modules.consumer_voice.enterprise import router as pulse_enterprise_router
from app.modules.consumer_voice.scheduled_reports import send_weekly_pulse
from app.modules.risk_sentinel.router import router as risk_router
from app.modules.risk_sentinel.models import Risk, RiskAudit  # noqa: F401
from app.modules.competitive_engine.settings_router import router as competitive_settings_router
from app.core.plans import get_plan as get_plan_for_user
from app.modules.pricing_engine.whatsapp import router as whatsapp_router
from app.core.seed_master import seed_all
from app.modules.pricing_engine.oracle_api import router as oracle_api_router
from app.modules.pricing_engine.production import get_guide_with_county
from app.modules.ingestion.router import router as ingestion_router
from app.modules.demand_radar import router as demand_radar_router
from app.modules.county_mapper.router import router as county_mapper_router, api as county_mapper_api
from app.modules.county_mapper.models import Base as CountyMapperBase
from app.modules.settings_router import router as settings_router

HARDCODED_ADMINS = {"kijjoo98@gmail.com"}

def _is_admin(user) -> bool:
    # FIX: ONLY hardcoded email is platform admin.
    # NEVER is_admin(user) from plans.py - that checks ADMIN_EMAILS env + role='ADMIN',
    # which is how joram.mbr@gmail.com was getting ENTERPRISE without being hardcoded.
    # NEVER role. NEVER ADMIN_EMAIL env.
    try:
        email = (getattr(user, "email", "") or "").strip().lower()
        return email in HARDCODED_ADMINS
    except Exception:
        return False

def _owner_effective_plan(db, workspace):
    """Workspace OWNER's plan is the source of truth — members inherit it.
    FIX: admin OR active + not-expired subscription ONLY. NEVER auth_user.plan. NEVER ws.plan."""
    if not workspace:
        return None
    owner_id = getattr(workspace, "owner_id", None)
    if not owner_id:
        return None
    try:
        owner = db.get(AuthUser, int(owner_id))
    except Exception:
        owner = None
    if owner is not None and _is_admin(owner):
        try:
            from app.core.plans import PLANS
            return PLANS["ENTERPRISE"]
        except Exception:
            return {"code": "ENTERPRISE", "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai", "export", "funding", "local_sales"]}
    try:
        from app.core.models import UserSubscription
        from app.core.plans import PLANS
        from app.core.billing import normalize_plan as _norm
        # FIX: only active AND (no expiry OR future expiry). Expired must NOT count.
        sub = db.exec(select(UserSubscription).where(
            UserSubscription.user_id == int(owner_id),
            UserSubscription.status == "active",
            (UserSubscription.expires_at.is_(None)) | (UserSubscription.expires_at > datetime.now(UTC))
        )).first()
        if sub:
            raw = getattr(sub, "plan_code", None) or getattr(sub, "plan_name", None) or getattr(sub, "plan", None) or "FREE"
            code = _norm(raw)
            if code in PLANS:
                return PLANS[code]
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
    # FIX: NO stored-plan fallback. No subscription -> FREE.
    try:
        from app.core.plans import PLANS
        return PLANS["FREE"]
    except Exception:
        return {"code": "FREE", "engines": ["competitive", "demand", "pricing"]}

def _effective_plan(workspace, user, db=None):
    if _is_admin(user):
        try:
            from app.core.plans import PLANS
            return PLANS["ENTERPRISE"]
        except Exception:
            return {"code": "ENTERPRISE", "engines": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai", "export", "funding", "local_sales"]}
    if db is not None and workspace is not None:
        owner_plan = _owner_effective_plan(db, workspace)
        if owner_plan:
            return owner_plan
    # FIX: NO user.plan fallback. Member's own stored plan never grants access.
    return {"code": "FREE", "engines": ["competitive", "demand", "pricing"]}

UTC = timezone.utc
scheduler = AsyncIOScheduler(timezone=getattr(settings, "SCHEDULER_TIMEZONE", "Africa/Nairobi"))
APP_VERSION = "2.6.4"
app = FastAPI(title="EvidLens API", version=APP_VERSION, docs_url="/docs", redoc_url="/redoc")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "evidlens-secret-key-change-2026-strong-random"), same_site="lax", https_only=True)
app.add_middleware(CORSMiddleware, allow_origins=["https://app.evidlens.co.ke", "https://evidlens.co.ke", "https://www.evidlens.co.ke", "http://localhost:3000", "http://localhost:5173", "http://localhost:8000"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(AuthMiddleware)

def _get_workspaces_for_user(db: Session, user_id: int):
    try:
        rows = db.execute(text("SELECT DISTINCT w.id, w.name, w.plan, w.credits FROM workspaces w LEFT JOIN workspace_members m ON m.workspace_id=w.id WHERE w.owner_id=:u OR m.user_id=:u ORDER BY w.id DESC"), {"u": user_id}).fetchall()
        return [{"id": r[0], "name": r[1], "plan": r[2] or "Free", "credits": r[3] or 0, "members": [], "member_count": 0} for r in rows]
    except Exception:
        try: db.rollback()
        except Exception: pass
        return []

def _personal_workspace(db: Session, user_id: int):
    try:
        from app.core.models import Workspace as _WS
        ws = db.exec(select(_WS).where(_WS.owner_id == int(user_id)).order_by(_WS.id)).first()
        return ws
    except Exception:
        return None

def _resolve_workspace_id(request, current_user):
    for src in (getattr(request, "state", None),):
        if src is not None:
            for attr in ("workspace_id", "current_workspace_id", "tenant_id"):
                v = getattr(src, attr, None)
                if v and str(v) not in ("", "None", "null", "undefined", "public", "default"):
                    return str(v)
    try:
        v = request.session.get("current_workspace_id") or request.session.get("workspace_id")
        if v and str(v) not in ("", "None", "public"):
            return str(v)
    except Exception:
        pass
    try:
        v = request.cookies.get("current_workspace_id") or request.cookies.get("workspace_id")
        if v and str(v) not in ("", "None", "public"):
            return str(v)
    except Exception:
        pass
    return None

def _get_active_workspace(db: Session, current_user, request=None):
    if not current_user:
        return None
    wid = _resolve_workspace_id(request, current_user) if request is not None else None
    try:
        from app.core.models import Workspace as _WS, WorkspaceMember as _WM
        if wid:
            try:
                ws = db.get(_WS, int(wid))
            except Exception:
                ws = None
            if ws is not None:
                if ws.owner_id == int(current_user.id):
                    return ws
                m = db.exec(select(_WM).where(_WM.workspace_id == ws.id, _WM.user_id == int(current_user.id))).first()
                if m:
                    return ws
        return _personal_workspace(db, current_user.id)
    except Exception:
        return None

async def get_current_user_optional(request: Request, db: Session = Depends(get_db)) -> Optional[AuthUser]:
    user_id = request.cookies.get("user_id")
    if not user_id:
        return None
    try:
        user = db.exec(select(AuthUser).where(AuthUser.id == int(user_id))).first()
        if not user:
            return None
        if not user.is_active:
            return None
        if not user.email_verified:
            return None
        return user
    except Exception:
        try: db.rollback()
        except Exception: pass
        return None

def safe_job(job_func, job_name: str):
    try:
        print(f"[{job_name}] Running...")
        job_func()
        print(f"[{job_name}] Success")
    except Exception as e:
        print(f"[{job_name}] FAILED: {e}")
        traceback.print_exc()

def fix_auth_user_table():
    cols = []
    cols.append("ADD COLUMN IF NOT EXISTS phone VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS full_name VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS hashed_password VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS avatar_url VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS plan VARCHAR DEFAULT 'free'")
    cols.append("ADD COLUMN IF NOT EXISTS credits INTEGER DEFAULT 0")
    cols.append("ADD COLUMN IF NOT EXISTS email_verified BOOLEAN DEFAULT FALSE")
    cols.append("ADD COLUMN IF NOT EXISTS verification_token VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS reset_token VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS reset_token_expires TIMESTAMP")
    cols.append("ADD COLUMN IF NOT EXISTS sector VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS county VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS role VARCHAR DEFAULT 'USER'")
    cols.append("ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE")
    cols.append("ADD COLUMN IF NOT EXISTS two_fa_enabled BOOLEAN DEFAULT FALSE")
    cols.append("ADD COLUMN IF NOT EXISTS theme VARCHAR DEFAULT 'light'")
    cols.append("ADD COLUMN IF NOT EXISTS language VARCHAR DEFAULT 'en'")
    cols.append("ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()")
    cols.append("ADD COLUMN IF NOT EXISTS last_login TIMESTAMP")
    try:
        with engine.connect() as conn:
            for sql in cols:
                try:
                    conn.execute(text(f"ALTER TABLE auth_user {sql}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ AUTH_USER MIGRATED")
    except Exception as e:
        print(f"AUTH_USER error: {e}")

def fix_reports_table():
    enum_sqls = []
    enum_sqls.append("ALTER TABLE reports ALTER COLUMN format TYPE VARCHAR(20) USING format::text")
    enum_sqls.append("ALTER TABLE reports ALTER COLUMN status TYPE VARCHAR(50) USING status::text")
    enum_sqls.append("ALTER TABLE reports ALTER COLUMN report_type TYPE VARCHAR(100) USING report_type::text")
    try:
        with engine.connect() as conn:
            for sql in enum_sqls:
                try:
                    conn.execute(text(sql))
                    conn.commit()
                except Exception:
                    conn.rollback()
    except Exception:
        pass
    add_cols = []
    add_cols.append("ADD COLUMN IF NOT EXISTS file_type VARCHAR(20) DEFAULT 'pdf'")
    add_cols.append("ADD COLUMN IF NOT EXISTS file_path VARCHAR(500)")
    add_cols.append("ADD COLUMN IF NOT EXISTS file_size_kb INTEGER")
    add_cols.append("ADD COLUMN IF NOT EXISTS download_count INTEGER DEFAULT 0")
    add_cols.append("ADD COLUMN IF NOT EXISTS is_branded BOOLEAN DEFAULT FALSE")
    add_cols.append("ADD COLUMN IF NOT EXISTS kra_compliant BOOLEAN DEFAULT TRUE")
    add_cols.append("ADD COLUMN IF NOT EXISTS report_metadata JSON DEFAULT '{}'::json")
    add_cols.append("ADD COLUMN IF NOT EXISTS payment_id INTEGER")
    add_cols.append("ADD COLUMN IF NOT EXISTS is_auto_weekly BOOLEAN DEFAULT FALSE")
    add_cols.append("ADD COLUMN IF NOT EXISTS data JSON DEFAULT '{}'::json")
    add_cols.append("ADD COLUMN IF NOT EXISTS error_message TEXT")
    add_cols.append("ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP")
    add_cols.append("ADD COLUMN IF NOT EXISTS county VARCHAR(100)")
    add_cols.append("ADD COLUMN IF NOT EXISTS sub_county VARCHAR(100)")
    add_cols.append("ADD COLUMN IF NOT EXISTS ward VARCHAR(100)")
    add_cols.append("ADD COLUMN IF NOT EXISTS town VARCHAR(100)")
    add_cols.append("ADD COLUMN IF NOT EXISTS country VARCHAR(100) DEFAULT 'Kenya'")
    add_cols.append("ADD COLUMN IF NOT EXISTS workspace_id VARCHAR(50) DEFAULT 'default'")
    try:
        with engine.connect() as conn:
            for col in add_cols:
                try:
                    conn.execute(text(f"ALTER TABLE reports {col}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ REPORTS MIGRATED")
    except Exception as e:
        print(f"REPORTS error: {e}")

def fix_company_table():
    cols = []
    cols.append("ADD COLUMN IF NOT EXISTS rating FLOAT DEFAULT 0")
    cols.append("ADD COLUMN IF NOT EXISTS reviews INTEGER DEFAULT 0")
    cols.append("ADD COLUMN IF NOT EXISTS description TEXT")
    cols.append("ADD COLUMN IF NOT EXISTS lat FLOAT DEFAULT 0")
    cols.append("ADD COLUMN IF NOT EXISTS lng FLOAT DEFAULT 0")
    try:
        with engine.connect() as conn:
            for sql in cols:
                try:
                    conn.execute(text(f"ALTER TABLE company {sql}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ COMPANY MIGRATED - rating + reviews added")
    except Exception as e:
        print(f"COMPANY error: {e}")

def fix_export_opportunities_table():
    sqls = []
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS county VARCHAR(100)")
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS product VARCHAR(255)")
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS description TEXT")
    sqls.append("ALTER TABLE export_opportunities ALTER COLUMN country SET DEFAULT 'Kenya'")
    sqls.append("ALTER TABLE export_opportunities ALTER COLUMN country DROP NOT NULL")
    sqls.append("ALTER TABLE export_opportunities ALTER COLUMN opportunity_score SET DEFAULT 0")
    sqls.append("ALTER TABLE export_opportunities ALTER COLUMN opportunity_score DROP NOT NULL")
    sqls.append("UPDATE export_opportunities SET country = 'Kenya' WHERE country IS NULL")
    sqls.append("UPDATE export_opportunities SET opportunity_score = 0 WHERE opportunity_score IS NULL")
    try:
        with engine.connect() as conn:
            for sql in sqls:
                try:
                    conn.execute(text(sql))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ EXPORT_OPPORTUNITIES MIGRATED - country default Kenya")
    except Exception as e:
        print(f"EXPORT_OPPORTUNITIES error: {e}")

def fix_audit_table():
    try:
        with engine.connect() as conn:
            conn.execute(text("""CREATE TABLE IF NOT EXISTS audit_logs (id SERIAL PRIMARY KEY, workspace_id VARCHAR(50), user_id INTEGER, action VARCHAR(100), report_id INTEGER, entity_type VARCHAR(100), entity_id VARCHAR(100), old_value VARCHAR(1000), new_value VARCHAR(1000), ip VARCHAR(50), user_agent TEXT, created_at TIMESTAMP DEFAULT NOW())"""))
            conn.commit()
            for col in ["ADD COLUMN IF NOT EXISTS workspace_id VARCHAR(50)", "ADD COLUMN IF NOT EXISTS entity_type VARCHAR(100)", "ADD COLUMN IF NOT EXISTS entity_id VARCHAR(100)", "ADD COLUMN IF NOT EXISTS old_value VARCHAR(1000)", "ADD COLUMN IF NOT EXISTS new_value VARCHAR(1000)", "ADD COLUMN IF NOT EXISTS report_id INTEGER", "ADD COLUMN IF NOT EXISTS ip VARCHAR(50)", "ADD COLUMN IF NOT EXISTS user_agent TEXT"]:
                try:
                    conn.execute(text(f"ALTER TABLE audit_logs {col}")); conn.commit()
                except Exception: conn.rollback()
            conn.execute(text("""CREATE TABLE IF NOT EXISTS business_audit_logs (id SERIAL PRIMARY KEY, business_id INTEGER, user_id INTEGER, action VARCHAR(255), entity VARCHAR(255), entity_id INTEGER, timestamp TIMESTAMP DEFAULT NOW(), details TEXT)"""))
            conn.commit()
        print("✓ AUDIT_LOGS READY")
    except Exception as e:
        print(f"AUDIT error: {e}")

def fix_reports_tenant():
    try:
        with engine.connect() as conn:
            try:
                conn.execute(text("ALTER TABLE reports ADD COLUMN IF NOT EXISTS tenant_id VARCHAR(100) DEFAULT 'public'"))
                conn.commit()
            except Exception:
                conn.rollback()
        print("✓ REPORTS tenant_id READY")
    except Exception as e:
        print(f"REPORTS tenant error: {e}")

def fix_usersubscription_table():
    cols = []
    cols.append("ADD COLUMN IF NOT EXISTS plan_name VARCHAR DEFAULT 'FREE'")
    cols.append("ADD COLUMN IF NOT EXISTS plan_code VARCHAR DEFAULT 'FREE'")
    cols.append("ADD COLUMN IF NOT EXISTS tenant_id VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS module_name VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS payment_reference VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS lead_credits INTEGER DEFAULT 0")
    cols.append("ADD COLUMN IF NOT EXISTS api_credits INTEGER DEFAULT 0")
    cols.append("ADD COLUMN IF NOT EXISTS starts_at TIMESTAMP")
    cols.append("ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP")
    cols.append("ADD COLUMN IF NOT EXISTS renews_at TIMESTAMP")
    cols.append("ADD COLUMN IF NOT EXISTS default_county VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS default_sub_county VARCHAR")
    cols.append("ADD COLUMN IF NOT EXISTS default_ward VARCHAR")
    try:
        with engine.connect() as conn:
            for col in cols:
                try:
                    conn.execute(text(f"ALTER TABLE usersubscription {col}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
            try:
                conn.execute(text("UPDATE usersubscription SET plan_name = COALESCE(NULLIF(plan_name, ''), plan_code, 'FREE') WHERE plan_name IS NULL OR plan_name = ''"))
                conn.execute(text("UPDATE usersubscription SET plan_code = COALESCE(NULLIF(plan_code, ''), plan_name, 'FREE') WHERE plan_code IS NULL OR plan_code = ''"))
                conn.commit()
            except Exception:
                conn.rollback()
        print("✓ USERSUBSCRIPTION MIGRATED")
    except Exception as e:
        print(f"USERSUBSCRIPTION error: {e}")

def fix_live_tables():
    sqls = []
    sqls.append("ALTER TABLE price_data ADD COLUMN IF NOT EXISTS source_url TEXT")
    sqls.append("ALTER TABLE price_data ADD COLUMN IF NOT EXISTS source_name TEXT")
    sqls.append("ALTER TABLE price_data ADD COLUMN IF NOT EXISTS source VARCHAR DEFAULT 'KPIN'")
    sqls.append("ALTER TABLE market_metrics ADD COLUMN IF NOT EXISTS source TEXT")
    sqls.append("ALTER TABLE market_metrics ADD COLUMN IF NOT EXISTS source_url TEXT")
    sqls.append("ALTER TABLE market_metrics ADD COLUMN IF NOT EXISTS source_name TEXT")
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS destination TEXT")
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS source_url TEXT")
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS source_name TEXT")
    sqls.append("ALTER TABLE export_opportunities ADD COLUMN IF NOT EXISTS last_verified_at TIMESTAMPTZ")
    sqls.append("ALTER TABLE news_articles ADD COLUMN IF NOT EXISTS source_name TEXT")
    sqls.append("ALTER TABLE social_mentions ADD COLUMN IF NOT EXISTS source_url TEXT")
    try:
        with engine.connect() as conn:
            for sql in sqls:
                try:
                    conn.execute(text(sql))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ LIVE TABLES MIGRATED")
    except Exception as e:
        print(f"LIVE TABLES error: {e}")

def fix_risk_tables():
    try:
        with engine.connect() as conn:
            conn.execute(text("""CREATE TABLE IF NOT EXISTS risks (id SERIAL PRIMARY KEY, risk_id VARCHAR(50) UNIQUE NOT NULL, title VARCHAR(300) NOT NULL, description TEXT, risk_type VARCHAR(100) NOT NULL, category VARCHAR(100), affected_sector VARCHAR(100), geographic_exposure TEXT, country VARCHAR(100) DEFAULT 'Kenya', county VARCHAR(100), market VARCHAR(200), likelihood INTEGER DEFAULT 3, impact INTEGER DEFAULT 3, risk_score INTEGER DEFAULT 9, severity VARCHAR(20) DEFAULT 'Medium', potential_consequences TEXT, recommended_action TEXT, owner VARCHAR(200), department VARCHAR(200), status VARCHAR(50) DEFAULT 'New', mitigation_plan TEXT, mitigation_notes TEXT, identified_date VARCHAR(20), next_review_date VARCHAR(20), last_reviewed VARCHAR(50), source_name VARCHAR(300), source_url TEXT, evidence_json TEXT DEFAULT '[]', created_at TIMESTAMP DEFAULT NOW(), updated_at TIMESTAMP DEFAULT NOW(), created_by VARCHAR(200), updated_by VARCHAR(200))"""))
            conn.commit()
            conn.execute(text("""CREATE TABLE IF NOT EXISTS risk_audits (id SERIAL PRIMARY KEY, risk_id VARCHAR(50) NOT NULL, action VARCHAR(200), field_name VARCHAR(100), old_value TEXT, new_value TEXT, changed_by VARCHAR(200), notes TEXT, changed_at TIMESTAMP DEFAULT NOW())"""))
            conn.commit()
            risk_cols = ["ADD COLUMN IF NOT EXISTS risk_id VARCHAR(50)", "ADD COLUMN IF NOT EXISTS title VARCHAR(300)", "ADD COLUMN IF NOT EXISTS description TEXT", "ADD COLUMN IF NOT EXISTS risk_type VARCHAR(100)", "ADD COLUMN IF NOT EXISTS category VARCHAR(100)", "ADD COLUMN IF NOT EXISTS affected_sector VARCHAR(100)", "ADD COLUMN IF NOT EXISTS geographic_exposure TEXT", "ADD COLUMN IF NOT EXISTS country VARCHAR(100) DEFAULT 'Kenya'", "ADD COLUMN IF NOT EXISTS county VARCHAR(100)", "ADD COLUMN IF NOT EXISTS market VARCHAR(200)", "ADD COLUMN IF NOT EXISTS likelihood INTEGER DEFAULT 3", "ADD COLUMN IF NOT EXISTS impact INTEGER DEFAULT 3", "ADD COLUMN IF NOT EXISTS risk_score INTEGER DEFAULT 9", "ADD COLUMN IF NOT EXISTS severity VARCHAR(20) DEFAULT 'Medium'", "ADD COLUMN IF NOT EXISTS potential_consequences TEXT", "ADD COLUMN IF NOT EXISTS recommended_action TEXT", "ADD COLUMN IF NOT EXISTS owner VARCHAR(200)", "ADD COLUMN IF NOT EXISTS department VARCHAR(200)", "ADD COLUMN IF NOT EXISTS status VARCHAR(50) DEFAULT 'New'", "ADD COLUMN IF NOT EXISTS mitigation_plan TEXT", "ADD COLUMN IF NOT EXISTS mitigation_notes TEXT", "ADD COLUMN IF NOT EXISTS identified_date VARCHAR(20)", "ADD COLUMN IF NOT EXISTS next_review_date VARCHAR(20)", "ADD COLUMN IF NOT EXISTS last_reviewed VARCHAR(50)", "ADD COLUMN IF NOT EXISTS source_name VARCHAR(300)", "ADD COLUMN IF NOT EXISTS source_url TEXT", "ADD COLUMN IF NOT EXISTS evidence_json TEXT DEFAULT '[]'", "ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()", "ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW()", "ADD COLUMN IF NOT EXISTS created_by VARCHAR(200)", "ADD COLUMN IF NOT EXISTS updated_by VARCHAR(200)"]
            for col in risk_cols:
                try:
                    conn.execute(text(f"ALTER TABLE risks {col}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ RISK TABLES READY")
    except Exception as e:
        print(f"RISK TABLES error: {e}")

def fix_workspace_fks():
    try:
        with engine.connect() as conn:
            all_rows = conn.execute(text("SELECT conname, conrelid::regclass::text AS tbl, a.attname AS col, confrelid::regclass::text AS ref_tbl FROM pg_constraint c JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey) WHERE c.contype = 'f' AND conrelid::regclass::text ILIKE '%workspace%'")).fetchall()
            for conname, tbl, col, ref_tbl in all_rows:
                print(f"Workspace FK found: {tbl}.{conname} ({col}) -> {ref_tbl}")
            rows = [r for r in all_rows if r[3] == "user"]
            for conname, tbl, col, ref_tbl in rows:
                ref = "workspaces" if col == "workspace_id" else "auth_user"
                print(f"Fixing FK {tbl}.{conname} ({col}) -> {ref}(id)")
                try:
                    conn.execute(text(f"ALTER TABLE {tbl} DROP CONSTRAINT IF EXISTS {conname}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
                try:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD CONSTRAINT {conname} FOREIGN KEY ({col}) REFERENCES {ref}(id) ON DELETE CASCADE"))
                    conn.commit()
                except Exception:
                    conn.rollback()
            if rows:
                print(f"✓ WORKSPACE FKs FIXED: {len(rows)}")
            elif all_rows:
                print("✓ WORKSPACE FKs: already pointing to auth_user, nothing to fix")
            else:
                print("✓ WORKSPACE FKs: no workspace FKs found at all - table may not exist yet")
    except Exception as e:
        print(f"WORKSPACE FK error: {e}")

def fix_competitive_settings_tables():
    try:
        with engine.connect() as conn:
            conn.execute(text("""CREATE TABLE IF NOT EXISTS competitive_settings (id SERIAL PRIMARY KEY, workspace_id VARCHAR DEFAULT 'default', auto_refresh_minutes INTEGER DEFAULT 60, default_county VARCHAR DEFAULT 'All', default_sector VARCHAR DEFAULT 'All', alerts_enabled BOOLEAN DEFAULT TRUE, email_alerts BOOLEAN DEFAULT FALSE, weekly_digest BOOLEAN DEFAULT TRUE, require_evidence BOOLEAN DEFAULT TRUE, require_source_url BOOLEAN DEFAULT TRUE, min_evidence_score INTEGER DEFAULT 1, theme VARCHAR DEFAULT 'light', currency VARCHAR DEFAULT 'KES', updated_at TIMESTAMP DEFAULT NOW())"""))
            conn.commit()
            conn.execute(text("""CREATE TABLE IF NOT EXISTS competitive_integrations (id SERIAL PRIMARY KEY, key VARCHAR UNIQUE, name VARCHAR, description VARCHAR, enabled BOOLEAN DEFAULT FALSE, connected BOOLEAN DEFAULT FALSE, last_sync_at TIMESTAMP, last_sync_status VARCHAR DEFAULT 'never', last_sync_count INTEGER DEFAULT 0, config JSON DEFAULT '{}'::json, updated_at TIMESTAMP DEFAULT NOW())"""))
            conn.commit()
            settings_cols = [
                "ADD COLUMN IF NOT EXISTS workspace_id VARCHAR DEFAULT 'default'",
                "ADD COLUMN IF NOT EXISTS auto_refresh_minutes INTEGER DEFAULT 60",
                "ADD COLUMN IF NOT EXISTS default_county VARCHAR DEFAULT 'All'",
                "ADD COLUMN IF NOT EXISTS default_sector VARCHAR DEFAULT 'All'",
                "ADD COLUMN IF NOT EXISTS alerts_enabled BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS email_alerts BOOLEAN DEFAULT FALSE",
                "ADD COLUMN IF NOT EXISTS weekly_digest BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS require_evidence BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS require_source_url BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS min_evidence_score INTEGER DEFAULT 1",
                "ADD COLUMN IF NOT EXISTS theme VARCHAR DEFAULT 'light'",
                "ADD COLUMN IF NOT EXISTS currency VARCHAR DEFAULT 'KES'",
                "ADD COLUMN IF NOT EXISTS default_market VARCHAR DEFAULT 'Kenya'",
                "ADD COLUMN IF NOT EXISTS default_currency VARCHAR DEFAULT 'KES'",
                "ADD COLUMN IF NOT EXISTS default_period INTEGER DEFAULT 30",
                "ADD COLUMN IF NOT EXISTS monitoring_categories JSON DEFAULT '[\"product\",\"pricing\",\"marketing\",\"expansion\",\"leadership\",\"partnership\",\"regulatory\",\"digital\"]'::json",
                "ADD COLUMN IF NOT EXISTS dq_source BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS dq_verification BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS dq_dates BOOLEAN DEFAULT TRUE",
                "ADD COLUMN IF NOT EXISTS dq_hide_unverified BOOLEAN DEFAULT FALSE",
                "ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW()",
            ]
            for col in settings_cols:
                try:
                    conn.execute(text(f"ALTER TABLE competitive_settings {col}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
            integration_cols = [
                "ADD COLUMN IF NOT EXISTS key VARCHAR",
                "ADD COLUMN IF NOT EXISTS name VARCHAR",
                "ADD COLUMN IF NOT EXISTS description VARCHAR",
                "ADD COLUMN IF NOT EXISTS enabled BOOLEAN DEFAULT FALSE",
                "ADD COLUMN IF NOT EXISTS connected BOOLEAN DEFAULT FALSE",
                "ADD COLUMN IF NOT EXISTS last_sync_at TIMESTAMP",
                "ADD COLUMN IF NOT EXISTS last_sync_status VARCHAR DEFAULT 'never'",
                "ADD COLUMN IF NOT EXISTS last_sync_count INTEGER DEFAULT 0",
                "ADD COLUMN IF NOT EXISTS config JSON DEFAULT '{}'::json",
                "ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW()",
            ]
            for col in integration_cols:
                try:
                    conn.execute(text(f"ALTER TABLE competitive_integrations {col}"))
                    conn.commit()
                except Exception:
                    conn.rollback()
        print("✓ COMPETITIVE SETTINGS MIGRATED")
    except Exception as e:
        print(f"COMPETITIVE SETTINGS error: {e}")

def fix_workspace_tables():
    try:
        with engine.connect() as conn:
            for col in [
                "ADD COLUMN IF NOT EXISTS logo_url VARCHAR(500)",
                "ADD COLUMN IF NOT EXISTS sector VARCHAR(100)",
                "ADD COLUMN IF NOT EXISTS county VARCHAR(100)",
                "ADD COLUMN IF NOT EXISTS currency VARCHAR(10) DEFAULT 'KES'",
                "ADD COLUMN IF NOT EXISTS timezone VARCHAR(50) DEFAULT 'Africa/Nairobi'",
                "ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'active'",
                "ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()",
                "ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW()",
            ]:
                try:
                    conn.execute(text(f"ALTER TABLE workspaces {col}")); conn.commit()
                except Exception: conn.rollback()
            for col in ["ADD COLUMN IF NOT EXISTS full_name VARCHAR(150)", "ADD COLUMN IF NOT EXISTS email VARCHAR(255)", "ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()"]:
                try:
                    conn.execute(text(f"ALTER TABLE workspace_members {col}")); conn.commit()
                except Exception: conn.rollback()
            conn.execute(text("CREATE TABLE IF NOT EXISTS workspace_invites (id SERIAL PRIMARY KEY, workspace_id INTEGER REFERENCES workspaces(id) ON DELETE CASCADE, email VARCHAR(255), role VARCHAR(20) DEFAULT 'member', token VARCHAR(255) UNIQUE, invited_by INTEGER, expires_at TIMESTAMP, accepted_at TIMESTAMP, created_at TIMESTAMP DEFAULT NOW())"))
            conn.commit()
            for col in ["ADD COLUMN IF NOT EXISTS token VARCHAR(255)", "ADD COLUMN IF NOT EXISTS invited_by INTEGER", "ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP", "ADD COLUMN IF NOT EXISTS accepted_at TIMESTAMP", "ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()"]:
                try:
                    conn.execute(text(f"ALTER TABLE workspace_invites {col}")); conn.commit()
                except Exception: conn.rollback()
            for col in [
                "ADD COLUMN IF NOT EXISTS workspace_id VARCHAR(50)",
                "ADD COLUMN IF NOT EXISTS entity_type VARCHAR(100)",
                "ADD COLUMN IF NOT EXISTS entity_id VARCHAR(100)",
                "ADD COLUMN IF NOT EXISTS old_value VARCHAR(1000)",
                "ADD COLUMN IF NOT EXISTS new_value VARCHAR(1000)",
            ]:
                try:
                    conn.execute(text(f"ALTER TABLE audit_logs {col}")); conn.commit()
                except Exception: conn.rollback()
            conn.execute(text("CREATE TABLE IF NOT EXISTS business_audit_logs (id SERIAL PRIMARY KEY, business_id INTEGER, user_id INTEGER, action VARCHAR(255), entity VARCHAR(255), entity_id INTEGER, timestamp TIMESTAMP DEFAULT NOW(), details TEXT)"))
            conn.commit()
            for tbl in ["competitors", "price_data", "market_metrics", "risks", "social_mentions", "news_articles", "knowledge_chunks", "export_opportunities", "competitive_settings", "competitive_integrations"]:
                try:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS workspace_id VARCHAR(50) DEFAULT 'default'")); conn.commit()
                except Exception: conn.rollback()
        print("✓ WORKSPACE TABLES MIGRATED")
    except Exception as e:
        print(f"WORKSPACE TABLES error: {e}")

def reset_workspace_credits():
    # FIX: plan from OWNER subscription/admin ONLY, with expiry check. NEVER stale ws.plan.
    try:
        from app.core.plans import PLANS
        from app.core.billing import normalize_plan as _norm
        with engine.connect() as conn:
            conn.execute(text("UPDATE workspaces SET plan='ENTERPRISE', credits=999999 WHERE owner_id IN (SELECT id FROM auth_user WHERE lower(email)=lower('kijjoo98@gmail.com'))"))
            conn.commit()
            rows = conn.execute(text("SELECT id, plan, owner_id FROM workspaces")).fetchall()
            for wid, plan_name, owner_id in rows:
                try:
                    owner_email = conn.execute(text("SELECT lower(email) FROM auth_user WHERE id=:id"), {"id": owner_id}).scalar() if owner_id else None
                    if owner_email and owner_email.strip().lower() in HARDCODED_ADMINS:
                        continue
                    sub_plan = None
                    if owner_id:
                        r = conn.execute(text("SELECT COALESCE(plan_code, plan_name, 'FREE') FROM usersubscription WHERE user_id=:u AND status='active' AND (expires_at IS NULL OR expires_at > NOW()) LIMIT 1"), {"u": owner_id}).fetchone()
                        if r:
                            sub_plan = _norm(r[0])
                    code = sub_plan if (sub_plan and sub_plan in PLANS) else "FREE"
                    credits = PLANS[code]["credits_per_month"]
                    if credits is None:
                        credits = 0
                    conn.execute(text("UPDATE workspaces SET plan=:p, credits=:c WHERE id=:id"), {"p": code, "c": credits, "id": wid})
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    continue
            conn.commit()
        print("✓ WORKSPACE CREDITS RESET")
    except Exception as e:
        print(f"CREDITS RESET error: {e}")

def force_create_tables():
    tables = []
    tables.append("""CREATE TABLE IF NOT EXISTS company (id SERIAL PRIMARY KEY, name VARCHAR, sector VARCHAR, county VARCHAR, description TEXT, rating FLOAT DEFAULT 0, reviews INTEGER DEFAULT 0, lat FLOAT DEFAULT 0, lng FLOAT DEFAULT 0, created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS market_metrics (id SERIAL PRIMARY KEY, product VARCHAR, county VARCHAR, subcounty VARCHAR, sector VARCHAR, company_name VARCHAR, avg_price_kes FLOAT, demand_score FLOAT, source TEXT, source_url TEXT, source_name TEXT, created_at TIMESTAMP DEFAULT NOW(), timestamp TIMESTAMP DEFAULT NOW(), user_id INTEGER)""")
    tables.append("""CREATE TABLE IF NOT EXISTS price_data (id SERIAL PRIMARY KEY, product_name VARCHAR, county VARCHAR, sector VARCHAR, price FLOAT, tenant_id VARCHAR, source TEXT, source_url TEXT, source_name TEXT, timestamp TIMESTAMP DEFAULT NOW(), created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS news_articles (id SERIAL PRIMARY KEY, title VARCHAR, summary TEXT, content TEXT, source VARCHAR, category VARCHAR, url VARCHAR, county VARCHAR, published_at TIMESTAMP DEFAULT NOW(), created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS social_mentions (id SERIAL PRIMARY KEY, platform VARCHAR, content TEXT, author VARCHAR, url VARCHAR, sentiment VARCHAR, county VARCHAR, sector VARCHAR, created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS reports (id SERIAL PRIMARY KEY, user_id INTEGER, title VARCHAR(500), report_type VARCHAR(100), format VARCHAR(20), file_type VARCHAR(20) DEFAULT 'pdf', status VARCHAR(50), query TEXT, sector VARCHAR, country VARCHAR, county VARCHAR, sub_county VARCHAR, ward VARCHAR, town VARCHAR, file_path VARCHAR, file_size_kb INTEGER, download_count INTEGER DEFAULT 0, is_branded BOOLEAN DEFAULT FALSE, kra_compliant BOOLEAN DEFAULT TRUE, report_metadata JSON, payment_id INTEGER, is_auto_weekly BOOLEAN DEFAULT FALSE, expires_at TIMESTAMP, error_message TEXT, data JSON, tenant_id VARCHAR(100) DEFAULT 'public', workspace_id VARCHAR(50) DEFAULT 'default', created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS knowledge_chunks (id SERIAL PRIMARY KEY, sector VARCHAR, county VARCHAR, chunk_text TEXT, chunk_type VARCHAR, source VARCHAR, embedding JSON, chunk_metadata JSON, created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS audit_logs (id SERIAL PRIMARY KEY, workspace_id VARCHAR(50), user_id INTEGER, action VARCHAR(100), report_id INTEGER, entity_type VARCHAR(100), entity_id VARCHAR(100), old_value VARCHAR(1000), new_value VARCHAR(1000), ip VARCHAR(50), user_agent TEXT, created_at TIMESTAMP DEFAULT NOW())""")
    tables.append("""CREATE TABLE IF NOT EXISTS business_audit_logs (id SERIAL PRIMARY KEY, business_id INTEGER, user_id INTEGER, action VARCHAR(255), entity VARCHAR(255), entity_id INTEGER, timestamp TIMESTAMP DEFAULT NOW(), details TEXT)""")
    tables.append("""CREATE TABLE IF NOT EXISTS risks (id SERIAL PRIMARY KEY, risk_id VARCHAR(50) UNIQUE NOT NULL, title VARCHAR(300) NOT NULL, description TEXT, risk_type VARCHAR(100) NOT NULL, category VARCHAR(100), affected_sector VARCHAR(100), geographic_exposure TEXT, country VARCHAR(100) DEFAULT 'Kenya', county VARCHAR(100), market VARCHAR(200), likelihood INTEGER DEFAULT 3, impact INTEGER DEFAULT 3, risk_score INTEGER DEFAULT 9, severity VARCHAR(20) DEFAULT 'Medium', potential_consequences TEXT, recommended_action TEXT, owner VARCHAR(200), department VARCHAR(200), status VARCHAR(50) DEFAULT 'New', mitigation_plan TEXT, mitigation_notes TEXT, identified_date VARCHAR(20), next_review_date VARCHAR(20), last_reviewed VARCHAR(50), source_name VARCHAR(300), source_url TEXT, evidence_json TEXT DEFAULT '[]', created_at TIMESTAMP DEFAULT NOW(), updated_at TIMESTAMP DEFAULT NOW(), created_by VARCHAR(200), updated_by VARCHAR(200))""")
    tables.append("""CREATE TABLE IF NOT EXISTS risk_audits (id SERIAL PRIMARY KEY, risk_id VARCHAR(50) NOT NULL, action VARCHAR(200), field_name VARCHAR(100), old_value TEXT, new_value TEXT, changed_by VARCHAR(200), notes TEXT, changed_at TIMESTAMP DEFAULT NOW())""")
    try:
        with engine.connect() as conn:
            for sql in tables:
                try:
                    conn.execute(text(sql))
                except Exception as e:
                    print(f"Table skip: {e}")
            conn.commit()
        print("✓ TABLES ENSURED")
    except Exception as e:
        print(f"Force create failed: {e}")

@app.on_event("startup")
def on_startup():
    try:
        init_db()
        print("✓ DB INIT OK - Core tables created")
    except Exception as e:
        print(f"DB init error: {e}")
        traceback.print_exc()
    try:
        CountyMapperBase.metadata.create_all(bind=engine)
        print("✓ COUNTY_MAPPER TABLES CREATED - cm_counties, cm_datasets, etc.")
    except Exception as e:
        print(f"County Mapper DB init error: {e}")
        traceback.print_exc()
        try:
        with engine.connect() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_counties (id SERIAL PRIMARY KEY, name VARCHAR UNIQUE, code VARCHAR, capital VARCHAR, population BIGINT, area_km2 FLOAT, latitude FLOAT, longitude FLOAT)"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_datasets (id SERIAL PRIMARY KEY, name VARCHAR, category VARCHAR, source VARCHAR, source_url TEXT, period VARCHAR, description TEXT, workspace_id VARCHAR, row_count INTEGER DEFAULT 0, status VARCHAR DEFAULT 'completed', created_at TIMESTAMP DEFAULT NOW())"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_indicators (id SERIAL PRIMARY KEY, county VARCHAR, indicator VARCHAR, value FLOAT, unit VARCHAR, source VARCHAR, period VARCHAR, dataset_name VARCHAR, created_at TIMESTAMP DEFAULT NOW())"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_businesses (id SERIAL PRIMARY KEY, name VARCHAR, brand VARCHAR, category VARCHAR, county VARCHAR, latitude FLOAT, longitude FLOAT, source VARCHAR)"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_risks (id SERIAL PRIMARY KEY, county VARCHAR, risk_type VARCHAR, likelihood INTEGER, impact INTEGER, score INTEGER, mitigation TEXT, evidence TEXT, created_at TIMESTAMP DEFAULT NOW())"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_geojson (id SERIAL PRIMARY KEY, county VARCHAR UNIQUE, geojson JSONB, updated_at TIMESTAMP DEFAULT NOW())"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS cm_saved_maps (id SERIAL PRIMARY KEY, name VARCHAR, config JSONB, created_at TIMESTAMP DEFAULT NOW())"))
            # --- MIGRATE OLD TABLES (CountyMapperBase created wrong schema) ---
            conn.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS code VARCHAR"))
            conn.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS capital VARCHAR"))
            conn.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS population BIGINT"))
            conn.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS area_km2 FLOAT"))
            conn.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS latitude FLOAT"))
            conn.execute(text("ALTER TABLE cm_counties ADD COLUMN IF NOT EXISTS longitude FLOAT"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS county VARCHAR"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS indicator VARCHAR"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS value FLOAT"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS unit VARCHAR"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS source VARCHAR"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS source_url TEXT"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS source_name TEXT"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS period VARCHAR"))
            conn.execute(text("ALTER TABLE cm_indicators ADD COLUMN IF NOT EXISTS dataset_name VARCHAR"))
            conn.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS source_url TEXT"))
            conn.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS period VARCHAR"))
            conn.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS workspace_id VARCHAR"))
            conn.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS row_count INTEGER DEFAULT 0"))
            conn.execute(text("ALTER TABLE cm_datasets ADD COLUMN IF NOT EXISTS status VARCHAR DEFAULT 'completed'"))
            conn.commit()
        print("✓ COUNTY_MAPPER TABLES OK")
    except Exception as e:
        print(f"County Mapper tables error: {e}")
        traceback.print_exc()
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS user_settings (user_id INTEGER PRIMARY KEY, settings_json JSONB DEFAULT '{}', updated_at TIMESTAMP DEFAULT NOW())"))
            conn.commit()
        print("✓ USER_SETTINGS TABLE CREATED")
    except Exception as e:
        print(f"User settings table error: {e}")
    try:
        from app.modules.competitive_engine.database import init_db as competitive_init_db
        competitive_init_db()
        print("✓ COMPETITIVE DB INIT OK")
    except Exception as e:
        print(f"Competitive DB init error: {e}")
    try:
        fix_workspace_fks()
    except Exception as e:
        print(f"Workspace FK migrate error: {e}")
    try:
        force_create_tables()
    except Exception as e:
        print(f"Force create error: {e}")
    try:
        fix_auth_user_table()
    except Exception as e:
        print(f"Auth migrate error: {e}")
    try:
        fix_reports_table()
    except Exception as e:
        print(f"Reports migrate error: {e}")
    try:
        fix_company_table()
    except Exception as e:
        print(f"Company migrate error: {e}")
    try:
        fix_export_opportunities_table()
    except Exception as e:
        print(f"Export migrate error: {e}")
    try:
        fix_audit_table()
    except Exception as e:
        print(f"Audit migrate error: {e}")
    try:
        fix_reports_tenant()
    except Exception as e:
        print(f"Reports tenant migrate error: {e}")
    try:
        fix_usersubscription_table()
    except Exception as e:
        print(f"Usersubscription migrate error: {e}")
    try:
        fix_live_tables()
    except Exception as e:
        print(f"Live tables migrate error: {e}")
    try:
        fix_risk_tables()
    except Exception as e:
        print(f"Risk tables migrate error: {e}")
    try:
        fix_competitive_settings_tables()
    except Exception as e:
        print(f"Competitive settings migrate error: {e}")
    try:
        fix_workspace_tables()
    except Exception as e:
        print(f"Workspace tables migrate error: {e}")
    try:
        ensure_core_os_seed()
    except Exception as e:
        print(f"CORE_OS SEED FAILED: {e}")
    try:
        from app.modules.cron.jobs import scrape_kpin_prices
        from app.modules.cron.jobs import fetch_real_news
        from app.modules.cron.jobs import fetch_real_tweets
        scheduler.add_job(lambda: safe_job(scrape_kpin_prices, "KPIN"), CronTrigger(hour=getattr(settings, "KPIN_SCRAPE_HOUR", 3), minute=0), id="kpin_scrape", replace_existing=True)
        scheduler.add_job(lambda: safe_job(fetch_real_news, "NEWS"), CronTrigger(hour=getattr(settings, "NEWS_SCRAPE_HOUR", 4), minute=0), id="news_scrape", replace_existing=True)
        scheduler.add_job(lambda: safe_job(fetch_real_tweets, "TWEETS"), CronTrigger(hour=getattr(settings, "TWEETS_SCRAPE_HOUR", 5), minute=0), id="tweets_scrape", replace_existing=True)
        scheduler.add_job(lambda: safe_job(send_weekly_pulse, "WEEKLY_PULSE"), CronTrigger(day_of_week="mon", hour=8, minute=0), id="weekly_pulse", replace_existing=True)
        print("Weekly Pulse scheduler started - Monday 8am Africa/Nairobi")
        scheduler.add_job(lambda: safe_job(reset_workspace_credits, "CREDITS_RESET"), CronTrigger(day=1, hour=0, minute=0), id="credits_reset", replace_existing=True)
        print("Workspace credits reset scheduler started - 1st of month 00:00")
        # --- PRICE ORACLE: KAMIS LIVE SYNC (added, no other job touched) ---
        try:
            from app.modules.pricing_engine.live import sync_kamis
            scheduler.add_job(lambda: safe_job(sync_kamis, "KAMIS"), CronTrigger(hour=6, minute=0), id="kamis_sync", replace_existing=True)
            print("Price Oracle scheduler started - Daily 6am Africa/Nairobi")
        except Exception as e:
            print(f"Price Oracle scheduler SKIPPED: {e}")
        scheduler.start()
        print("✓ Scheduler ON - PRODUCTION ONLY, NO SEED")
    except Exception as e:
        print(f"Scheduler skip: {e}")

@app.on_event("shutdown")
def shutdown_event():
    try:
        if scheduler.running:
            scheduler.shutdown()
    except SchedulerNotRunningError:
        pass
    try:
        shutdown_scheduler()
    except Exception:
        pass

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates", auto_reload=True)
app.include_router(risk_router)
app.include_router(workspaces_router)
app.include_router(analysis_router)
app.include_router(analysis_api_router)
app.include_router(data_router)
app.include_router(billing_page_router)
app.include_router(competitive_router)
app.include_router(pricing_engine_router)
app.include_router(market_router)
app.include_router(voice_router)
app.include_router(kb_router)
app.include_router(core_os_router)
app.include_router(reports_router)
app.include_router(ai_insights_router)
app.include_router(ai_api_router)
app.include_router(business_os_router)
app.include_router(auth_router)
app.include_router(rag_router)
app.include_router(payments_router)
app.include_router(api_router)
app.include_router(cron_router)
app.include_router(core_router)
app.include_router(storage_router)
app.include_router(billing.router)
app.include_router(data.router)
app.include_router(meta.router)
app.include_router(pulse_enterprise_router)
app.include_router(competitive_settings_router)
app.include_router(whatsapp_router)
app.include_router(oracle_api_router)
app.include_router(ingestion_router)
app.include_router(demand_radar_router)
app.include_router(county_mapper_router)
app.include_router(county_mapper_api)
app.include_router(settings_router)

def _competitive_page(request: Request, template_name: str, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    if current_user is None:
        return RedirectResponse(url="/login", status_code=302)
    _ws = _get_active_workspace(db, current_user, request=request)
    _plan = _effective_plan(_ws, current_user, db=db)
    ctx = {"request": request, "current_user": current_user, "workspaces": _get_workspaces_for_user(db, current_user.id), "current_workspace_id": str(_ws.id) if _ws else None, "is_admin": _is_admin(current_user), "plan_code": _plan["code"]}
    try:
        return templates.TemplateResponse(template_name, ctx)
    except Exception as e:
        print(f"TemplateNotFound: {template_name} - falling back to dashboard.html - {e}")
        return templates.TemplateResponse("dashboard.html", {**ctx, "missing_template": template_name})

@app.get("/competitive", response_class=HTMLResponse)
def competitive_home(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitive_dashboard.html", current_user, db)
@app.get("/competitive/dashboard", response_class=HTMLResponse)
def competitive_dashboard(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitive_dashboard.html", current_user, db)
@app.get("/competitive/competitors", response_class=HTMLResponse)
def competitive_competitors(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitors.html", current_user, db)
@app.get("/competitive/competitors/{competitor_id}", response_class=HTMLResponse)
def competitive_profile(request: Request, competitor_id: int, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    if current_user is None:
        return RedirectResponse(url="/login", status_code=302)
    _ws = _get_active_workspace(db, current_user, request=request)
    _plan = _effective_plan(_ws, current_user, db=db)
    ctx = {"request": request, "current_user": current_user, "competitor_id": competitor_id, "workspaces": _get_workspaces_for_user(db, current_user.id), "current_workspace_id": str(_ws.id) if _ws else None, "is_admin": _is_admin(current_user), "plan_code": _plan["code"]}
    try:
        return templates.TemplateResponse("competitive_engine/competitor_profile.html", ctx)
    except Exception as e:
        print(f"TemplateNotFound: competitor_profile.html - falling back to dashboard.html - {e}")
        return templates.TemplateResponse("dashboard.html", {**ctx, "missing_template": "competitive_engine/competitor_profile.html"})
@app.get("/competitive/discover", response_class=HTMLResponse)
def competitive_discover(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitor_discovery.html", current_user, db)
@app.get("/competitive/monitoring", response_class=HTMLResponse)
def competitive_monitoring(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitive_monitoring.html", current_user, db)
@app.get("/competitive/alerts", response_class=HTMLResponse)
def competitive_alerts(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitive_alerts.html", current_user, db)
@app.get("/competitive/market-position", response_class=HTMLResponse)
def competitive_market_position(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/market_position.html", current_user, db)
@app.get("/competitive/pricing", response_class=HTMLResponse)
def competitive_pricing(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/pricing_intelligence.html", current_user, db)
@app.get("/competitive/products", response_class=HTMLResponse)
def competitive_products(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/product_intelligence.html", current_user, db)
@app.get("/competitive/customer", response_class=HTMLResponse)
def competitive_customer(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/customer_intelligence.html", current_user, db)
@app.get("/competitive/strategy", response_class=HTMLResponse)
def competitive_strategy(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/strategic_analysis.html", current_user, db)
@app.get("/competitive/threats", response_class=HTMLResponse)
def competitive_threats(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/threats_opportunities.html", current_user, db)
@app.get("/competitive/battlecards", response_class=HTMLResponse)
def competitive_battlecards(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/battlecards.html", current_user, db)
@app.get("/competitive/reports", response_class=HTMLResponse)
def competitive_reports(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitive_reports.html", current_user, db)
@app.get("/competitive/library", response_class=HTMLResponse)
def competitive_library(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/intelligence_library.html", current_user, db)
@app.get("/competitive/settings", response_class=HTMLResponse)
def competitive_settings(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _competitive_page(request, "competitive_engine/competitive_settings.html", current_user, db)

app.include_router(pages_router)

@app.get("/privacy", response_class=HTMLResponse)
def privacy_page(request: Request):
    return templates.TemplateResponse("privacy.html", {"request": request})
@app.get("/terms", response_class=HTMLResponse)
def terms_page(request: Request):
    return templates.TemplateResponse("terms.html", {"request": request})
@app.get("/dpa", response_class=HTMLResponse)
def dpa_page(request: Request):
    return templates.TemplateResponse("dpa.html", {"request": request})
@app.get("/about", response_class=HTMLResponse)
def about_page(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})
@app.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional)):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("signup.html", {"request": request})
@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional)):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("signup.html", {"request": request})
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional)):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})
@app.get("/signin", response_class=HTMLResponse)
def signin_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional)):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})
@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return templates.TemplateResponse("forgot.html", {"request": request})
@app.get("/forgot", response_class=HTMLResponse)
def forgot_alias_page(request: Request):
    return templates.TemplateResponse("forgot.html", {"request": request})
@app.get("/auth/login", response_class=HTMLResponse)
def auth_login_alias(request: Request):
    return RedirectResponse(url="/login", status_code=302)
@app.get("/auth/signin", response_class=HTMLResponse)
def auth_signin_alias(request: Request):
    return RedirectResponse(url="/login", status_code=302)
@app.get("/auth/register", response_class=HTMLResponse)
def auth_register_alias(request: Request):
    return RedirectResponse(url="/signup", status_code=302)
@app.get("/auth/signup", response_class=HTMLResponse)
def auth_signup_alias(request: Request):
    return RedirectResponse(url="/signup", status_code=302)
@app.get("/auth/create-account", response_class=HTMLResponse)
def auth_create_account_alias(request: Request):
    return RedirectResponse(url="/signup", status_code=302)
@app.get("/auth/forgot-password", response_class=HTMLResponse)
def auth_forgot_alias(request: Request):
    return RedirectResponse(url="/forgot-password", status_code=302)
@app.get("/auth/forgot", response_class=HTMLResponse)
def auth_forgot_short_alias(request: Request):
    return RedirectResponse(url="/forgot-password", status_code=302)
@app.get("/auth/reset-password", response_class=HTMLResponse)
def auth_reset_alias(request: Request):
    return RedirectResponse(url="/forgot-password", status_code=302)
@app.get("/pricing", response_class=HTMLResponse)
def pricing_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    _ws = _get_active_workspace(db, current_user, request=request) if current_user else None
    _plan = _effective_plan(_ws, current_user, db=db) if current_user else {"code": "FREE"}
    ctx = {"request": request, "current_user": current_user, "is_admin": _is_admin(current_user), "plan_code": _plan["code"]}
    if current_user:
        ctx["workspaces"] = _get_workspaces_for_user(db, current_user.id)
        ctx["current_workspace_id"] = str(_ws.id) if _ws else None
    return templates.TemplateResponse("pricing.html", ctx)
@app.get("/pricing-data")
def pricing_data_alias():
    return {"plans": [
        {"code": "FREE", "name": "Free", "monthly": 0, "annual": 0, "workspaces": 1, "members": 2, "credits_per_month": 50, "engines": 3, "engine_keys": ["competitive", "demand", "pricing"]},
        {"code": "BASIC", "name": "Starter", "monthly": 500, "annual": 5000, "workspaces": 2, "members": 5, "credits_per_month": 500, "engines": 6, "engine_keys": ["competitive", "demand", "pricing", "location", "consumer", "risk"]},
        {"code": "PROFESSIONAL", "name": "Pro", "monthly": 1500, "annual": 15000, "workspaces": 5, "members": 15, "credits_per_month": 2000, "engines": 10, "engine_keys": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai"]},
        {"code": "ENTERPRISE", "name": "Enterprise", "monthly": 5000, "annual": 50000, "workspaces": None, "members": None, "credits_per_month": None, "engines": 13, "engine_keys": ["competitive", "demand", "pricing", "location", "consumer", "risk", "policy", "knowledge", "reports", "ai", "export", "funding", "local_sales"]},
    ]}
@app.get("/welcome", response_class=HTMLResponse)
def welcome_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional)):
    if current_user is not None:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse("landing.html", {"request": request})
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_alias(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional)):
    if current_user is None:
        return RedirectResponse(url="/login", status_code=302)
    return RedirectResponse(url="/", status_code=302)
@app.get("/", response_class=HTMLResponse)
def root(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    if current_user is None:
        return RedirectResponse(url="/login", status_code=302)
    workspaces_list = _get_workspaces_for_user(db, current_user.id)
    if not workspaces_list:
        return RedirectResponse(url="/workspaces?onboarding=1", status_code=302)
    active_ws = _get_active_workspace(db, current_user, request=request)
    cur_wid = str(active_ws.id) if active_ws else None
    try:
        from app.core.plans import ROUTE_TO_ENGINE
        plan_dict = _effective_plan(active_ws, current_user, db=db)
        allowed = plan_dict["engines"]
        plan_code = plan_dict["code"]
    except Exception:
        allowed = ["competitive", "demand", "pricing"]
        plan_code = "FREE"
        from app.core.plans import ROUTE_TO_ENGINE
    cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=48)
    real_count = 0
    try:
        source_col = getattr(MarketMetric, "source", None)
        if source_col is not None:
            real_count = db.exec(select(func.count()).select_from(MarketMetric).where(MarketMetric.created_at >= cutoff, MarketMetric.product.is_not(None), MarketMetric.product != "", func.coalesce(source_col, "").not_ilike("%seed%"), func.coalesce(source_col, "").not_ilike("%fake%"), func.coalesce(source_col, "").not_ilike("%demo%"))).first() or 0
        else:
            real_count = db.exec(select(func.count()).select_from(MarketMetric).where(MarketMetric.created_at >= cutoff, MarketMetric.product.is_not(None), MarketMetric.product != "")).first() or 0
    except Exception:
        try: db.rollback()
        except Exception: pass
        try: real_count = db.exec(select(func.count()).select_from(MarketMetric).where(MarketMetric.created_at >= cutoff)).first() or 0
        except Exception:
            try: db.rollback()
            except Exception: pass
            real_count = 0
    API = {}
    API["prices"] = "/api/data/prices"
    API["demand"] = "/api/data/demand"
    API["companies"] = "/api/data/companies"
    API["county_stats"] = "/api/data/county-stats"
    API["sectors"] = "/api/data/sectors"
    API["opportunities"] = "/api/data/opportunities"
    API["analyze"] = "/api/analyze"
    API["chat"] = "/api/chat"
    API["download"] = "/api/download"
    API["export"] = "/api/export"
    API["get_sectors"] = "/api/meta/sectors"
    API["get_counties"] = "/api/meta/counties"
    API["get_subcounties"] = "/api/meta/subcounties"
    API["trending"] = "/analysis/trending"
    API["search"] = "/analysis/search"
    API["logout"] = "/auth/logout"
    API["login"] = "/login"
    def safe_count(stmt):
        try:
            result = db.exec(stmt).first()
            if result is None: return 0
            if isinstance(result, (list, tuple)): return result[0] or 0
            return result or 0
        except Exception:
            try: db.rollback()
            except Exception: pass
            return 0
    competitor_count = 0
    try:
        from app.modules.competitive_engine.database import get_db as _comp_get_db
        _comp_db = next(_comp_get_db())
        try:
            from app.modules.competitive_engine import models as _comp_models
            from sqlalchemy import select as _sa_select, func as _sa_func
            _stmt = _sa_select(_sa_func.count(_comp_models.Competitor.id)).where(_comp_models.Competitor.is_active.is_(True))
            if hasattr(_comp_models.Competitor, "workspace_id") and cur_wid is not None:
                _stmt = _stmt.where(_comp_models.Competitor.workspace_id == str(cur_wid))
            competitor_count = _comp_db.scalar(_stmt) or 0
        finally:
            try: _comp_db.close()
            except Exception: pass
    except Exception:
        competitor_count = safe_count(select(func.count()).select_from(Competitor))
    from app.modules.pricing_engine.models import ProductPrice
    p1 = safe_count(select(func.count()).select_from(PriceData))
    p2 = safe_count(select(func.count()).select_from(ProductPrice))
    p3 = safe_count(select(func.count()).select_from(MarketMetric))
    price_count = max(p1, p2, p3)
    business_count = safe_count(select(func.count()).select_from(Company))
    metric_count = safe_count(select(func.count()).select_from(MarketMetric))
    news_count = safe_count(select(func.count()).select_from(NewsArticle))
    risk_count = safe_count(select(func.count()).select_from(Risk))
    social_count = safe_count(select(func.count()).select_from(SocialMention))
    report_count = safe_count(select(func.count()).select_from(Report))
    knowledge_count = safe_count(select(func.count()).select_from(KnowledgeChunk))
    export_count = safe_count(select(func.count()).select_from(ExportOpportunity))
    county_count = safe_count(select(func.count()).select_from(func.distinct(MarketMetric.county)))
    policy_count = news_count
    modules = []
    modules.append({"key": "Competitive Engine", "name": "Competitor Watch", "route": "/competitive", "icon": "🎯", "count": competitor_count})
    modules.append({"key": "Pricing Engine", "name": "Price & Production", "route": "/price-oracle", "icon": "💰", "count": price_count})
    modules.append({"key": "Market Engine", "name": "Demand Radar", "route": "/market/demand", "icon": "📈", "count": metric_count})
    modules.append({"key": "Location Engine", "name": "County Mapper", "route": "/county-mapper", "icon": "🗺️", "count": county_count})
    modules.append({"key": "Consumer Engine", "name": "Consumer Pulse", "route": "/voice", "icon": "👥", "count": social_count})
    modules.append({"key": "Core OS", "name": "Risk Alerts", "route": "/market/risk", "icon": "⚠️", "count": risk_count})
    modules.append({"key": "Regulatory Engine", "name": "Policy Watch", "route": "/kb/policy", "icon": "📜", "count": policy_count})
    modules.append({"key": "Core OS", "name": "Funding Radar", "route": "/reports/funding", "icon": "🏦", "count": business_count})
    modules.append({"key": "Business OS", "name": "Export Navigator", "route": "/market/export", "icon": "🚢", "count": export_count})
    modules.append({"key": "Business OS", "name": "Local Sales", "route": "/market/local-sales", "icon": "🛒", "count": export_count})
    modules.append({"key": "Core OS", "name": "Knowledge Base", "route": "/kb", "icon": "📚", "count": knowledge_count})
    modules.append({"key": "Report Builder", "name": "Report Builder", "route": "/reports", "icon": "📑", "count": report_count})
    modules.append({"key": "AI Insights", "name": "AI Insights", "route": "/ai", "icon": "🧠", "count": knowledge_count})
    if not _is_admin(current_user):
        modules = [m for m in modules if ROUTE_TO_ENGINE.get(m["route"], "competitive") in allowed]
    data_payload = {}
    data_payload["last_updated"] = datetime.now(UTC).strftime("%Y-%m-%d %H:%M")
    data_payload["stats"] = {"insights_generated": metric_count, "reports_exported": report_count}
    data_payload["modules"] = modules
    data_payload["has_real_data"] = real_count > 0
    data_payload["real_count"] = real_count
    return templates.TemplateResponse("dashboard.html", {"request": request, "API": API, "data": data_payload, "dashboard": data_payload, "current_user": current_user, "workspaces": workspaces_list, "current_workspace_id": cur_wid, "active_workspace": active_ws, "is_admin": _is_admin(current_user), "plan_code": plan_code, "allowed_engines": allowed})
@app.post("/api/run-scraper")
def run_scraper():
    from app.modules.cron.jobs import scrape_kpin_prices
    try:
        result = scrape_kpin_prices()
        return {"status": "ok", "source": "KPIN", "result": result}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "source": "KPIN", "error": str(e)}
@app.get("/health")
def health():
    return {"status": "ok", "version": "2.6.4"}
@app.get("/api/debug/whoami")
def debug_whoami(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    from app.core.plans import ADMIN_EMAILS, is_admin as _plans_is_admin
    ws = _get_active_workspace(db, current_user, request=request)
    plan = _effective_plan(ws, current_user, db=db)
    return {"email_in_db": getattr(current_user, "email", None), "is_admin_plans_py": _plans_is_admin(current_user), "is_admin_main_py_hardcoded": _is_admin(current_user), "admin_emails_loaded": sorted(list(ADMIN_EMAILS)), "admin_email_env_raw": os.getenv("ADMIN_EMAIL"), "active_workspace_id": str(ws.id) if ws else None, "active_workspace_found": ws is not None, "active_workspace_plan_in_db": getattr(ws, "plan", None) if ws else None, "effective_plan": plan["code"], "effective_engines": plan["engines"], "module_count_should_be": len(plan["engines"])}
# ============================================================
# PRICE & PRODUCTION ORACLE — Added only, nothing else touched
# Serves app/templates/price_oracle.html
# Does NOT override /market/prices (that stays in pricing_engine_router)
# New entry point: /price-oracle
# ============================================================
def _price_oracle_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    if current_user is None:
        return RedirectResponse(url="/login", status_code=302)
    _ws = _get_active_workspace(db, current_user, request=request)
    _plan = _effective_plan(_ws, current_user, db=db)
    ctx = {"request": request, "current_user": current_user, "workspaces": _get_workspaces_for_user(db, current_user.id), "current_workspace_id": str(_ws.id) if _ws else None, "is_admin": _is_admin(current_user), "plan_code": _plan["code"]}
    try:
        return templates.TemplateResponse("price_oracle.html", ctx)
    except Exception as e:
        print(f"TemplateNotFound: price_oracle.html - falling back to dashboard.html - {e}")
        return templates.TemplateResponse("dashboard.html", {**ctx, "missing_template": "price_oracle.html"})

@app.get("/price-oracle", response_class=HTMLResponse)
def price_oracle_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _price_oracle_page(request, current_user, db)

@app.get("/price-production-oracle", response_class=HTMLResponse)
def price_production_oracle_page(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _price_oracle_page(request, current_user, db)

@app.get("/oracle", response_class=HTMLResponse)
def oracle_alias(request: Request, current_user: Optional[AuthUser] = Depends(get_current_user_optional), db: Session = Depends(get_db)):
    return _price_oracle_page(request, current_user, db)

@app.get("/api/production/guide")
def api_production_guide(
    commodity: str = Query("", description="Commodity e.g. Pigs"),
    product: str = Query("", description="Alias for commodity"),
    county: str = Query("", description="County e.g. Turkana")
):
    prod = commodity or product
    return get_guide_with_county(prod, county)

# --- PUBLIC TEASER: /market/demand-preview ---
@app.get("/market/demand-preview", response_class=HTMLResponse)
def demand_preview_page(request: Request):
    # NO login check on purpose - this is marketing
    return templates.TemplateResponse("market_demand_preview.html", {"request": request})

@app.get("/api/public/demand-preview")
def public_demand_preview(db: Session = Depends(get_db)):
    # Only 3, only safe fields, no source_url, no company details
    try:
        from app.modules.demand_radar.models import DemandSignal
        rows = db.exec(select(DemandSignal).order_by(DemandSignal.created_at.desc()).limit(3)).all()
        return {"signals": [{
            "title": r.title,
            "signal_type": getattr(r, "signal_type", None),
            "sector": getattr(r, "sector", None),
            "buying_stage": getattr(r, "buying_stage", None),
            "intent_score": getattr(r, "intent_score", 0),
            "source": getattr(r, "source", "Verified source"),
            # deliberately NO source_url, NO company, NO description, NO volume
        } for r in rows]}
    except Exception as e:
        return {"signals": [], "error": str(e)}
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
