from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient

from api.app import ALERT_HISTORY, ETM_STOP_MODES, STATE, app


def test_over_capacity_tickets_allowed_and_high_alert_after_threshold():
    def _reset():
        ALERT_HISTORY.clear()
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
            now = datetime.now(timezone.utc).isoformat()
            # BUS-05 on R3 has capacity 50
            seed = client.post(
                "/v1/ingest/etm-events",
                json={
                    "event_id": str(uuid.uuid4()),
                    "device_id": "SIM-BUS-05",
                    "vehicle_id": "BUS-05",
                    "route_id": "R3",
                    "trip_id": "TRIP-OVERCAp-1",
                    "stop_id": "S15",
                    "stop_seq": 1,
                    "direction": 1,
                    "ts": now,
                    "ticket_mode": "OD",
                    "boardings": 0,
                    "tickets": [],
                    "sent_at": now,
                    "signature": "DEV",
                },
            )
            assert seed.status_code == 200, seed.text

            # Issue up to 45/50 (90%) -> no HIGH alert yet
            for _ in range(2):
                r = client.post("/v1/etm/tickets", json={"vehicle_id": "BUS-05", "to_stop_id": "S18", "fare_type": "FULL", "passengers": 20})
                assert r.status_code == 200
            r5 = client.post("/v1/etm/tickets", json={"vehicle_id": "BUS-05", "to_stop_id": "S18", "fare_type": "FULL", "passengers": 5})
            assert r5.status_code == 200
            assert r5.json()["occupancy"] == 45
            assert r5.json()["capacity"] == 50
            assert not any(a.busId == "BUS-05" and a.crowdLevel == "HIGH" for a in ALERT_HISTORY)

            # 46th passenger (> 45 / 90%) -> HIGH alert triggered
            r46 = client.post("/v1/etm/tickets", json={"vehicle_id": "BUS-05", "to_stop_id": "S18", "fare_type": "FULL", "passengers": 1})
            assert r46.status_code == 200
            assert r46.json()["occupancy"] == 46
            assert any(a.busId == "BUS-05" and a.crowdLevel == "HIGH" for a in ALERT_HISTORY)

            # Sell more tickets past capacity up to 60/50 -> still allowed, alert remains HIGH
            r60 = client.post("/v1/etm/tickets", json={"vehicle_id": "BUS-05", "to_stop_id": "S18", "fare_type": "FULL", "passengers": 14})
            assert r60.status_code == 200
            assert r60.json()["occupancy"] == 60
            assert r60.json()["capacity"] == 50
            events = client.get("/v1/alerts/events").json()["events"]
            assert events[0]["busId"] == "BUS-05"
            assert events[0]["crowdLevel"] == "HIGH"
    finally:
        _reset()
