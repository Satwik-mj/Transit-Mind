from __future__ import annotations
import asyncio, csv, json, math, random, uuid
from dataclasses import asdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from .demand import DemandContext, DemandModel
from .faults import FaultConfig, FaultInjector
from .models import Scenario, SimulationClock, Vehicle
from .transport import Transport

class Simulator:
    def __init__(self, scenario: Scenario, transport: Transport, speed: float | None = None, faults: FaultConfig | None = None, context: DemandContext | None = None, interactive_etm: bool = False):
        self.scenario = scenario
        self.transport = transport
        self.clock = SimulationClock(scenario.start_time, speed or scenario.speed_multiplier)
        self.demand = DemandModel(scenario.seed)
        self.faults = FaultInjector(faults, scenario.seed + 100)
        self.context = context or DemandContext()
        # In interactive mode the conductor issues all boarding tickets from an ETM UI.
        # The simulator still moves buses and emits stop/GPS heartbeats, but creates no passengers.
        self.interactive_etm = interactive_etm
        self.running = False
        self.event_log: list[dict] = []
        self.ground_truth: list[dict] = []
        self._last_tick = 0.0
        self._offline_until_sim = None
        self._buffered_events: list[dict] = []
        self._late_events: list[tuple[float, dict]] = []
        # GPS timestamps must be strictly increasing per vehicle. ISO timestamps
        # retain microseconds; this also protects against equal/backward wall-clock ticks.
        self._last_gps_ts: dict[str, datetime] = {}
        if self.faults.config.offline_seconds > 0:
            self._offline_until_sim = self.clock.current + timedelta(seconds=self.faults.config.offline_seconds)

    def _vehicle_stops(self, vehicle: Vehicle) -> list[str]:
        stops = self.scenario.routes[vehicle.route_id].stop_ids
        return stops if vehicle.direction == 1 else list(reversed(stops))

    def _position(self, vehicle: Vehicle) -> tuple[float, float]:
        stops = self._vehicle_stops(vehicle)
        a = self.scenario.stop(stops[vehicle.stop_index])
        b = self.scenario.stop(stops[min(vehicle.stop_index + 1, len(stops)-1)])
        frac = 0.0 if vehicle.dwell_remaining > 0 else 0.5
        return a.lat + (b.lat-a.lat)*frac, a.lon + (b.lon-a.lon)*frac

    def _tickets(self, vehicle: Vehicle, route, destination_indices: list[int]) -> list[dict]:
        """Aggregate one ticket party per destination for this stop's ETM batch."""
        if vehicle.ticket_mode != "OD":
            return []
        grouped: dict[str, int] = {}
        active_stops = self._vehicle_stops(vehicle)
        for destination_index in destination_indices:
            destination = active_stops[destination_index]
            grouped[destination] = grouped.get(destination, 0) + 1
        tickets = []
        for destination, passengers in sorted(grouped.items(), key=lambda item: active_stops.index(item[0])):
            token = f"{vehicle.trip_id}-{vehicle.vehicle_id}-{self.clock.current.isoformat()}-{destination}"
            tickets.append({
                "ticket_hash": hashlib_sha(token),
                "from_stop_id": active_stops[vehicle.stop_index],
                "to_stop_id": destination,
                "fare_type": "FULL",
                "passengers": passengers,
            })
        return tickets

    async def emit(self, vehicle: Vehicle, stop_id: str, boardings: int, alightings: int, stop_seq: int,
                   tickets: list[dict] | None = None):
        # The simulator clock may run faster than wall time. Keep ingestion timestamps
        # realistic for API clock-skew validation; simulation time stays in ground truth.
        sim_ts = self.clock.current
        ts = datetime.now(timezone.utc)
        lat, lon = self._position(vehicle)
        b, a = self.faults.count(boardings, alightings, vehicle.capacity)
        if self.faults.hit(self.faults.config.invalid_signature_rate):
            signature = "INVALID"
        else:
            signature = None
        event = {
            "event_id": str(uuid.uuid4()), "device_id": f"SIM-{vehicle.vehicle_id}", "vehicle_id": vehicle.vehicle_id,
            "route_id": vehicle.route_id, "trip_id": vehicle.trip_id, "stop_id": stop_id, "stop_seq": stop_seq, "direction": vehicle.direction,
            "ts": iso(ts + timedelta(seconds=self.faults.config.clock_skew_seconds if self.faults.hit(0.5) else 0)),
            "ticket_mode": vehicle.ticket_mode, "boardings": b,
            "alightings": a if vehicle.ticket_mode == "TAP_IN_OUT" else None,
            "tickets": tickets if tickets is not None else [], "lat": lat, "lon": lon,
            "device_battery": 90, "sent_at": iso(datetime.now(timezone.utc)),
        }
        if signature is not None:
            event["signature"] = signature
        else:
            event["signature"] = "DEV"
        if self.faults.hit(self.faults.config.network_drop_rate):
            self.log("DROP", vehicle, event); return
        if self.faults.hit(self.faults.config.late_rate):
            self._late_events.append((sim_ts.timestamp() + self.scenario.event_interval_seconds * 3, event))
            self.log("LATE_BUFFERED", vehicle, event); return
        if self._offline_until_sim and sim_ts < self._offline_until_sim:
            self._buffered_events.append(event)
            self.log("OFFLINE_BUFFERED", vehicle, event); return
        if self._buffered_events and self._offline_until_sim and sim_ts >= self._offline_until_sim:
            buffered = self._buffered_events; self._buffered_events = []
            for buffered_event in buffered:
                await self.transport.send("/v1/ingest/etm-events", buffered_event)
                self.log("BURST_SYNC", vehicle, buffered_event)
        ok = await self.transport.send("/v1/ingest/etm-events", event)
        self.log("ETM", vehicle, event, ok)
        if self.faults.hit(self.faults.config.duplicate_rate):
            await self.transport.send("/v1/ingest/etm-events", event)
            self.log("DUPLICATE", vehicle, event)
        self.ground_truth.append({"ts": iso(self.clock.current), "vehicle_id": vehicle.vehicle_id, "route_id": vehicle.route_id, "stop_id": stop_id, "occupancy": vehicle.onboard, "capacity": vehicle.capacity})

    def _next_gps_timestamp(self, vehicle_id: str) -> datetime:
        candidate = datetime.now(timezone.utc)
        previous = self._last_gps_ts.get(vehicle_id)
        if previous is not None and candidate <= previous:
            candidate = previous + timedelta(microseconds=1)
        self._last_gps_ts[vehicle_id] = candidate
        return candidate

    async def emit_gps(self, vehicle: Vehicle):
        lat, lon = self._position(vehicle)
        if self.faults.config.gps_drift_m and self.faults.hit(0.5):
            delta = self.faults.config.gps_drift_m / 111_000
            lat += self.demand.rng.uniform(-delta, delta)
            lon += self.demand.rng.uniform(-delta, delta)
        payload = {"event_id": str(uuid.uuid4()), "vehicle_id": vehicle.vehicle_id, "route_id": vehicle.route_id, "direction": vehicle.direction,
                   "ts": iso(self._next_gps_timestamp(vehicle.vehicle_id)), "lat": lat, "lon": lon,
                   "speed_kph": vehicle.speed_kph, "signature": "DEV"}
        if not self.faults.hit(self.faults.config.network_drop_rate):
            await self.transport.send("/v1/ingest/gps", payload)

    async def step(self, seconds: float = 10.0):
        self.clock.advance(seconds)
        if self._late_events:
            due=[x for x in self._late_events if x[0] <= self.clock.current.timestamp()]
            self._late_events=[x for x in self._late_events if x[0] > self.clock.current.timestamp()]
            for _, late_event in due:
                await self.transport.send("/v1/ingest/etm-events", late_event)
                self.log("LATE_SENT", self.scenario.vehicles[0], late_event)
        for vehicle in self.scenario.vehicles:
            if not vehicle.active:
                continue
            if self.faults.hit(self.faults.config.breakdown_rate):
                vehicle.active = False
                self.log("BREAKDOWN", vehicle, {})
                continue
            route = self.scenario.routes[vehicle.route_id]
            active_stops = self._vehicle_stops(vehicle)
            stop_id = active_stops[vehicle.stop_index]
            stop = self.scenario.stop(stop_id)
            if vehicle.dwell_remaining > 0:
                vehicle.dwell_remaining = max(0, vehicle.dwell_remaining - seconds * self.clock.speed)
                await self.emit_gps(vehicle)
                continue
            if vehicle.ticket_mode == "OD":
                # Exact simulator truth: each passenger leaves at the destination
                # recorded on their own (or grouped) ticket, never by random draw.
                leaving = [p for p in vehicle.onboard_manifest if p["to_stop_id"] == stop_id]
                alightings = sum(int(p["passengers"]) for p in leaving)
                vehicle.onboard_manifest = [p for p in vehicle.onboard_manifest if p["to_stop_id"] != stop_id]
                vehicle.onboard = max(0, vehicle.onboard - alightings)
            else:
                # Retain legacy behavior for non-OD scenario configurations.
                alightings = min(vehicle.onboard, self.demand.poisson(max(0.1, vehicle.onboard * 0.12)))
                vehicle.onboard = max(0, vehicle.onboard - alightings)

            if self.interactive_etm:
                boardings = 0
            else:
                rate = self.demand.rate(self.clock.current, stop, self.context)
                boardings = self.demand.poisson(rate)
                allowed = max(0, vehicle.capacity - vehicle.onboard)
                boardings = min(boardings, allowed)
            destination_indices: list[int] = []
            tickets: list[dict] = []
            if vehicle.ticket_mode == "OD" and not self.interactive_etm:
                directional_route = type(route)(route.route_id, route.name, active_stops)
                destination_indices = self.demand.destinations(directional_route, vehicle.stop_index, boardings)
                boardings = len(destination_indices)
                for idx, destination_index in enumerate(destination_indices):
                    vehicle.onboard_manifest.append({
                        "ticket_hash": hashlib_sha(f"{vehicle.trip_id}-{stop_id}-{self.clock.current.isoformat()}-{idx}"),
                        "from_stop_id": stop_id,
                        "to_stop_id": active_stops[destination_index],
                        "passengers": 1,
                    })
                tickets = self._tickets(vehicle, route, destination_indices)
            vehicle.onboard += boardings
            vehicle.last_event_seq = vehicle.stop_index + 1
            await self.emit(vehicle, stop_id, boardings, alightings, vehicle.stop_index + 1, tickets)
            await self.emit_gps(vehicle)
            vehicle.dwell_remaining = self.scenario.dwell_seconds
            next_stop_index = vehicle.stop_index + 1
            if (
                self.faults.config.bunching_rate == 0
                and next_stop_index < len(route.stop_ids)
                and any(
                    other.vehicle_id != vehicle.vehicle_id
                    and other.active
                    and other.route_id == vehicle.route_id
                    and other.direction == vehicle.direction
                    and other.stop_index == next_stop_index
                    for other in self.scenario.vehicles
                )
            ):
                continue
            vehicle.stop_index = next_stop_index
            if vehicle.stop_index >= len(route.stop_ids):
                await self.emit_lifecycle(vehicle, "ENDED")
                vehicle.direction *= -1
                vehicle.stop_index = 0
                vehicle.onboard = 0
                vehicle.onboard_manifest.clear()
                vehicle.trip_number += 1
                await self.emit_lifecycle(vehicle, "STARTED")
                # STARTED resets the backend's previous-trip state. Publish the
                # new trip's first stop immediately so ETM clients never wait for
                # the next simulator tick (and never see an empty bus list for a
                # whole stop interval).
                first_stop = self._vehicle_stops(vehicle)[0]
                vehicle.last_event_seq = 1
                await self.emit(vehicle, first_stop, 0, 0, 1, [])
                await self.emit_gps(vehicle)
                vehicle.dwell_remaining = self.scenario.dwell_seconds

    async def change_capacity(self, vehicle_id: str, new_capacity: int):
        """Change a bus capacity only through the simulator and publish the event."""
        vehicle = next((v for v in self.scenario.vehicles if v.vehicle_id == vehicle_id), None)
        if vehicle is None:
            raise KeyError(f"unknown vehicle: {vehicle_id}")
        if new_capacity < 1 or new_capacity < vehicle.onboard:
            raise ValueError("new capacity must be positive and at least the current onboard count")
        vehicle.capacity = int(new_capacity)
        await self.emit_lifecycle(vehicle, "CAPACITY_CHANGED")

    async def emit_lifecycle(self, vehicle: Vehicle, event_type: str):
        payload = {"event_id": str(uuid.uuid4()), "vehicle_id": vehicle.vehicle_id, "trip_id": vehicle.trip_id,
                   "route_id": vehicle.route_id, "event_type": event_type, "direction": vehicle.direction,
                   "ts": iso(datetime.now(timezone.utc)), "capacity": vehicle.capacity, "signature": "DEV"}
        await self.transport.send("/v1/ingest/trip-lifecycle", payload)

    async def run(self, duration_seconds: float = 60.0):
        self.running = True
        for vehicle in self.scenario.vehicles:
            await self.emit_lifecycle(vehicle, "STARTED")
        elapsed = 0.0
        wall_step = max(0.05, self.scenario.event_interval_seconds / max(1.0, self.clock.speed))
        while self.running and elapsed < duration_seconds:
            await self.step(self.scenario.event_interval_seconds)
            await asyncio.sleep(wall_step)
            elapsed += wall_step
        self.running = False

    def detect_bunching(self, distance_threshold_stops: int = 1) -> list[tuple[str, str]]:
        pairs=[]
        for i,a in enumerate(self.scenario.vehicles):
            for b in self.scenario.vehicles[i+1:]:
                if a.route_id == b.route_id and abs(a.stop_index-b.stop_index) <= distance_threshold_stops and a.vehicle_id != b.vehicle_id:
                    pairs.append((a.vehicle_id,b.vehicle_id))
        return pairs

    def stop(self): self.running = False
    def pause(self): self.clock.paused = True
    def resume(self): self.clock.paused = False
    def jump(self, seconds: float): self.clock.current += timedelta(seconds=seconds)
    def log(self, kind, vehicle, payload, ok=None):
        self.event_log.append({"time": iso(self.clock.current), "kind": kind, "vehicle": vehicle.vehicle_id, "ok": ok, "payload": payload})

    def write_event_log(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for row in self.event_log:
                f.write(json.dumps(row, default=str) + "\n")

    def write_ground_truth(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["ts", "vehicle_id", "route_id", "stop_id", "occupancy", "capacity"])
            writer.writeheader(); writer.writerows(self.ground_truth)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")

def hashlib_sha(value: str) -> str:
    import hashlib
    return hashlib.sha256(value.encode()).hexdigest()
