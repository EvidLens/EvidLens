# app/core/database.py - NEW FILE - fixes ModuleNotFoundError
"""Compatibility shim: router.py expects app.core.database, real DB lives in app.db.session"""
try:
    # Try your real location first
    from app.db.session import SessionLocal, engine, Base, get_db  # noqa: F401
except ImportError:
    try:
        from app.db.database import SessionLocal, engine, Base, get_db  # noqa: F401
    except ImportError:
        # Last resort: create it here from DATABASE_URL
        import os
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker, declarative_base

        DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./evidlens.db")
        # Render gives postgres://, SQLAlchemy needs postgresql://
        if DATABASE_URL.startswith("postgres://"):
            DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        Base = declarative_base()

        def get_db():
            db = SessionLocal()
            try:
                yield db
            finally:
                db.close()
