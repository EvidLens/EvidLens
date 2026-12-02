# app/modules/core_os/seed.py
# Runner for core_os. Migrates old tables + seeds. Safe every deploy.

import json
from sqlalchemy import text
from sqlmodel import Session, select, SQLModel
from app.core.db import engine
from app.modules.core_os.models import Funder, ReportTemplate
from app.modules.core_os.seed_data import FUNDER_SEED, TEMPLATE_SEED

def _migrate_core_os_tables():
    """Add missing columns to old tables. create_all() alone won't do this."""
    with engine.connect() as conn:
        # --- report_templates ---
        for col_sql in [
            "ADD COLUMN IF NOT EXISTS series VARCHAR DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS pages VARCHAR DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS audience VARCHAR DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS is_premium BOOLEAN DEFAULT FALSE",
            "ADD COLUMN IF NOT EXISTS description TEXT DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS sections TEXT DEFAULT '[]'",
            "ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT NOW()",
        ]:
            try:
                conn.execute(text(f"ALTER TABLE report_templates {col_sql}"))
                conn.commit()
            except Exception:
                conn.rollback()
        # --- funders ---
        for col_sql in [
            "ADD COLUMN IF NOT EXISTS type VARCHAR DEFAULT 'Bank'",
            "ADD COLUMN IF NOT EXISTS sector VARCHAR DEFAULT 'All Sectors'",
            "ADD COLUMN IF NOT EXISTS county VARCHAR DEFAULT 'All Counties'",
            "ADD COLUMN IF NOT EXISTS min_amount FLOAT DEFAULT 0",
            "ADD COLUMN IF NOT EXISTS max_amount FLOAT DEFAULT 0",
            "ADD COLUMN IF NOT EXISTS rate_display VARCHAR DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS rate_min FLOAT",
            "ADD COLUMN IF NOT EXISTS rate_max FLOAT",
            "ADD COLUMN IF NOT EXISTS rate_type VARCHAR DEFAULT 'indicative_range'",
            "ADD COLUMN IF NOT EXISTS rating FLOAT DEFAULT 4.0",
            "ADD COLUMN IF NOT EXISTS requirements TEXT DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS apply_link VARCHAR DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS source_url VARCHAR DEFAULT ''",
            "ADD COLUMN IF NOT EXISTS verification_status VARCHAR DEFAULT 'indicative'",
            "ADD COLUMN IF NOT EXISTS disclaimer TEXT DEFAULT ''",
        ]:
            try:
                conn.execute(text(f"ALTER TABLE funders {col_sql}"))
                conn.commit()
            except Exception:
                conn.rollback()

def ensure_core_os_seed():
    # 1. Create tables if they don't exist at all
    SQLModel.metadata.create_all(
        engine, tables=[Funder.__table__, ReportTemplate.__table__]
    )
    # 2. Fix old tables missing columns
    _migrate_core_os_tables()

    with Session(engine) as db:
        t_new = 0
        for t in TEMPLATE_SEED:
            exists = db.exec(
                select(ReportTemplate).where(
                    ReportTemplate.report_type == t["report_type"]
                )
            ).first()
            if exists:
                continue
            db.add(
                ReportTemplate(
                    name=t["name"],
                    report_type=t["report_type"],
                    series=t.get("series", ""),
                    pages=t.get("pages", ""),
                    audience=t.get("audience", ""),
                    is_premium=t.get("is_premium", False),
                    description=t.get("description", ""),
                    sections=json.dumps(t.get("sections", [])),
                )
            )
            t_new += 1

        f_new = 0
        for f in FUNDER_SEED:
            exists = db.exec(
                select(Funder).where(Funder.name == f["name"])
            ).first()
            if exists:
                continue
            db.add(Funder(**f))
            f_new += 1

        db.commit()
        total = len(db.exec(select(Funder)).all())
        print(f"CORE_OS SEED: +{t_new} templates, +{f_new} funders, total funders={total}")
        return {
            "templates_added": t_new,
            "funders_added": f_new,
            "funders_total": total,
        }
