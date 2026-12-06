from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient

from api.app import ETM_STOP_MODES, STATE, app


def _seed_bus_at_start(client: TestClient, vehicle_id: str = "BUS-01", stop_id: str = "S01", stop_seq: int = 1):
    now = datetime.now(timezone.utc).isoformat()
    res = client.post(
        "/v1/ingest/etm-events",
        json={
            "event_id": str(uuid.uuid4()),
            "device_id": f"SIM-{vehicle_id}",
            "vehicle_id": vehicle_id,
            "route_id": "R1",
            "trip_id": "TRIP-TEST-1",
            "stop_id": stop_id,
            "stop_seq": stop_seq,
            "direction": 1,
            "ts": now,
            "ticket_mode": "OD",
            "boardings": 0,
            "tickets": [],
            "sent_at": now,
            "signature": "DEV",
        },
    )
    assert res.status_code == 200, res.text


def test_manual_stop_mode_advances_forward_only_and_holds_simulator():
    def _reset():
        ETM_STOP_MODES.clear()
        STATE.latest_etm.clear()
        STATE.trackers.clear()
        STATE.od_ledger.clear()
        STATE.seen_od_ticket_hashes.clear()
        STATE.last_stop_seq.clear()
        STATE.bus_directions.clear()

    _reset()
    try:
        with TestClient(app) as client:
            _seed_bus_at_start(client, "BUS-01", "S01", 1)

            # Cannot advance while in AUTO mode
            r_auto = client.post("/v1/etm/advance-stop", json={"vehicle_id": "BUS-01"})
            assert r_auto.status_code == 409

            # Switch to MANUAL mode
            r_mode = client.post("/v1/etm/stop-mode", json={"vehicle_id": "BUS-01", "mode": "MANUAL"})
            assert r_mode.status_code == 200
            assert r_mode.json()["stopMode"] == "MANUAL"

            # Issue a ticket from S01 -> S02 for 2 passengers
            r_tkt = client.post(
                "/v1/etm/tickets",
                json={"vehicle_id": "BUS-01", "to_stop_id": "S02", "fare_type": "FULL", "passengers": 2},
            )
            assert r_tkt.status_code == 200
            assert r_tkt.json()["occupancy"] == 2

            # Simulator trying to advance to S03 (or flip direction via GPS) is ignored while in MANUAL mode
            _seed_bus_at_start(client, "BUS-01", "S03", 3)
            now = datetime.now(timezone.utc).isoformat()
            gps_res = client.post(
                "/v1/ingest/gps",
                json={
                    "event_id": str(uuid.uuid4()),
                    "vehicle_id": "BUS-01",
                    "route_id": "R1",
                    "direction": -1,
                    "ts": now,
                    "lat": 22.5,
                    "lon": 88.35,
                    "speed_kph": 25.0,
                    "signature": "DEV",
                },
            )
            assert gps_res.status_code == 200
            ctx = client.get("/v1/etm/context").json()["buses"]
            bus01 = next(b for b in ctx if b["vehicleId"] == "BUS-01")
            assert bus01["currentStopId"] == "S01"
            assert bus01["direction"] == 1
            assert bus01["stopMode"] == "MANUAL"

            # Advance manually forward to S02 -> 2 passengers alight
            r_adv = client.post("/v1/etm/advance-stop", json={"vehicle_id": "BUS-01"})
            assert r_adv.status_code == 200
            assert r_adv.json()["currentStopId"] == "S02"
            assert r_adv.json()["occupancy"] == 0

            # Advance through to terminal stop S08, then verify no further forward move is allowed
            for expected in ["S03", "S04", "S05", "S06", "S07", "S08"]:
                step = client.post("/v1/etm/advance-stop", json={"vehicle_id": "BUS-01"})
                assert step.status_code == 200
                assert step.json()["currentStopId"] == expected

            r_end = client.post("/v1/etm/advance-stop", json={"vehicle_id": "BUS-01"})
            assert r_end.status_code == 422
            assert "already_at_terminal_stop" in r_end.text
    finally:
        _reset()
