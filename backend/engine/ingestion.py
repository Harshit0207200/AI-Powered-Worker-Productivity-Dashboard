from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import hashlib
import uuid

from database.models import Event, EventDuration, Worker, Workstation
from config import settings


def generate_fingerprint(
    worker_id: str,
    timestamp: datetime,
    event_type: str,
    workstation_id: str
) -> str:
    """Content-based hash for deduplication. Same event → same fingerprint."""
    content = f"{worker_id}|{timestamp.isoformat()}|{event_type}|{workstation_id}"
    return hashlib.sha256(content.encode()).hexdigest()


def validate_event(event_data: Dict[str, Any], db: Session) -> tuple[bool, Optional[str]]:
    """Fail-fast validation. Returns (is_valid, error_message)."""
    # 1. Check required fields
    required = ["timestamp", "worker_id", "workstation_id", "event_type", "confidence"]
    for field in required:
        if field not in event_data or event_data[field] is None:
            return False, f"Missing required field: {field}"
    
    # 2. Validate confidence range
    confidence = event_data["confidence"]
    if not (0.0 <= confidence <= 1.0):
        return False, f"Confidence must be in [0.0, 1.0], got {confidence}"
    
    # 3. Validate event_type
    valid_types = ["working", "idle", "absent", "product_count"]
    if event_data["event_type"] not in valid_types:
        return False, f"Invalid event_type. Must be one of {valid_types}"
    
    # 4. Validate worker_id exists
    worker = db.query(Worker).filter(Worker.worker_id == event_data["worker_id"]).first()
    if not worker:
        return False, f"Worker not found: {event_data['worker_id']}"
    
    # 5. Validate workstation_id exists
    station = db.query(Workstation).filter(Workstation.workstation_id == event_data["workstation_id"]).first()
    if not station:
        return False, f"Workstation not found: {event_data['workstation_id']}"
    
    # 6. Validate timestamp not too far in future
    timestamp = event_data["timestamp"]
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    
    max_future = datetime.utcnow() + timedelta(hours=1)
    if timestamp > max_future:
        return False, f"Timestamp too far in future: {timestamp}"
    
    # 7. Validate late arrival window (Constraint #3: Late-Arrival Tolerance)
    min_past = datetime.utcnow() - timedelta(hours=settings.late_arrival_window_hours)
    if timestamp < min_past:
        return False, f"Event too old (>{settings.late_arrival_window_hours}h late): {timestamp}"
    
    # 8. Validate product_count events have count field
    if event_data["event_type"] == "product_count" and "count" not in event_data:
        return False, "product_count events must have 'count' field"
    
    return True, None


def check_duplicate(fingerprint: str, db: Session) -> Optional[str]:
    """Returns event_id if already exists, None otherwise."""
    existing = db.query(Event).filter(Event.fingerprint == fingerprint).first()
    return existing.event_id if existing else None


def insert_event(event_data: Dict[str, Any], db: Session) -> Event:
    """Insert event. Append-only, never update."""
    timestamp = event_data["timestamp"]
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    
    # Generate fingerprint
    fingerprint = generate_fingerprint(
        event_data["worker_id"],
        timestamp,
        event_data["event_type"],
        event_data["workstation_id"]
    )
    
    # Create event
    event = Event(
        event_id=str(uuid.uuid4()),
        timestamp=timestamp,
        processing_time=datetime.utcnow(),
        worker_id=event_data["worker_id"],
        workstation_id=event_data["workstation_id"],
        event_type=event_data["event_type"],
        confidence=event_data["confidence"],
        count=event_data.get("count"),
        model_version=event_data.get("model_version", "v1.0"),
        camera_id=event_data.get("camera_id"),
        fingerprint=fingerprint
    )
    
    db.add(event)
    db.flush()  # Get event_id without committing
    
    return event


def rebuild_timeline(worker_id: str, db: Session) -> int:
    """
    Rebuild timeline for one worker. O(n log n) where n = events for this worker (~1000s).
    
    Sorts events by timestamp, computes state transitions, replaces old durations.
    Worker-scoped so we don't rebuild the entire factory on every event.
    """
    # Fetch events sorted by timestamp (not insertion order - that's the whole point)
    events = db.query(Event).filter(
        Event.worker_id == worker_id
    ).order_by(Event.timestamp.asc()).all()
    
    if not events:
        return 0
    
    durations = []
    current_state = None
    current_start = None
    current_workstation = None
    current_event_ids = []
    
    for event in events:
        if event.event_type == "product_count":
            continue  # Product counts aren't states, handle separately
        
        if event.event_type != current_state:
            # Close previous segment
            if current_state is not None:
                duration_seconds = (event.timestamp - current_start).total_seconds()
                
                # Cap duration to prevent runaway segments (last event was "working", no end event)
                max_duration = settings.max_segment_duration_hours * 3600
                duration_seconds = min(duration_seconds, max_duration)
                
                durations.append({
                    "worker_id": worker_id,
                    "workstation_id": current_workstation,
                    "start_time": current_start,
                    "end_time": current_start + timedelta(seconds=duration_seconds),
                    "duration_seconds": duration_seconds,
                    "state": current_state,
                    "source_event_ids": ",".join(current_event_ids),
                    "confidence_avg": sum(e.confidence for e in events if e.event_id in current_event_ids) / len(current_event_ids) if current_event_ids else None
                })
            
            current_state = event.event_type
            current_start = event.timestamp
            current_workstation = event.workstation_id
            current_event_ids = [event.event_id]
        else:
            current_event_ids.append(event.event_id)
    
    # Handle final segment (no end event - could still be ongoing)
    if current_state is not None:
        end_time = min(
            datetime.utcnow(),
            current_start + timedelta(hours=settings.max_segment_duration_hours)
        )
        duration_seconds = (end_time - current_start).total_seconds()
        
        durations.append({
            "worker_id": worker_id,
            "workstation_id": current_workstation,
            "start_time": current_start,
            "end_time": end_time,
            "duration_seconds": duration_seconds,
            "state": current_state,
            "source_event_ids": ",".join(current_event_ids),
            "confidence_avg": None
        })
    
    # Transactional replacement: delete old, insert new
    db.query(EventDuration).filter(EventDuration.worker_id == worker_id).delete()
    
    for dur in durations:
        duration_obj = EventDuration(
            duration_id=str(uuid.uuid4()),
            **dur
        )
        db.add(duration_obj)
    
    db.flush()
    
    return len(durations)


def ingest_event(event_data: Dict[str, Any], db: Session) -> Dict[str, Any]:
    """
    Main ingestion flow: validate → dedup → insert → rebuild timeline.
    Returns status ("created" or "duplicate") and event_id.
    """
    is_valid, error = validate_event(event_data, db)
    if not is_valid:
        raise ValueError(error)
    
    timestamp = event_data["timestamp"]
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    
    fingerprint = generate_fingerprint(
        event_data["worker_id"],
        timestamp,
        event_data["event_type"],
        event_data["workstation_id"]
    )
    
    existing_id = check_duplicate(fingerprint, db)
    if existing_id:
        return {
            "status": "duplicate",
            "event_id": existing_id,
            "timeline_segments_affected": 0
        }
    
    event = insert_event(event_data, db)
    segments_affected = rebuild_timeline(event_data["worker_id"], db)
    db.commit()
    
    return {
        "status": "created",
        "event_id": event.event_id,
        "timeline_segments_affected": segments_affected
    }
