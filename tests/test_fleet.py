"""Fleet size, direction balance, scenario/API consistency and ETM labelling."""
import asyncio

from fastapi.testclient import TestClient

from api import app as api_app
from domain.demo_fleet import BUSES_PER_DIRECTION, DEMO_FLEET, ROUTE_STOP_COUNTS
from simulator.engine import Simulator
from simulator.network import built_in_demo
from simulator.transport import Transport


def test_five_up_and_five_down_buses_on_every_route():
    for route_id in ("R1", "R2", "R3"):
        up = [b for b in DEMO_FLEET if b.route_id == route_id and b.direction == 1]
        down = [b for b in DEMO_FLEET if b.route_id == route_id and b.direction == -1]
        assert len(up) == len(down) == BUSES_PER_DIRECTION == 5
    assert len(DEMO_FLEET) == 30
    assert len({b.vehicle_id for b in DEMO_FLEET}) == 30


def test_buses_are_spread_along_each_route_not_bunched():
    for route_id in ("R1", "R2", "R3"):
        for direction in (1, -1):
            starts = [b.start_index for b in DEMO_FLEET if b.route_id == route_id and b.direction == direction]
            assert starts[0] == 0 and len(set(starts)) == 5
            assert max(starts) < ROUTE_STOP_COUNTS[route_id] - 1  # nobody starts on the terminal stop


def test_scenario_yaml_matches_fleet_table_and_api_registry():
    scenario = built_in_demo()
    assert [(v.vehicle_id, v.route_id, v.capacity, v.direction, v.stop_index) for v in scenario.vehicles] == \
           [(b.vehicle_id, b.route_id, b.capacity, b.direction, b.start_index) for b in DEMO_FLEET]
    assert api_app.VEHICLE_ROUTES == {b.vehicle_id: b.route_id for b in DEMO_FLEET}
    assert api_app.STATE.registry.vehicles == {b.vehicle_id: b.capacity for b in DEMO_FLEET}


class _ClientTransport(Transport):
    """Deliver simulator events straight into the API, like the real HTTP transport."""
    def __init__(self, client):
        self.client = client
        self.statuses = []

    async def send(self, path, payload):
        r = self.client.post(path, json=payload)
        self.statuses.append((path, r.status_code))
        return r.status_code == 200


def test_whole_fleet_is_accepted_and_etm_lists_direction_correct_stops():
    api_app.STATE.trackers.clear(); api_app.STATE.latest_etm.clear(); api_app.STATE.bus_directions.clear()
    client = TestClient(api_app.app)
    transport = _ClientTransport(client)
    sim = Simulator(built_in_demo(), transport, speed=1.0, interactive_etm=True)
    async def go():
        for v in sim.scenario.vehicles:
            await sim.emit_lifecycle(v, "STARTED")
        await sim.step(10.0)
    asyncio.run(go())
    bad = [(p, s) for p, s in transport.statuses if s != 200]
    assert not bad, bad[:5]

    buses = client.get("/v1/etm/context").json()["buses"]
    assert len(buses) == 30
    by_id = {b["vehicleId"]: b for b in buses}
    names = {s["stopId"]: s["name"] for b in buses for s in b["stops"]}
    # An up bus lists its stops first -> last, a down bus last -> first.
    up, down = by_id["BUS-01"], by_id["BUS-02"]
    assert (up["direction"], down["direction"]) == (1, -1)
    assert up["stops"][0]["name"] == "Maidan" and up["stops"][-1]["name"] == "Tollygunge"
    assert down["stops"][0]["name"] == "Tollygunge" and down["stops"][-1]["name"] == "Maidan"
    assert names["S01"] == "Maidan"
    # Every bus's reported current stop is on its own path, at the matching sequence number.
    for b in buses:
        path = [s["stopId"] for s in b["stops"]]
        assert b["currentStopId"] in path
        assert path.index(b["currentStopId"]) + 1 == b["stopSeq"]
