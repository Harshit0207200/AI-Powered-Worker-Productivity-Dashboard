from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional


# Event Models

class EventIngestRequest(BaseModel):
    """
    Event ingestion request (from CV system)
    """
    timestamp: datetime = Field(..., description="When camera captured this event (ISO 8601)")
    worker_id: str = Field(..., description="Worker identifier (e.g., 'W1')")
    workstation_id: str = Field(..., description="Workstation identifier (e.g., 'S3')")
    event_type: str = Field(..., description="Event type: working, idle, absent, product_count")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model confidence [0.0, 1.0]")
    count: Optional[int] = Field(None, description="Units produced (required for product_count)")
    model_version: Optional[str] = Field("v1.0", description="CV model version")
    camera_id: Optional[str] = Field(None, description="Camera identifier")
    
    @validator("event_type")
    def validate_event_type(cls, v):
        valid_types = ["working", "idle", "absent", "product_count"]
        if v not in valid_types:
            raise ValueError(f"event_type must be one of {valid_types}")
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "timestamp": "2026-01-22T10:15:00Z",
                "worker_id": "W1",
                "workstation_id": "S3",
                "event_type": "working",
                "confidence": 0.93
            }
        }


class EventIngestResponse(BaseModel):
    """
    Event ingestion response
    """
    status: str = Field(..., description="created or duplicate")
    event_id: str = Field(..., description="UUID of event")
    timeline_segments_affected: int = Field(..., description="Number of timeline segments rebuilt")
    message: Optional[str] = Field(None, description="Additional information")


# Metrics Models

class WorkerMetrics(BaseModel):
    """Worker-level productivity metrics"""
    worker_id: str
    worker_name: str
    active_time_seconds: float = Field(..., description="Time in 'working' state")
    idle_time_seconds: float = Field(..., description="Time in 'idle' state")
    utilization_percent: float = Field(..., description="active / (active + idle) * 100")
    units_produced: int = Field(..., description="Total units produced")
    units_per_hour: float = Field(..., description="Production rate")
    total_time_seconds: float = Field(..., description="active + idle")


class WorkstationMetrics(BaseModel):
    """Workstation-level productivity metrics"""
    workstation_id: str
    workstation_name: str
    occupancy_seconds: float = Field(..., description="Time any worker was at station")
    utilization_percent: float = Field(..., description="occupancy / observation_time * 100")
    throughput: int = Field(..., description="Total units produced at station")
    throughput_rate: float = Field(..., description="units / occupancy_hours")


class FactoryMetrics(BaseModel):
    """Factory-level aggregate metrics"""
    total_productive_time_seconds: float = Field(..., description="Sum of all 'working' durations")
    total_productive_time_hours: float
    total_units_produced: int
    avg_worker_utilization_percent: float = Field(..., description="Average utilization across workers")
    avg_throughput_rate: float = Field(..., description="Average units/hour across workers")
    num_workers: int = Field(..., description="Total workers in system")
    num_workstations: int = Field(..., description="Total workstations in system")
    active_workers: int = Field(..., description="Workers with activity in time window")


# Admin Models

class SeedDataRequest(BaseModel):
    """Request to seed dummy data"""
    num_days: int = Field(7, ge=1, le=30, description="Number of days of data to generate")
    events_per_worker_per_day: int = Field(100, ge=10, le=500, description="Event density")


class SeedDataResponse(BaseModel):
    """Response from seed data operation"""
    workers_created: int
    workstations_created: int
    events_created: int
    timeline_segments_created: int
    message: str
