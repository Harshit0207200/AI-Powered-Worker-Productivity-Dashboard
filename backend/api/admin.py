from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import random

from database import get_db_dependency, Worker, Workstation, Event
from engine import ingest_event
from api.schemas import SeedDataRequest, SeedDataResponse

router = APIRouter()


@router.post("/admin/seed-data", response_model=SeedDataResponse)
def seed_dummy_data(
    request: SeedDataRequest,
    db: Session = Depends(get_db_dependency)
):
    """
    Seed database with dummy data for demo purposes
    
    Creates:
    - 6 workers (W1-W6)
    - 6 workstations (S1-S6)
    - Realistic event patterns over N days
    
    Events include:
    - State transitions (working, idle, absent)
    - Product count events
    - Realistic confidence scores
    - Out-of-order events (to test timeline rebuild)
    """
    try:
        workers_created = 0
        workstations_created = 0
        events_created = 0
        
        # Create workers if not exist
        worker_names = [
            ("W1", "Alice"),
            ("W2", "Bob"),
            ("W3", "Charlie"),
            ("W4", "Diana"),
            ("W5", "Eve"),
            ("W6", "Frank")
        ]
        
        for worker_id, name in worker_names:
            existing = db.query(Worker).filter(Worker.worker_id == worker_id).first()
            if not existing:
                worker = Worker(worker_id=worker_id, name=name)
                db.add(worker)
                workers_created += 1
        
        # Create workstations if not exist
        workstation_data = [
            ("S1", "Assembly Line A", "assembly"),
            ("S2", "Assembly Line B", "assembly"),
            ("S3", "Quality Check", "inspection"),
            ("S4", "Packaging Station", "packaging"),
            ("S5", "Testing Bench", "testing"),
            ("S6", "Shipping Prep", "shipping")
        ]
        
        for station_id, name, stype in workstation_data:
            existing = db.query(Workstation).filter(Workstation.workstation_id == station_id).first()
            if not existing:
                station = Workstation(workstation_id=station_id, name=name, station_type=stype)
                db.add(station)
                workstations_created += 1
        
        db.commit()
        
        # Generate events for each worker over N days
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=request.num_days)
        
        event_types_weights = {
            "working": 0.6,
            "idle": 0.25,
            "absent": 0.10,
            "product_count": 0.05
        }
        
        for worker_id, _ in worker_names:
            current_time = start_time
            current_state = "absent"
            
            while current_time < end_time:
                # Generate event
                event_type = random.choices(
                    list(event_types_weights.keys()),
                    weights=list(event_types_weights.values())
                )[0]
                
                # State transitions (don't repeat same state)
                if event_type == current_state and event_type != "product_count":
                    continue
                
                # Random workstation
                workstation_id = random.choice([s[0] for s in workstation_data])
                
                # Realistic confidence (higher for working, lower for idle/absent)
                if event_type == "working":
                    confidence = random.uniform(0.85, 0.99)
                elif event_type == "product_count":
                    confidence = random.uniform(0.90, 0.99)
                else:
                    confidence = random.uniform(0.70, 0.90)
                
                # Product count
                count = random.randint(1, 5) if event_type == "product_count" else None
                
                event_data = {
                    "timestamp": current_time,
                    "worker_id": worker_id,
                    "workstation_id": workstation_id,
                    "event_type": event_type,
                    "confidence": confidence,
                    "count": count,
                    "model_version": "v1.0",
                    "camera_id": f"CAM-{workstation_id}"
                }
                
                try:
                    result = ingest_event(event_data, db)
                    if result["status"] == "created":
                        events_created += 1
                except Exception as e:
                    # Skip invalid events
                    pass
                
                # Update state
                if event_type != "product_count":
                    current_state = event_type
                
                # Time increment (5-30 minutes)
                current_time += timedelta(minutes=random.randint(5, 30))
        
        # Count timeline segments
        from ..database import EventDuration
        timeline_segments = db.query(EventDuration).count()
        
        return SeedDataResponse(
            workers_created=workers_created,
            workstations_created=workstations_created,
            events_created=events_created,
            timeline_segments_created=timeline_segments,
            message=f"Successfully seeded {events_created} events over {request.num_days} days"
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Seed data failed: {str(e)}")


@router.delete("/admin/reset-database")
def reset_database(db: Session = Depends(get_db_dependency)):
    """
    DANGEROUS: Delete all data and reset database
    
    Use only in development!
    """
    try:
        from ..database import EventDuration
        
        db.query(EventDuration).delete()
        db.query(Event).delete()
        db.query(Worker).delete()
        db.query(Workstation).delete()
        db.commit()
        
        return {"message": "Database reset successfully"}
    
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")
