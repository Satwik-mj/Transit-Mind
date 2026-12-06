import asyncio

from simulator.cli import resolve_speed
from simulator.engine import Simulator
from simulator.network import built_in_demo
from simulator.transport import Transport


class CaptureTransport(Transport):
    def __init__(self):
        self.events = []

    async def send(self, path, payload):
        self.events.append((path, payload))
        return True


def test_interactive_etm_defaults_to_human_scale_speed():
    assert resolve_speed(60.0, None, True) == 1.0


def test_normal_simulation_keeps_scenario_speed():
    assert resolve_speed(60.0, None, False) == 60.0


def test_explicit_speed_override_is_respected():
    assert resolve_speed(60.0, 2.5, True) == 2.5


def test_turnaround_publishes_new_trip_first_stop_immediately():
    scenario = built_in_demo()
    transport = CaptureTransport()
    sim = Simulator(scenario, transport, speed=1.0, interactive_etm=True)
    bus = scenario.vehicles[0]
    bus.stop_index = len(scenario.routes[bus.route_id].stop_ids) - 1

    asyncio.run(sim.step(10.0))

    start_events = [
        payload for path, payload in transport.events
        if path == "/v1/ingest/trip-lifecycle"
        and payload["vehicle_id"] == bus.vehicle_id
        and payload["event_type"] == "STARTED"
    ]
    assert start_events

    new_trip_etm = [
        payload for path, payload in transport.events
        if path == "/v1/ingest/etm-events"
        and payload["vehicle_id"] == bus.vehicle_id
    ]
    assert new_trip_etm
    assert new_trip_etm[-1]["stop_id"] == scenario.routes[bus.route_id].stop_ids[-1]
    assert new_trip_etm[-1]["direction"] == -1
    assert new_trip_etm[-1]["boardings"] == 0
