"""Database configuration for Competitive Engine."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# ============================================================
# FIX: Single source of truth for the database.
# Was: this module created its OWN engine, with fallback
#   sqlite:///./evidlens.db
# That meant Competitive Engine could write to a different
# database than main.py reads from - home said 3, Competitive
# said 0 evidence.
# Now: reuse the ONE engine from app.core.db (the engine
# main.py / init_db() uses). Fallback only if that import
# is unavailable, e.g. in a standalone test.
# ============================================================

try:
    from app.core.db import engine

except Exception:
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "sqlite:///./evidlens.db"
    )

    connect_args = {}

    if DATABASE_URL.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args=connect_args,
    )

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()

def init_db():
    # FIX: import ALL models before create_all, otherwise their
    # tables are never created.
    # Was: only `from . import models`
    # That left competitive_settings / competitive_integrations
    # missing -> GET /api/competitive/settings 500ed with
    # `relation "competitive_settings" does not exist`.
    # Now: models + settings_models, so every Competitive table
    # exists on startup.
    from . import models  # noqa: F401
    from . import settings_models  # noqa: F401

    Base.metadata.create_all(bind=engine)
