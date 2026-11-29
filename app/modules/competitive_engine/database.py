"""Database configuration for Competitive Engine."""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./evidlens.db"
)

# FIX: Do NOT create a second engine. Reuse the central app engine
# from app/core/db.py, otherwise Competitive Engine writes to a
# different connection / DB than the rest of EvidLens.
try:
    from app.core.db import engine  # noqa: F401 - central engine, single source of truth
except Exception:
    # Fallback only if central DB is not available (standalone tests)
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
    from . import models  # noqa

    Base.metadata.create_all(bind=engine)
