from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List, Optional

from database import get_db_dependency
from engine import (
    ingest_event,
    compute_worker_metrics,
    compute_workstation_metrics,
    compute_factory_metrics
)
from api.schemas import (
    EventIngestRequest,
    EventIngestResponse,
    WorkerMetrics,
    WorkstationMetrics,
    FactoryMetrics
)
from config import settings

router = APIRouter()


@router.post("/events/ingest", response_model=EventIngestResponse, status_code=201)
def ingest_event_endpoint(
    event: EventIngestRequest,
    db: Session = Depends(get_db_dependency)
):
    """
    Ingest AI event from CV system (Satisfies ALL Constraints)
    
    **Architectural Guarantees:**
    - Idempotent: Same event twice → same result (Constraint #3)
    - Bounded rebuild: Only affected worker's timeline rebuilt (Constraint #2)
    - Immutable: Raw event append-only (Constraint #1)
    
    **Returns:**
    - 201 Created: New event ingested
    - 200 OK: Duplicate event (idempotent)
    - 400 Bad Request: Validation error
    - 500 Internal Server Error: Database error
    """
    try:
        result = ingest_event(event.dict(), db)
        
        return EventIngestResponse(
            status=result["status"],
            event_id=result["event_id"],
            timeline_segments_affected=result["timeline_segments_affected"],
            message=f"Event ingested successfully ({'new' if result['status'] == 'created' else 'duplicate'})"
        )
    
    except ValueError as e:
        # Validation error
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        # Unexpected error
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")


@router.get("/metrics/workers", response_model=List[WorkerMetrics])
def get_worker_metrics(
    worker_id: Optional[str] = Query(None, description="Filter by specific worker"),
    start_time: datetime = Query(..., description="Start of time window (ISO 8601, REQUIRED)"),
    end_time: datetime = Query(..., description="End of time window (ISO 8601, REQUIRED)"),
    min_confidence: float = Query(
        0.0, 
        ge=0.0, 
        le=1.0, 
        description="Minimum confidence threshold (Constraint #6)"
    ),
    db: Session = Depends(get_db_dependency)
):
    """
    Get worker-level productivity metrics (Constraints #4, #5, #6)
    
    **Required:** start_time and end_time (Constraint #5: Time Window Semantics)
    
    **Metrics:**
    - Active time (working state)
    - Idle time
    - Utilization % = active / (active + idle)
    - Units produced
    - Units/hour
    
    **Filters:**
    - worker_id: Specific worker or all workers
    - min_confidence: Exclude low-confidence events
    """
    try:
        metrics = compute_worker_metrics(
            db=db,
            worker_id=worker_id,
            start_time=start_time,
            end_time=end_time,
            min_confidence=min_confidence
        )
        
        return metrics
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Metrics computation failed: {str(e)}")


@router.get("/metrics/workstations", response_model=List[WorkstationMetrics])
def get_workstation_metrics(
    workstation_id: Optional[str] = Query(None, description="Filter by specific workstation"),
    start_time: datetime = Query(..., description="Start of time window (REQUIRED)"),
    end_time: datetime = Query(..., description="End of time window (REQUIRED)"),
    min_confidence: float = Query(0.0, ge=0.0, le=1.0, description="Minimum confidence"),
    db: Session = Depends(get_db_dependency)
):
    """
    Get workstation-level productivity metrics (Constraints #4, #5, #6)
    
    **Required:** start_time and end_time (Constraint #5)
    
    **Metrics:**
    - Occupancy (total time in use)
    - Utilization % = occupancy / observation_time
    - Throughput (units produced)
    - Throughput rate (units/hour)
    """
    try:
        metrics = compute_workstation_metrics(
            db=db,
            workstation_id=workstation_id,
            start_time=start_time,
            end_time=end_time,
            min_confidence=min_confidence
        )
        
        return metrics
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Metrics computation failed: {str(e)}")


@router.get("/metrics/factory", response_model=FactoryMetrics)
def get_factory_metrics(
    start_time: datetime = Query(..., description="Start of time window (REQUIRED)"),
    end_time: datetime = Query(..., description="End of time window (REQUIRED)"),
    min_confidence: float = Query(0.0, ge=0.0, le=1.0, description="Minimum confidence"),
    db: Session = Depends(get_db_dependency)
):
    """
    Get factory-level aggregate metrics (Constraints #4, #5, #6)
    
    **Required:** start_time and end_time (Constraint #5)
    
    **Metrics:**
    - Total productive time
    - Total units produced
    - Average worker utilization
    - Average throughput rate
    """
    try:
        metrics = compute_factory_metrics(
            db=db,
            start_time=start_time,
            end_time=end_time,
            min_confidence=min_confidence
        )
        
        return metrics
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Metrics computation failed: {str(e)}")
