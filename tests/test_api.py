from fastapi.testclient import TestClient
from api.app import app
from adapters.config import settings

client = TestClient(app)

def test_health():
    r = client.get("/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_openapi_has_v1_contract():
    spec = client.get("/v1/openapi.json").json()
    for path in ["/v1/ingest/etm-events", "/v1/ingest/gps", "/v1/ingest/trip-lifecycle", "/v1/stops/nearby", "/v1/routes/{route_id}/buses", "/v1/buses/{bus_id}/forecast", "/v1/journeys/search"]:
        assert path in spec["paths"]

def test_etm_dev_signature_and_duplicate():
    old = (settings.environment, settings.api_key)
    settings.environment, settings.api_key = "development", None
    event = {
        "event_id":"e1","device_id":"ETM-1","vehicle_id":"BUS-01","route_id":"R1","trip_id":"T1",
        "stop_id":"S01","stop_seq":1,"ts":"2026-11-15T10:00:00Z","ticket_mode":"TAP_IN_OUT",
        "boardings":5,"alightings":0,"tickets":[],"sent_at":"2026-11-15T10:00:01Z","signature":"DEV"
    }
    # timestamp is intentionally old enough for the foundation API to accept only if clock is mocked;
    # use current time for the actual request.
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    event["ts"] = now; event["sent_at"] = now
    a = client.post("/v1/ingest/etm-events", json=event)
    b = client.post("/v1/ingest/etm-events", json=event)
    assert a.status_code == 200 and b.status_code == 200
    assert b.json()["duplicate"] is True
    settings.environment, settings.api_key = old
