"""End-to-end integration checks across TransitMind backend modules via HTTP API."""
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api.app as api_module
from adapters.config import settings
from api.app import app, STATE
from domain.history import HistoryStore


@pytest.fixture
def client():
    # Use development-mode DEV signatures, and isolate in-memory state per test.
    old_environment, old_api_key = settings.environment, settings.api_key
    settings.environment, settings.api_key = "development", None

    STATE.accepted_event_ids.clear()
    STATE.rejected.clear()
    STATE.trackers.clear()
    STATE.readings.clear()
    STATE.last_stop_seq.clear()
    STATE.last_event_ts.clear()
    STATE.od_ledger.clear()
    STATE.seen_od_ticket_hashes.clear()
    STATE.latest_etm.clear()
    STATE.latest_reading.clear()
    STATE.gps.clear()
    STATE.lifecycle.clear()
    api_module.ALERT_SUBSCRIPTIONS.clear()
    api_module.ALERT_HISTORY.clear()

    history_file = Path("simulator/data/history.csv")
    old_history = api_module.HISTORY
    if history_file.exists():
        api_module.HISTORY = HistoryStore.from_csv(history_file)

    with TestClient(app) as test_client:
        yield test_client

    api_module.HISTORY = old_history
    settings.environment, settings.api_key = old_environment, old_api_key


def etm_event(event_id="it-etm-1", stop_id="S01", stop_seq=1, boardings=8, alightings=0):
    now = datetime.now(timezone.utc).isoformat()
    return {
        "event_id": event_id,
        "device_id": "ETM-IT-1",
        "vehicle_id": "BUS-01",
        "route_id": "R1",
        "trip_id": "TRIP-IT-1",
        "stop_id": stop_id,
        "stop_seq": stop_seq,
        "ts": now,
        "ticket_mode": "TAP_IN_OUT",
        "boardings": boardings,
        "alightings": alightings,
        "tickets": [],
        "sent_at": now,
        "signature": "DEV",
    }


def test_etm_ingestion_updates_live_occupancy_and_downstream_endpoints(client):
    # Ingestion -> Occupancy -> Capacity/Crowd -> Live Bus API
    ingest = client.post("/v1/ingest/etm-events", json=etm_event())
    assert ingest.status_code == 200
    assert ingest.json()["accepted"] is True
    assert ingest.json()["occupancy"] == 8

    live = client.get("/v1/buses/BUS-01")
    assert live.status_code == 200
    assert live.json()["currentOccupancy"] == 8
    assert live.json()["capacity"] == 40
    assert live.json()["crowdSource"] == "LIVE_TICKETS"
    assert live.json()["freshness"] == "FRESH"
    assert live.json()["etaMin"] > 0

    # Same live state is consumed by ETA and history-backed forecast.
    eta = client.get("/v1/buses/BUS-01/eta", params={"stop_id": "S03"})
    assert eta.status_code == 200
    assert eta.json()["etaMin"] > 0

    forecast = client.get(
        "/v1/buses/BUS-01/forecast",
        params={"stop_id": "S03", "horizon": 3},
    )
    assert forecast.status_code == 200
    assert 1 <= len(forecast.json()["predictions"]) <= 3
    assert all(0 <= p["crowdPct"] <= 100 for p in forecast.json()["predictions"])

    # Journey search consumes live occupancy plus ETA and forecast inputs.
    journey = client.post("/v1/journeys/search", json={
        "originStopId": "S02",
        "destinationStopId": "S04",
        "preference": "BALANCED",
    })
    assert journey.status_code == 200
    assert journey.json()["originStopId"] == "S02"
    assert journey.json()["destinationStopId"] == "S04"
    assert any(x["bus"]["busId"] == "BUS-01" for x in journey.json()["options"])
    assert journey.json()["recommendation"] is not None


def test_gps_ingestion_is_used_by_eta(client):
    now = datetime.now(timezone.utc).isoformat()
    gps_payload = {
        "event_id": "it-gps-1",
        "vehicle_id": "BUS-01",
        "route_id": "R1",
        "ts": now,
        "lat": 13.3300,
        "lon": 77.1000,
        "speed_kph": 25,
        "signature": "DEV",
    }
    gps = client.post("/v1/ingest/gps", json=gps_payload)
    assert gps.status_code == 200
    assert gps.json()["freshness"] == "FRESH"

    # Create the live tracker before asking ETA.
    assert client.post("/v1/ingest/etm-events", json=etm_event("it-etm-gps-1")).status_code == 200
    eta = client.get("/v1/buses/BUS-01/eta", params={"stop_id": "S03"})
    assert eta.status_code == 200
    assert eta.json()["source"] == "LIVE_GPS"
    assert eta.json()["confidence"] == 0.85


def test_invalid_vehicle_is_rejected_and_recorded(client):
    payload = etm_event("it-invalid-vehicle")
    payload["vehicle_id"] = "BUS-UNKNOWN"
    response = client.post("/v1/ingest/etm-events", json=payload)
    assert response.status_code == 422

    rejected = client.get("/v1/ingest/rejected")
    assert rejected.status_code == 200
    assert any(
        row["event_id"] == "it-invalid-vehicle" and "unknown_vehicle" in row["reason"]
        for row in rejected.json()
    )


def test_duplicate_etm_event_does_not_apply_occupancy_twice(client):
    payload = etm_event("it-duplicate-1", boardings=6)
    first = client.post("/v1/ingest/etm-events", json=payload)
    second = client.post("/v1/ingest/etm-events", json=payload)

    assert first.status_code == 200
    assert first.json()["occupancy"] == 6
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    live = client.get("/v1/buses/BUS-01")
    assert live.json()["currentOccupancy"] == 6


def od_event(event_id, stop_id, stop_seq, boardings, tickets, vehicle_id="BUS-01", route_id="R1", trip_id="OD-TRIP-1"):
    now = datetime.now(timezone.utc).isoformat()
    return {
        "event_id": event_id,
        "device_id": f"SIM-{vehicle_id}",
        "vehicle_id": vehicle_id,
        "route_id": route_id,
        "trip_id": trip_id,
        "stop_id": stop_id,
        "stop_seq": stop_seq,
        "ts": now,
        "ticket_mode": "OD",
        "boardings": boardings,
        "alightings": None,
        "tickets": tickets,
        "sent_at": now,
        "signature": "DEV",
    }


def test_od_ticket_destination_controls_exact_alighting_and_current_stop(client):
    first = client.post("/v1/ingest/etm-events", json=od_event(
        "od-1", "S01", 1, 3, [
            {"ticket_hash": "p1", "from_stop_id": "S01", "to_stop_id": "S03", "fare_type": "FULL", "passengers": 2},
            {"ticket_hash": "p2", "from_stop_id": "S01", "to_stop_id": "S04", "fare_type": "HALF", "passengers": 1},
        ]
    ))
    assert first.status_code == 200
    assert first.json()["occupancy"] == 3
    assert first.json()["alightings"] == 0

    second = client.post("/v1/ingest/etm-events", json=od_event("od-2", "S02", 2, 0, []))
    assert second.status_code == 200
    assert second.json()["occupancy"] == 3

    third = client.post("/v1/ingest/etm-events", json=od_event("od-3", "S03", 3, 0, []))
    assert third.status_code == 200
    assert third.json()["alightings"] == 2
    assert third.json()["occupancy"] == 1
    assert third.json()["currentStop"] == "S03"

    live = client.get("/v1/buses/BUS-01")
    assert live.status_code == 200
    assert live.json()["currentStop"] == "S03"
    assert live.json()["currentOccupancy"] == 1


def test_r2_stop_sequence_is_route_local_and_accepted(client):
    response = client.post("/v1/ingest/etm-events", json=od_event(
        "od-r2-1", "S09", 1, 1,
        [{"ticket_hash": "r2p1", "from_stop_id": "S09", "to_stop_id": "S11", "fare_type": "FULL", "passengers": 1}],
        vehicle_id="BUS-02", route_id="R2", trip_id="R2-TRIP-1",
    ))
    assert response.status_code == 200
    assert response.json()["occupancy"] == 1
    assert client.get("/v1/buses/BUS-02").json()["currentStop"] == "S09"


def test_route_stops_exposes_kolkata_demo_route(client):
    response = client.get("/v1/routes/R1/stops")
    assert response.status_code == 200
    body = response.json()
    assert body["routeName"].startswith("Maidan to Tollygunge")
    assert body["stops"][0]["name"] == "Maidan"
    assert body["stops"][-1]["name"] == "Tollygunge"


def test_same_od_ticket_hash_cannot_be_reused_in_later_event(client):
    first = client.post("/v1/ingest/etm-events", json=od_event(
        "od-duplicate-ticket-1", "S01", 1, 1,
        [{"ticket_hash": "same-ticket", "from_stop_id": "S01", "to_stop_id": "S05", "fare_type": "FULL", "passengers": 1}],
    ))
    assert first.status_code == 200
    second = client.post("/v1/ingest/etm-events", json=od_event(
        "od-duplicate-ticket-2", "S02", 2, 1,
        [{"ticket_hash": "same-ticket", "from_stop_id": "S02", "to_stop_id": "S06", "fare_type": "FULL", "passengers": 1}],
    ))
    assert second.status_code == 422
    assert "duplicate_ticket_hash_in_trip" in second.text
    assert client.get("/v1/buses/BUS-01").json()["currentOccupancy"] == 1


def test_simulator_gps_timestamps_are_strictly_increasing():
    from simulator.engine import Simulator
    from datetime import datetime, timezone

    simulator = Simulator.__new__(Simulator)
    simulator._last_gps_ts = {"BUS-01": datetime(2026, 1, 1, tzinfo=timezone.utc)}
    # Force wall-clock equality/backward movement by replacing the module clock.
    import simulator.engine as engine_module
    original_datetime = engine_module.datetime

    class FixedDateTime:
        @staticmethod
        def now(tz=None):
            return datetime(2026, 1, 1, tzinfo=timezone.utc)

    engine_module.datetime = FixedDateTime
    try:
        next_ts = simulator._next_gps_timestamp("BUS-01")
        assert next_ts > simulator._last_gps_ts["BUS-01"] - __import__('datetime').timedelta(microseconds=1)
        assert next_ts == datetime(2026, 1, 1, tzinfo=timezone.utc) + __import__('datetime').timedelta(microseconds=1)
    finally:
        engine_module.datetime = original_datetime


def test_interactive_etm_issues_ticket_and_updates_shared_occupancy(client):
    # Simulator's OD heartbeat establishes the live stop/trip; the ETM sale uses that same ledger.
    heartbeat = od_event("etm-heartbeat", "S01", 1, 0, [])
    assert client.post("/v1/ingest/etm-events", json=heartbeat).status_code == 200

    context = client.get("/v1/etm/context")
    assert context.status_code == 200
    bus = next(item for item in context.json()["buses"] if item["vehicleId"] == "BUS-01")
    assert bus["currentStopId"] == "S01"
    assert bus["occupancy"] == 0

    sale = client.post("/v1/etm/tickets", json={
        "vehicle_id": "BUS-01", "to_stop_id": "S03", "fare_type": "FULL",
        "passengers": 2, "device_id": "TEST-ETM",
    })
    assert sale.status_code == 200, sale.text
    receipt = sale.json()
    assert receipt["accepted"] is True
    assert receipt["totalFare"] == 20.0
    assert receipt["occupancy"] == 2
    assert client.get("/v1/buses/BUS-01").json()["currentOccupancy"] == 2


def test_interactive_etm_rejects_destination_behind_bus_and_over_capacity(client):
    heartbeat = od_event("etm-heartbeat-reject", "S03", 3, 5, [{"ticket_hash":"initial-five","from_stop_id":"S03","to_stop_id":"S08","fare_type":"FULL","passengers":5}], trip_id="OD-TRIP-REJECT")
    assert client.post("/v1/ingest/etm-events", json=heartbeat).status_code == 200
    behind = client.post("/v1/etm/tickets", json={
        "vehicle_id": "BUS-01", "to_stop_id": "S01", "fare_type": "FULL", "passengers": 1,
    })
    assert behind.status_code == 422
    first_sale = client.post("/v1/etm/tickets", json={
        "vehicle_id": "BUS-01", "to_stop_id": "S08", "fare_type": "FULL", "passengers": 20,
    })
    assert first_sale.status_code == 200
    second_sale = client.post("/v1/etm/tickets", json={
        "vehicle_id": "BUS-01", "to_stop_id": "S08", "fare_type": "FULL", "passengers": 20,
    })
    assert second_sale.status_code == 409
