from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any

from database.models import EventDuration, Event, Worker, Workstation
from config import settings


def compute_worker_metrics(
    db: Session,
    worker_id: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    min_confidence: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Compute worker-level metrics (Constraints #4, #5, #6)
    
    Metrics computed from event_durations table ONLY (Constraint #4: Read-Optimized)
    
    Returns list of:
    {
        "worker_id": str,
        "worker_name": str,
        "active_time_seconds": float,  # Total time in "working" state
        "idle_time_seconds": float,    # Total time in "idle" state
        "utilization_percent": float,   # active / (active + idle) * 100
        "units_produced": int,          # From product_count events
        "units_per_hour": float,        # units / total_hours
        "total_time_seconds": float
    }
    """
    # Base query with confidence filter (Constraint #6)
    query = db.query(
        EventDuration.worker_id,
        EventDuration.state,
        func.sum(EventDuration.duration_seconds).label("total_seconds")
    )
    
    # Filter by confidence if specified
    if min_confidence > 0.0:
        query = query.filter(EventDuration.confidence_avg >= min_confidence)
    
    # Filter by worker
    if worker_id:
        query = query.filter(EventDuration.worker_id == worker_id)
    
    # Filter by time window (Constraint #5: Time Window Semantics)
    if start_time and end_time:
        # Include durations that overlap the query window
        query = query.filter(
            and_(
                EventDuration.start_time < end_time,
                EventDuration.end_time > start_time
            )
        )
    
    query = query.group_by(EventDuration.worker_id, EventDuration.state)
    
    results = query.all()
    
    # Group by worker
    worker_data = {}
    for row in results:
        if row.worker_id not in worker_data:
            worker_data[row.worker_id] = {
                "working": 0.0,
                "idle": 0.0,
                "absent": 0.0
            }
        worker_data[row.worker_id][row.state] = row.total_seconds
    
    # Compute metrics for each worker
    metrics = []
    for wid, times in worker_data.items():
        # Get worker name
        worker = db.query(Worker).filter(Worker.worker_id == wid).first()
        
        # Compute basic times
        active_time = times["working"]
        idle_time = times["idle"]
        total_time = active_time + idle_time  # Exclude absent time from utilization denominator
        
        # Utilization = active / (active + idle)
        utilization = (active_time / total_time * 100) if total_time > 0 else 0.0
        
        # Count units produced from events
        units_query = db.query(func.sum(Event.count)).filter(
            Event.worker_id == wid,
            Event.event_type == "product_count"
        )
        
        if min_confidence > 0.0:
            units_query = units_query.filter(Event.confidence >= min_confidence)
        
        if start_time and end_time:
            units_query = units_query.filter(
                and_(Event.timestamp >= start_time, Event.timestamp <= end_time)
            )
        
        units_produced = units_query.scalar() or 0
        
        # Units per hour
        total_hours = total_time / 3600 if total_time > 0 else 0
        units_per_hour = units_produced / total_hours if total_hours > 0 else 0.0
        
        metrics.append({
            "worker_id": wid,
            "worker_name": worker.name if worker else "Unknown",
            "active_time_seconds": active_time,
            "idle_time_seconds": idle_time,
            "utilization_percent": round(utilization, 2),
            "units_produced": int(units_produced),
            "units_per_hour": round(units_per_hour, 2),
            "total_time_seconds": total_time
        })
    
    return metrics


def compute_workstation_metrics(
    db: Session,
    workstation_id: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    min_confidence: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Compute workstation-level metrics (Constraints #4, #5, #6)
    
    Returns list of:
    {
        "workstation_id": str,
        "workstation_name": str,
        "occupancy_seconds": float,      # Total time any worker was at station
        "utilization_percent": float,     # occupancy / total_observation_time * 100
        "throughput": int,                # Total units produced at station
        "throughput_rate": float          # units / occupancy_hours
    }
    """
    # Occupancy = sum of all durations at this workstation
    query = db.query(
        EventDuration.workstation_id,
        func.sum(EventDuration.duration_seconds).label("occupancy_seconds")
    )
    
    # Filter by confidence
    if min_confidence > 0.0:
        query = query.filter(EventDuration.confidence_avg >= min_confidence)
    
    # Filter by workstation
    if workstation_id:
        query = query.filter(EventDuration.workstation_id == workstation_id)
    
    # Filter by time window
    if start_time and end_time:
        query = query.filter(
            and_(
                EventDuration.start_time < end_time,
                EventDuration.end_time > start_time
            )
        )
    
    query = query.group_by(EventDuration.workstation_id)
    
    results = query.all()
    
    # Compute metrics for each workstation
    metrics = []
    for row in results:
        # Get workstation name
        station = db.query(Workstation).filter(Workstation.workstation_id == row.workstation_id).first()
        
        occupancy_seconds = row.occupancy_seconds or 0.0
        
        # Utilization = occupancy / total observation time
        if start_time and end_time:
            observation_seconds = (end_time - start_time).total_seconds()
            utilization = (occupancy_seconds / observation_seconds * 100) if observation_seconds > 0 else 0.0
        else:
            utilization = 0.0  # Can't compute without time window
        
        # Throughput = units produced at this station
        throughput_query = db.query(func.sum(Event.count)).filter(
            Event.workstation_id == row.workstation_id,
            Event.event_type == "product_count"
        )
        
        if min_confidence > 0.0:
            throughput_query = throughput_query.filter(Event.confidence >= min_confidence)
        
        if start_time and end_time:
            throughput_query = throughput_query.filter(
                and_(Event.timestamp >= start_time, Event.timestamp <= end_time)
            )
        
        throughput = throughput_query.scalar() or 0
        
        # Throughput rate
        occupancy_hours = occupancy_seconds / 3600 if occupancy_seconds > 0 else 0
        throughput_rate = throughput / occupancy_hours if occupancy_hours > 0 else 0.0
        
        metrics.append({
            "workstation_id": row.workstation_id,
            "workstation_name": station.name if station else "Unknown",
            "occupancy_seconds": occupancy_seconds,
            "utilization_percent": round(utilization, 2),
            "throughput": int(throughput),
            "throughput_rate": round(throughput_rate, 2)
        })
    
    return metrics


def compute_factory_metrics(
    db: Session,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    min_confidence: float = 0.0
) -> Dict[str, Any]:
    """
    Compute factory-level aggregate metrics (Constraints #4, #5, #6)
    
    Returns:
    {
        "total_productive_time_seconds": float,  # Sum of all "working" durations
        "total_units_produced": int,
        "avg_worker_utilization": float,         # Average of all worker utilizations
        "avg_throughput_rate": float,            # Average units/hour across workers
        "num_workers": int,
        "num_workstations": int
    }
    """
    # Total productive time (all "working" states)
    productive_query = db.query(
        func.sum(EventDuration.duration_seconds)
    ).filter(EventDuration.state == "working")
    
    if min_confidence > 0.0:
        productive_query = productive_query.filter(EventDuration.confidence_avg >= min_confidence)
    
    if start_time and end_time:
        productive_query = productive_query.filter(
            and_(
                EventDuration.start_time < end_time,
                EventDuration.end_time > start_time
            )
        )
    
    total_productive_time = productive_query.scalar() or 0.0
    
    # Total units produced
    units_query = db.query(func.sum(Event.count)).filter(
        Event.event_type == "product_count"
    )
    
    if min_confidence > 0.0:
        units_query = units_query.filter(Event.confidence >= min_confidence)
    
    if start_time and end_time:
        units_query = units_query.filter(
            and_(Event.timestamp >= start_time, Event.timestamp <= end_time)
        )
    
    total_units = units_query.scalar() or 0
    
    # Average worker utilization and throughput
    worker_metrics = compute_worker_metrics(db, None, start_time, end_time, min_confidence)
    
    avg_utilization = sum(w["utilization_percent"] for w in worker_metrics) / len(worker_metrics) if worker_metrics else 0.0
    avg_throughput = sum(w["units_per_hour"] for w in worker_metrics) / len(worker_metrics) if worker_metrics else 0.0
    
    # Count unique workers and workstations
    num_workers = db.query(Worker).count()
    num_workstations = db.query(Workstation).count()
    
    return {
        "total_productive_time_seconds": total_productive_time,
        "total_productive_time_hours": round(total_productive_time / 3600, 2),
        "total_units_produced": int(total_units),
        "avg_worker_utilization_percent": round(avg_utilization, 2),
        "avg_throughput_rate": round(avg_throughput, 2),
        "num_workers": num_workers,
        "num_workstations": num_workstations,
        "active_workers": len(worker_metrics)
    }


# Metric formulas documentation for README
METRIC_FORMULAS = """
# Metric Definitions and Formulas

## Worker Metrics

### Active Time
Formula: SUM(duration_seconds) WHERE state = 'working'
Definition: Total time worker spent in productive work state
Unit: seconds

### Idle Time
Formula: SUM(duration_seconds) WHERE state = 'idle'
Definition: Total time worker was present but not working
Unit: seconds

### Utilization %
Formula: (active_time / (active_time + idle_time)) * 100
Definition: Percentage of available time spent working
Range: [0, 100]
Note: Excludes "absent" time from denominator

### Units Produced
Formula: SUM(event.count) WHERE event_type = 'product_count'
Definition: Total production count from CV model
Unit: count

### Units/Hour
Formula: units_produced / total_hours
Definition: Production rate normalized by time
Unit: units/hour

## Workstation Metrics

### Occupancy
Formula: SUM(duration_seconds) for all workers at this station
Definition: Total time station was in use (any worker)
Unit: seconds

### Utilization %
Formula: (occupancy / observation_time) * 100
Definition: Percentage of time station was occupied
Requires: start_time and end_time parameters

### Throughput
Formula: SUM(event.count) WHERE workstation_id AND event_type = 'product_count'
Definition: Total units produced at this station
Unit: count

### Throughput Rate
Formula: throughput / occupancy_hours
Definition: Production efficiency of station
Unit: units/hour

## Factory Metrics

### Total Productive Time
Formula: SUM(duration_seconds) WHERE state = 'working' (all workers)
Definition: Factory-wide productive time
Unit: seconds

### Total Units Produced
Formula: SUM(event.count) WHERE event_type = 'product_count' (all workers)
Definition: Factory total production
Unit: count

### Average Utilization
Formula: AVG(worker utilizations)
Definition: Mean worker utilization across all workers
Unit: percent

### Average Throughput Rate
Formula: AVG(worker units/hour)
Definition: Mean production rate across all workers
Unit: units/hour

## Assumptions and Edge Cases

1. **Missing End Events**: Open-ended durations capped at settings.max_segment_duration_hours
2. **Absent Workers**: Excluded from utilization denominator (only active+idle counted)
3. **Time Windows**: Durations that overlap query window are included
4. **Confidence Filtering**: Available on all metrics via min_confidence parameter
5. **Determinism**: Same events → same metrics (sorted by event-time)
"""
