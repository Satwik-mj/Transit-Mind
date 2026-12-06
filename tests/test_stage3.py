from datetime import datetime, timezone
from fastapi.testclient import TestClient
from api.app import app, STATE
from adapters.config import settings

client = TestClient(app)

def now():
    return datetime.now(timezone.utc).isoformat()

def event(eid, stop="S01", seq=1, board=5, alight=0, mode="TAP_IN_OUT"):
    t = now()
    return {"event_id": eid, "device_id":"ETM-1", "vehicle_id":"BUS-01", "route_id":"R1", "trip_id":"T1",
            "stop_id":stop,"stop_seq":seq,"ts":t,"ticket_mode":mode,"boardings":board,
            "alightings":alight,"tickets":[],"sent_at":t,"signature":"DEV"}

def setup_function():
    settings.environment, settings.api_key = "development", None
    STATE.accepted_event_ids.clear(); STATE.rejected.clear(); STATE.trackers.clear(); STATE.readings.clear()
    STATE.last_stop_seq.clear(); STATE.last_event_ts.clear()
    STATE.od_ledger.clear(); STATE.latest_etm.clear(); STATE.latest_reading.clear()

def test_live_occupancy_and_freshness():
    r = client.post("/v1/ingest/etm-events", json=event("s3-live"))
    assert r.status_code == 200
    live = client.get("/v1/buses/BUS-01")
    assert live.status_code == 200
    body = live.json()
    assert body["currentOccupancy"] == 5
    assert body["freshness"] == "FRESH"
    assert body["crowdSource"] == "LIVE_TICKETS"

def test_invalid_unknown_entity_rejected_and_recorded():
    payload = event("s3-bad")
    payload["vehicle_id"] = "UNKNOWN"
    r = client.post("/v1/ingest/etm-events", json=payload)
    assert r.status_code == 422
    rows = client.get("/v1/ingest/rejected").json()
    assert any("unknown_vehicle" in x["reason"] for x in rows)

def test_over_capacity_rejected():
    r = client.post("/v1/ingest/etm-events", json=event("s3-cap", board=41))
    assert r.status_code == 422
    assert "occupancy" in r.json()["detail"]

def test_sse_endpoint_is_in_contract():
    spec = client.get("/v1/openapi.json").json()
    assert "/v1/stream" in spec["paths"]
