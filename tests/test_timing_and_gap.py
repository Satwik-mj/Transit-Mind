from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import uuid

from fastapi.testclient import TestClient

from api.app import STATE, app
from simulator.engine import Simulator
from simulator.faults import FaultConfig
from simulator.network import built_in_demo
from simulator.transport import Transport


class _NoopTransport(Transport):
    async def send(self, path: str, payload: dict) -> bool:
        return True


def test_route_buses_and_journey_include_estimated_arrival_times():
    STATE.latest_etm.clear()
    STATE.trackers.clear()
    STATE.gps.clear()
    STATE.od_ledger.clear()
    STATE.last_stop_seq.clear()
    STATE.bus_directions.clear()

    with TestClient(app) as client:
        now = datetime.now(timezone.utc).isoformat()
        for vid, stop_id, seq in [("BUS-01", "S01", 1), ("BUS-07", "S06", 6)]:
            r = client.post(
                "/v1/ingest/etm-events",
                json={
                    "event_id": str(uuid.uuid4()),
                    "device_id": f"SIM-{vid}",
                    "vehicle_id": vid,
                    "route_id": "R1",
                    "trip_id": f"TRIP-{vid}",
                    "stop_id": stop_id,
                    "stop_seq": seq,
                    "direction": 1,
                    "ts": now,
                    "ticket_mode": "OD",
                    "boardings": 0,
                    "tickets": [],
                    "sent_at": now,
                    "signature": "DEV",
                },
            )
            assert r.status_code == 200

        # Stop-specific ETA for S05: BUS-01 is approaching (S01 -> S05), BUS-07 already passed S05
        rb = client.get("/v1/routes/R1/buses?stop_id=S05")
        assert rb.status_code == 200
        buses = rb.json()["buses"]
        assert [b["busId"] for b in buses] == ["BUS-01"]
        assert buses[0]["etaMin"] > 0
        assert buses[0]["estimatedArrivalAt"] is not None

        # Journey search includes boarding & destination arrival times
        j = client.post(
            "/v1/journeys/search",
            json={"originStopId": "S03", "destinationStopId": "S07", "preference": "BALANCED"},
        )
        assert j.status_code == 200
        opts = j.json()["options"]
        assert len(opts) == 1
        assert opts[0]["bus"]["estimatedArrivalAt"] is not None
        assert opts[0]["destinationEtaMin"] > opts[0]["bus"]["etaMin"]
        assert opts[0]["estimatedDestinationArrivalAt"] is not None


def test_simulator_keeps_gap_between_same_route_buses():
    scenario = built_in_demo()
    # Keep two R1 direction=1 buses at stop_index 0 and 1, with bus ahead held in dwell
    r1_up = [v for v in scenario.vehicles if v.route_id == "R1" and v.direction == 1][:2]
    scenario.vehicles = r1_up
    r1_up[0].stop_index = 0
    r1_up[0].dwell_remaining = 0
    r1_up[1].stop_index = 1
    r1_up[1].dwell_remaining = 1000  # leading bus stays at stop 1

    sim = Simulator(scenario, _NoopTransport(), speed=1.0, faults=FaultConfig(), interactive_etm=True)
    asyncio.run(sim.step(10.0))
    # Trailing bus must not advance onto stop_index 1 while leading bus is still there
    assert r1_up[0].stop_index == 0
