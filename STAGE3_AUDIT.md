# TransitMind Stage 3 Audit

## Implemented

- ETM ingestion with Pydantic contract validation and strict unknown vehicle/route/stop rejection.
- HMAC signature validation at the ingestion trust boundary.
- Timestamp skew validation and event ordering validation per vehicle/route.
- Idempotency by `event_id` for ETM, GPS and lifecycle events.
- Rejected-record capture exposed through `GET /v1/ingest/rejected`.
- Occupancy equation applied per bus: `occupancy = previous + boardings - alightings`.
- Capacity and negative-count protection.
- Alighting handling for all three Stage 2 ticket modes:
  - `TAP_IN_OUT`: direct alightings.
  - `OD`: destination tickets are counted at their destination stop.
  - `TAP_IN`: conservative estimated alighting with explicit estimated source/confidence.
- Live occupancy API with crowd percentage, label, confidence, source, data age and freshness state.
- Freshness state machine: Fresh `<60s`, Stale `60s–5min`, Unavailable `>5min`.
- Stale/unavailable data is explicitly marked estimated and confidence is reduced.
- SSE `/v1/stream` with occupancy/GPS/lifecycle events and keepalive comments.
- Demo fleet/route/stop registry aligned with the Stage 2 simulator.
- Optional SQLAlchemy persistence boundary for accepted ETM readings and rejected records.
- Stage 3 Alembic migration adds alighting quality fields and `(vehicle, ts)` / `(stop, ts)` indexes.
- Stage 3 tests cover live occupancy, invalid entities, capacity rejection and SSE contract.

## Verification

`pytest -q` -> **11 passed**.

Two existing FastAPI deprecation warnings remain for `@app.on_event("startup")`; they do not affect functionality.

## Deliberate Stage 3 boundary

Forecasting from synthetic history, baseline/LightGBM prediction, ETA modeling, model evaluation and Android UI remain Phase 4+ work. The forecast endpoint currently exposes the live occupancy as a one-step baseline and labels it with the current data source/freshness.
