from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal

TicketMode = Literal["OD", "TAP_IN", "TAP_IN_OUT"]

@dataclass(frozen=True)
class Stop:
    stop_id: str
    name: str
    lat: float
    lon: float
    seq: int

@dataclass(frozen=True)
class Route:
    route_id: str
    name: str
    stop_ids: list[str]

@dataclass
class Vehicle:
    vehicle_id: str
    route_id: str
    capacity: int
    ticket_mode: TicketMode
    stop_index: int = 0
    direction: int = 1  # 1 = forward, -1 = return
    onboard: int = 0
    active: bool = True
    dwell_remaining: float = 0.0
    speed_kph: float = 24.0
    last_event_seq: int = 0
    # OD ledger maintained by the simulator as ground truth for its ETM feed.
    onboard_manifest: list[dict[str, str | int]] = field(default_factory=list)
    trip_number: int = 1

    @property
    def trip_id(self) -> str:
        return f"{self.route_id}-{self.vehicle_id}-{self.trip_number:04d}"

@dataclass
class Scenario:
    name: str
    city: str
    stops: dict[str, Stop]
    routes: dict[str, Route]
    vehicles: list[Vehicle]
    seed: int = 42
    event_interval_seconds: float = 10.0
    dwell_seconds: float = 20.0
    speed_multiplier: float = 1.0
    start_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def stop(self, stop_id: str) -> Stop:
        return self.stops[stop_id]

@dataclass
class SimulationClock:
    current: datetime
    speed: float = 1.0
    paused: bool = False

    def advance(self, real_seconds: float) -> datetime:
        if not self.paused:
            self.current += timedelta(seconds=real_seconds * self.speed)
        return self.current
