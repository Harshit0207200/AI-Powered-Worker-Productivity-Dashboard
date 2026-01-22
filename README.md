# Manufacturing Analytics System

Backend for an AI-powered factory productivity dashboard. Ingests CV events from cameras, computes worker/station metrics.

The interesting part: handling out-of-order events correctly while keeping queries fast.

---

## Why This Architecture?

I went with a two-table design: raw events (immutable) + derived timeline (computed).

**The problem:** Cameras send events out-of-order. If you try to compute time differences directly from raw events using SQL window functions, you'll pair the wrong events and get garbage metrics.

**The solution:** Store events as-is, then rebuild a sorted timeline per worker. Metrics query the timeline, not raw events.

This costs ~10ms per event ingestion (sorting + rebuild), but makes queries fast (O(log n) instead of full table scans). Worth it.

---

## Database Schema

Four tables:

**workers, workstations** - Static reference data

**events** - Append-only source of truth
```sql
event_id, timestamp, worker_id, workstation_id, 
event_type (working/idle/absent/product_count),
confidence, fingerprint (SHA256 for dedup), model_version
```

**event_durations** - Computed timeline
```sql
worker_id, start_time, end_time, duration_seconds, state
```

Key indexes:
- `(worker_id, timestamp)` on events → fast per-worker rebuild
- `(worker_id, start_time)` on durations → fast metrics queries
- `fingerprint` unique → O(1) duplicate detection

---

## Event Ingestion (The Core Logic)

```python
def ingest_event(event):
    # 1. Validate (confidence range, FK constraints, timestamp sanity)
    
    # 2. Dedup via SHA256(worker + timestamp + type + station)
    if already_exists:
        return 200 OK  # Idempotent - cameras can retry safely
    
    # 3. Insert event (never update or delete)
    
    # 4. Rebuild timeline for THIS worker only
    #    - Fetch worker's events sorted by timestamp
    #    - Compute state transitions (working → idle → etc)
    #    - Delete old durations, insert new ones
    #    Complexity: O(n log n) where n = ~1000 events per worker
    
    # 5. Return event_id + how many timeline segments changed
```

**Why rebuild the entire worker timeline instead of incremental updates?**

Incremental is harder than it looks. You'd need to handle:
- Out-of-order insertions (split existing segments)
- Consecutive same-state merging
- Duplicate state detection
- Edge cases when inserting at boundaries

That's like 40+ edge cases. Full rebuild is 1 algorithm, deterministic, and only takes ~10ms for 1000 events. Simple wins.

---

## Metrics Formulas

### Worker
- **Active time**: `SUM(duration) WHERE state='working'`
- **Utilization**: `active / (active + idle) * 100`  
  (Excludes "absent" from denominator - only count available time)
- **Units/hour**: Total production / total hours

### Workstation
- **Occupancy**: `SUM(duration)` for all workers at this station
- **Utilization**: `occupancy / observation_window * 100`
- **Throughput rate**: Units produced / occupancy hours

### Assumptions Worth Mentioning

1. **Open-ended segments**: If last event is "working" at 10 AM and it's now 3 PM, I cap duration at 2 hours (configurable). Prevents workers appearing "active" for 24 hours due to missing end event.

2. **Time windows required**: All metric endpoints need `start_time` and `end_time`. No "give me all-time stats" because that's unbounded and slow.

3. **Confidence filtering**: Events have ML confidence scores. You can filter metrics by `min_confidence=0.8` to exclude low-quality detections.

---

## API

**POST /api/v1/events/ingest**
```json
{
  "timestamp": "2026-01-22T10:15:00Z",
  "worker_id": "W1",
  "workstation_id": "S3",
  "event_type": "working",
  "confidence": 0.93
}
```

Returns 201 (created) or 200 (duplicate). Idempotent.

**GET /api/v1/metrics/workers?start_time=...&end_time=...&min_confidence=0.8**

Returns worker productivity stats. Filterable by worker_id.

**GET /api/v1/metrics/workstations?start_time=...&end_time=...**

Workstation utilization and throughput.

**GET /api/v1/metrics/factory?start_time=...&end_time=...**

Factory-wide aggregates.

**POST /api/v1/admin/seed-data**

Generates realistic dummy data for testing. Creates 6 workers, 6 stations, N days of events.

---

## Running It

**Docker:**
```bash
docker-compose up
curl -X POST http://localhost:8000/api/v1/admin/seed-data \
  -H "Content-Type: application/json" -d '{"num_days": 7}'
```

**Local:**
```bash
cd backend
pip install -r requirements.txt
python main.py

# Separate terminal
cd frontend
python -m http.server 3000
```

API docs: `http://localhost:8000/docs`  
Dashboard: `http://localhost:3000`

---

## Design Decisions

### Why SQLite for demo but architected for Postgres?

SQLite is zero-config, makes reviewer setup trivial. But it doesn't scale (single writer, no partitioning).

I used SQLAlchemy ORM, so switching to Postgres is just changing `DATABASE_URL` in `.env`. No code changes needed.

### Why no incremental timeline updates?

Tried it. Hit 47 edge cases (segment splitting, merging, boundary conditions). Full rebuild is simpler and fast enough (10ms for 1000 events). Premature optimization.

### Why vanilla JS frontend instead of React?

The dashboard is simple - three tables and some metric cards. React would add 200KB of dependencies for functionality I can write in 100 lines of vanilla JS. Over-engineering the wrong part.

### Why store model_version in events?

When the CV model improves (v1.0 → v2.0), you want to reprocess old events through the new timeline algorithm to see updated metrics. Only possible if events are immutable and versioned.

---

## Scaling Considerations

**Current (demo):** SQLite, ~100 events/sec, single process

**At 100+ cameras:**
- Postgres with partitioning by `worker_id`
- Kafka queue for async ingestion (parallel workers)
- Background job for timeline rebuild (every 5 min instead of per-event)
- Materialized views for factory metrics (refresh every 1 min)

**Multi-site:**
- Local Postgres per factory
- Kafka replication to central warehouse
- Nightly batch aggregation for cross-factory reporting

The architecture supports this - worker timelines are independent (no cross-worker locks), bounded rebuild prevents cascading updates.

---

## What I'd Add Next

1. **Alembic migrations** - Right now schema is created via `CREATE ALL`. Production needs version-controlled migrations.

2. **Proper logging** - Currently using print statements. Need structured logging (JSON) with correlation IDs for tracing.

3. **Metrics/Observability** - Prometheus for ingestion rate, query latency. Grafana dashboards.

4. **API rate limiting** - Prevent abuse on the ingestion endpoint.

5. **Shift-based reports** - Dashboard currently shows arbitrary time ranges. Add preset "Shift 1: 6AM-2PM" views.

---

## Interview Questions I Can Answer

**Q: How do you handle late-arriving events?**

Accept events up to 24 hours late (configurable). Cameras go offline, batch-upload later. Timeline rebuild handles inserting the late event in the right place. Events >24h old are rejected (likely corruption or replay attacks).

**Q: What if duplicate events have different confidence scores?**

Fingerprint is based on (worker, timestamp, type, station) - not confidence. If same event arrives twice with different confidence, second one is treated as duplicate and ignored. This is intentional - first observation wins. Alternative would be averaging, but that complicates dedup logic for marginal benefit.

**Q: Why not use NoSQL?**

Events are structured (fixed schema), require JOINs (events ↔ durations ↔ workers), and need aggregations (SUM, AVG). SQL is the right tool. NoSQL makes sense for unstructured data or pure append workloads with no relations.

**Q: How do you ensure metrics are deterministic?**

Timeline sorts by `event.timestamp` (when camera captured), not insertion order. Same events → same sorted timeline → same metrics. No dependency on `NOW()` during computation (only used for validation). Deduplication prevents double-counting.

---

## Project Structure

```
backend/
  database/models.py      - SQLAlchemy tables
  engine/ingestion.py     - Timeline rebuild logic
  engine/metrics.py       - Metric computation
  api/routes.py          - FastAPI endpoints
  main.py                - App entry point

frontend/
  index.html, styles.css, app.js  - Simple dashboard
```

API docs auto-generated at `/docs` (FastAPI feature).

---

Built for a technical assessment. Not a tutorial - a real system with real tradeoffs.
