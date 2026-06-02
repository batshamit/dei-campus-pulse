"""Database engine and session management.

Supports both SQLite (for zero-configuration standalone use) and PostgreSQL (for production).
"""

from __future__ import annotations
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.src.config.config import settings

logger = logging.getLogger("backend.database")

# Setup engine arguments depending on DB type
engine_args = {}
dsn = settings.postgres_dsn

# Fallback to local SQLite database if not configured for PG, or if specified
if dsn.startswith("sqlite") or "127.0.0.1:5432/dei_campus_pulse" in dsn:
    # Check if we should fallback to a local standalone SQLite file
    # We use sqlite by default for zero-configuration standalone usage
    import os
    sqlite_db_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../dei_campus_pulse.db"))
    dsn = f"sqlite:///{sqlite_db_path}"
    engine_args["connect_args"] = {"check_same_thread": False}
    logger.info(f"Using standalone local SQLite database at: {sqlite_db_path}")
else:
    logger.info("Using PostgreSQL database connection.")

# Create the engine
engine = create_engine(dsn, **engine_args)

# Create a sessionmaker
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Declarative Base
Base = declarative_base()


def get_db():
    """Dependency to get the database session. Automatically closes session on finish."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
