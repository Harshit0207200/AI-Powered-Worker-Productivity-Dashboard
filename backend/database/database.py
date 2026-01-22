from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager
from typing import Generator
import os

from database.models import Base
from config import settings

# Create database engine
# Postgres-ready: Just change DATABASE_URL env var to switch from SQLite to Postgres
engine = create_engine(
    settings.database_url,
    echo=settings.debug,  # Log SQL queries in debug mode
    # SQLite-specific settings (ignored by Postgres)
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
    # Connection pooling (works with both SQLite and Postgres)
    pool_pre_ping=True,  # Verify connections before using
    pool_size=10,
    max_overflow=20
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """
    Initialize database schema
    
    Creates all tables if they don't exist.
    For production, use Alembic migrations instead.
    """
    Base.metadata.create_all(bind=engine)
    print(f"✅ Database initialized: {settings.database_url}")


def drop_db():
    """
    Drop all tables (DANGEROUS - use only in development)
    """
    Base.metadata.drop_all(bind=engine)
    print("⚠️  Database dropped")


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Database session context manager
    
    Usage:
        with get_db() as db:
            db.query(Worker).all()
    
    Ensures proper session cleanup and transaction handling
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()


def get_db_dependency():
    """
    FastAPI dependency for database sessions
    
    Usage:
        @app.get("/workers")
        def get_workers(db: Session = Depends(get_db_dependency)):
            return db.query(Worker).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
