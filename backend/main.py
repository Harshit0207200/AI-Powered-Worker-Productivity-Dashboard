from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import sys
import os

# Add backend directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from database import init_db
from api import metrics_router, admin_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager
    
    Runs on startup and shutdown to manage resources.
    """
    # Startup
    print(f"🚀 Starting {settings.app_name} v{settings.app_version}")
    init_db()
    print("✅ Database initialized")
    
    yield
    
    # Shutdown
    print("👋 Shutting down gracefully")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="""
    ## Production-Grade Manufacturing Analytics API
    
    AI-powered worker productivity analytics system with:
    - Event ingestion from CV cameras
    - Real-time timeline reconstruction
    - Comprehensive productivity metrics
    
    ### Architectural Guarantees
    
    1. **Immutable Source of Truth**: Raw events never modified
    2. **Bounded Recomputation**: Worker-scoped timeline rebuilds
    3. **Deterministic Metrics**: Same events → same output
    4. **Read-Optimized**: Metrics from pre-aggregated timelines
    5. **Time Window Semantics**: All metrics support time ranges
    6. **Confidence-Aware**: Filter by ML model confidence
    7. **Production-Ready**: Handles out-of-order, duplicates, late arrivals
    
    ### Endpoints
    
    - `POST /events/ingest` - Ingest AI event from CV system
    - `GET /metrics/workers` - Worker productivity metrics
    - `GET /metrics/workstations` - Workstation utilization metrics
    - `GET /metrics/factory` - Factory-level aggregates
    - `POST /admin/seed-data` - Generate dummy data for demo
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(metrics_router, prefix=settings.api_prefix, tags=["Metrics & Ingestion"])
app.include_router(admin_router, prefix=settings.api_prefix, tags=["Admin"])


@app.get("/")
def root():
    """
    API root endpoint
    """
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "operational",
        "docs": "/docs",
        "endpoints": {
            "ingestion": f"{settings.api_prefix}/events/ingest",
            "worker_metrics": f"{settings.api_prefix}/metrics/workers",
            "workstation_metrics": f"{settings.api_prefix}/metrics/workstations",
            "factory_metrics": f"{settings.api_prefix}/metrics/factory",
            "seed_data": f"{settings.api_prefix}/admin/seed-data"
        }
    }


@app.get("/health")
def health_check():
    """
    Health check endpoint (for load balancers)
    """
    return {
        "status": "healthy",
        "database": settings.database_url.split("///")[0]  # Hide full path
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )
