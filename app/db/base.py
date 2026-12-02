# app/db/base.py - compatibility shim, forwards to real DB
from app.core.database import Base, engine, SessionLocal, get_db

__all__ = ["Base", "engine", "SessionLocal", "get_db"]
