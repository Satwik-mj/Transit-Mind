# Changelog

## Stage 1 - foundation

Implemented the Phase 1 items from the Master Build Prompt:

| Item | Status |
|---|---|
| Layered `api/`, `domain/`, `adapters/`, `persistence/` structure | Done |
| `capacity.py`, `occupancy.py`, `recommendation.py` kept as domain logic | Done |
| Versioned `/v1` FastAPI contract | Done |
| Pydantic request/response models | Done |
| Checked-in `openapi.yaml` | Done |
| PostgreSQL SQLAlchemy schema | Done |
| Alembic migration `0001_foundation` | Done |
| Redis adapter | Done |
| `docker-compose.yml` for API + PostgreSQL + Redis | Done |
| `requirements.txt` | Done |
| GitHub Actions lint/test workflow | Done |
| B13 configurable crowd-threshold function | Done |
| Stage-1 tests | Done: 7 passing locally |

### B13 fix

The old prototype had vehicle-specific thresholds in `capacity.classify()`. The Stage-1 version has one domain entry point:

`domain.capacity.classify_crowd(occupancy, capacity, thresholds)`

Default thresholds are configurable and follow the plan: Low `< 60%`, Medium `60–85%`, High `> 85%`, with Full at `100%+`.

### Stage-1 validation

`pytest -q` passes locally with 7 tests. `ruff` is included in CI and `requirements.txt`; the local execution environment used for this build did not have the `ruff` executable installed, so lint was not run locally.

## Known work intentionally left for later phases

The Master Build Prompt assigns the full ETM simulator to Stage 2, production ingestion/validation/occupancy/freshness/SSE to Stage 3, and history/baseline forecast/ETA to Stage 4. Android, alerts, LightGBM, operator dashboard, monitoring and hardening are later phases.

## Stage 4
- Added synthetic history fields for delay/travel-time context.
- Added historical baseline forecasting up to 5 stops ahead.
- Added ETA estimation using route distance, live GPS/speed and historical delay.
- Added time-based evaluation report with occupancy/crowd/ETA metrics.
