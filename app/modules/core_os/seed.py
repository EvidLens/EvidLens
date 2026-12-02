# app/modules/core_os/seed.py
# Runner for core_os. Reads seed_data.py and inserts into DB.
# Safe to run on every deploy - skips existing names, no duplicates.

import json
from sqlmodel import Session, select, SQLModel
from app.core.db import engine
from app.modules.core_os.models import Funder, ReportTemplate
from app.modules.core_os.seed_data import FUNDER_SEED, TEMPLATE_SEED

def ensure_core_os_seed():
    # 1. Create tables if missing
    SQLModel.metadata.create_all(
        engine, tables=[Funder.__table__, ReportTemplate.__table__]
    )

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
