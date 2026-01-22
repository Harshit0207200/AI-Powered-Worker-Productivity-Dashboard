from pydantic_settings import BaseSettings
from pydantic import Field, validator
from typing import Optional
import os


class Settings(BaseSettings):
    """
    Application configuration (environment-based)
    
    Supports development (SQLite) and production (Postgres) with same codebase.
    Configure via .env file or environment variables.
    """
    
    # Application
    app_name: str = "Manufacturing Analytics API"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Database
    database_url: str = Field(
        default="sqlite:///./data/factory.db",
        description="Database connection string. SQLite for dev, Postgres for prod."
    )
    
    # Event Ingestion (Constraint #2: Bounded Recomputation)
    late_arrival_window_hours: int = Field(
        default=24,
        description="Accept events up to N hours late. Reject older events."
    )
    max_segment_duration_hours: int = Field(
        default=2,
        description="Cap open-ended durations (Constraint #5: Time Window Semantics)"
    )
    
    # Metrics (Constraint #6: Confidence-Aware Analytics)
    default_confidence_threshold: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Default minimum confidence for metrics queries"
    )
    
    # Performance
    timeline_rebuild_batch_size: int = Field(
        default=1000,
        description="Max events to process in single timeline rebuild"
    )
    
    # API
    api_prefix: str = "/api/v1"
    cors_origins: list = ["*"]  # Configure properly in production
    
    # Pagination
    default_page_size: int = 20
    max_page_size: int = 100
    
    @validator("database_url")
    def create_data_dir(cls, v):
        """Ensure data directory exists for SQLite"""
        if "sqlite" in v:
            data_dir = os.path.dirname(v.replace("sqlite:///", ""))
            os.makedirs(data_dir, exist_ok=True)
        return v
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()


# Environment-specific configurations
def get_settings() -> Settings:
    """
    FastAPI dependency for settings injection
    
    Usage:
        @app.get("/config")
        def get_config(settings: Settings = Depends(get_settings)):
            return {"database": settings.database_url}
    """
    return settings
