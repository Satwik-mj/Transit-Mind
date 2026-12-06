# TransitMind Stage-1 Audit

## What was fixed

1. **Architecture**: replaced the Stage-0 `backend/transitmind` layout with `api/`, `domain/`, `adapters/`, and `persistence/`.
2. **Domain separation**: capacity, occupancy, prediction and recommendation are now domain modules; API and infrastructure do not contain the crowd classification algorithm.
3. **API contract**: added versioned `/v1` routes and a checked-in `openapi.yaml`.
4. **Pydantic payloads**: request/response models live in `api/schemas.py` and use strict extra-field rejection for ingestion payloads.
5. **PostgreSQL**: added SQLAlchemy foundation models and an Alembic `0001_foundation` migration.
6. **Redis**: added a Redis adapter and a Compose service.
7. **Docker**: added `Dockerfile` and `docker-compose.yml` for API/PostgreSQL/Redis.
8. **CI**: added GitHub Actions for Python setup, Ruff and pytest.
9. **B13**: replaced the old hard-coded vehicle-relative classification with one configurable `classify_crowd()` function.
10. **Tests**: added Stage-1 domain/API tests; 7 tests pass locally.
11. **Simulator contract smoke test**: updated the small simulator to call `/v1/ingest/etm-events`; the full simulator requested by the plan remains Stage 2.

## Missing from the complete Master Build Prompt

These are not Stage-1 bugs; they are later-phase features that are not yet implemented:

### Stage 2 — ETM simulator
- scenario YAML/JSON loader
- 3-route demo network, 20–30 stops, 6–10 buses
- bus movement, dwell, GPS jitter and traffic delays
- Poisson passenger demand and O-D destination model
- weather/festival/exam/rush-hour demand multipliers
- capacity-bound boarding / left-behind passengers
- all three ETM ticket modes with realistic emission
- HMAC signing per device, retries and idempotent event IDs
- real-time/accelerated/replay controls, pause/resume/jump
- fault injection: duplicates, out-of-order, late, offline bursts, GPS drift, missed tickets, bad counts, clock skew, latency/drops, breakdown and bunching
- ground-truth occupancy output
- synthetic history generator
- simulator CLI/control panel
- HTTP + MQTT transport

### Stage 3 — backend ingestion and live occupancy
- persistent event ingestion pipeline
- message stream
- full HMAC/device validation and timestamp skew handling
- known vehicle/route/stop registry validation
- stop-sequence ordering validation
- off-route GPS validation
- rejected-record persistence/data-quality panel feed
- production trip lifecycle
- ETM ticket modes and alighting inference
- live occupancy API with SSE/WebSocket updates
- freshness fallback ladder

### Stage 4 — prediction/ETA
- stored historical demand
- stop x hour x day-type baseline
- weather/festival/event inputs
- O-D matrix learning
- headway and delay features
- ETA model
- probability/quantile forecast bands
- time-based evaluation split and MAE/accuracy/calibration report
- nightly retraining and drift report

### Android MVP and later
- Kotlin/Compose MVVM + Hilt app
- live map, blue-dot location, moving buses and stops
- nearby stops, favourites and recent searches
- stop/bus detail screens
- ETA + crowd sorting and wait-vs-board comparison
- offline Room cache and Fresh/Stale/Unavailable local state machine
- alerts/FCM
- English/Kannada/Hindi resources, TalkBack, large text, dark mode
- journey history/privacy/delete-my-data
- crowd feedback
- operator dashboard and audited corrections
- bunching/surge alerts
- model monitoring
- security/load/accessibility/localisation hardening

## Original Stage-0 bugs / gaps relevant to this request

- **B13 was a real Stage-1 gap**: the old classification used vehicle-specific comfortable/max-capacity thresholds and did not follow the planned 60/85% percentages. It is fixed.
- **Architecture gap**: the original code had no `api/domain/adapters/persistence` separation. Fixed.
- **Contract gap**: the original API used `/ticketing/events`, `/journeys/live`, etc. and did not expose the planned `/v1` contract. Fixed at the foundation level.
- **Persistence gap**: the original state was in-memory and disappeared on restart. The PostgreSQL schema/migration foundation is now present, but Stage 3 still needs to wire live state into persistence.
- **Redis gap**: no Redis existed. Adapter + Compose service now exist, but Stage 3 still needs to use Redis for the live cache/stream.
- **CI gap**: no GitHub Actions existed. Added.
- **Dependency gap**: original requirements did not include PostgreSQL/SQLAlchemy/Alembic/Redis tooling. Added.

## Important distinction

A feature being listed as “missing” here does **not** mean it should have been implemented in Stage 1. The Master Build Prompt explicitly splits the build into phases. The foundation is now in place so the later stages can attach to the same `/v1` contract and domain layer.
