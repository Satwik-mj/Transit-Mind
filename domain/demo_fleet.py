"""Single source of truth for the demo fleet.

Every route runs ``BUSES_PER_DIRECTION`` buses that start heading up (direction 1,
first stop -> last stop) and the same number that start heading down (direction -1,
last stop -> first stop). Buses are spread along the route so they do not bunch.

The first bus of each route/direction keeps its original id (BUS-01..BUS-06);
BUS-07..BUS-30 are the added ones. Because every bus turns around at the end of
its trip, "up"/"down" describes the *starting* direction only, so ids are numeric.

``simulator/scenarios/demo.yaml`` lists the same fleet explicitly (so it can be
edited by hand); a test keeps the two in sync.
"""
from __future__ import annotations

from dataclasses import dataclass

BUSES_PER_DIRECTION = 5
ROUTE_STOP_COUNTS = {"R1": 8, "R2": 7, "R3": 6}
ROUTE_CAPACITY = {"R1": 40, "R2": 45, "R3": 50}
_ORIGINAL_IDS = {("R1", 1): "BUS-01", ("R1", -1): "BUS-02",
                 ("R2", 1): "BUS-03", ("R2", -1): "BUS-04",
                 ("R3", 1): "BUS-05", ("R3", -1): "BUS-06"}


@dataclass(frozen=True)
class FleetBus:
    vehicle_id: str
    route_id: str
    capacity: int
    direction: int    # starting direction: 1 = up, -1 = down
    start_index: int  # starting position along the bus's own direction of travel


def _build_fleet() -> tuple[FleetBus, ...]:
    fleet: list[FleetBus] = []
    next_number = 7
    for route_id, stop_count in ROUTE_STOP_COUNTS.items():
        for direction in (1, -1):
            for slot in range(BUSES_PER_DIRECTION):
                if slot == 0:
                    vehicle_id = _ORIGINAL_IDS[(route_id, direction)]
                else:
                    vehicle_id = f"BUS-{next_number:02d}"
                    next_number += 1
                # Spread over stops 0 .. stop_count-2 so no bus starts on its terminal stop (it would turn round at once).
                start_index = int(slot * (stop_count - 1) / BUSES_PER_DIRECTION + 0.5)
                fleet.append(FleetBus(vehicle_id, route_id, ROUTE_CAPACITY[route_id], direction, start_index))
    return tuple(fleet)


DEMO_FLEET: tuple[FleetBus, ...] = _build_fleet()
