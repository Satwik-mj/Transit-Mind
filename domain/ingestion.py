from __future__ import annotations

import hashlib
import hmac
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from api.schemas import ETMEvent, GPSIngest, TripLifecycle
from domain.demo_fleet import DEMO_FLEET
from domain.occupancy import OccupancyReading, OccupancyTracker, InvalidReading, OverCapacity, DuplicateTransaction
from domain.od_ledger import PassengerJourney, alight_at_stop, append_boardings, validate_ticket_journeys


@dataclass
class EntityRegistry:
    vehicles: dict[str, int] = field(default_factory=dict)
    routes: set[str] = field(default_factory=set)
    stops: set[str] = field(default_factory=set)
    route_stops: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def demo(cls) -> "EntityRegistry":
        return cls(
            vehicles={bus.vehicle_id: bus.capacity for bus in DEMO_FLEET},
            routes={"R1", "R2", "R3"},
            stops={f"S{i:02d}" for i in range(1, 21)},
            route_stops={
                "R1": [f"S{i:02d}" for i in range(1, 9)],
                "R2": [f"S{i:02d}" for i in range(9, 16)],
                "R3": [f"S{i:02d}" for i in range(15, 21)],
            },
        )

    def validate_etm(self, e: ETMEvent) -> list[str]:
        errors: list[str] = []
        if e.vehicle_id not in self.vehicles:
            errors.append("unknown_vehicle")
        if e.route_id not in self.routes:
            errors.append("unknown_route")
        if e.stop_id not in self.stops:
            errors.append("unknown_stop")
        route = self.route_stops.get(e.route_id, [])
        if e.direction == -1:
            route = list(reversed(route))
        if route and e.stop_id in route and e.stop_seq != route.index(e.stop_id) + 1:
            errors.append("stop_seq_mismatch")
        elif route and e.stop_id not in route:
            errors.append("stop_not_on_route")
        return errors


@dataclass
class IngestState:
    registry: EntityRegistry
    trackers: dict[str, OccupancyTracker] = field(default_factory=dict)
    accepted_event_ids: set[str] = field(default_factory=set)
    rejected: list[dict[str, Any]] = field(default_factory=list)
    gps: dict[str, GPSIngest] = field(default_factory=dict)
    bus_directions: dict[str, int] = field(default_factory=dict)
    lifecycle: dict[str, TripLifecycle] = field(default_factory=dict)
    last_stop_seq: dict[tuple[str, str], int] = field(default_factory=dict)
    last_event_ts: dict[str, float] = field(default_factory=dict)
    readings: list[OccupancyReading] = field(default_factory=list)
    subscribers: set[Any] = field(default_factory=set)
    od_ledger: dict[tuple[str, str], list[PassengerJourney]] = field(default_factory=dict)
    seen_od_ticket_hashes: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    latest_etm: dict[str, ETMEvent] = field(default_factory=dict)
    latest_reading: dict[str, OccupancyReading] = field(default_factory=dict)

    def tracker_for(self, vehicle_id: str) -> OccupancyTracker:
        if vehicle_id not in self.trackers:
            cap = self.registry.vehicles.get(vehicle_id, 60)
            from domain.capacity import Vehicle
            self.trackers[vehicle_id] = OccupancyTracker(
                Vehicle(vehicle_id, "city-standard", int(cap * .5), int(cap * .75), cap),
                allow_over_capacity=True,
            )
        return self.trackers[vehicle_id]


def verify_hmac(payload: dict[str, Any], signature: str, secret: str | None, development: bool = False) -> bool:
    if development and signature == "DEV":
        return True
    if not secret:
        return False
    raw = json.dumps({k: v for k, v in payload.items() if k != "signature"}, sort_keys=True, default=str).encode()
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def validate_time(ts: datetime, sent_at: datetime | None = None, max_skew_seconds: int = 300) -> list[str]:
    now = datetime.now(timezone.utc)
    if ts.tzinfo is None:
        return ["timestamp_missing_timezone"]
    errors: list[str] = []
    if abs((now - ts).total_seconds()) > max_skew_seconds:
        errors.append("timestamp_skew")
    if sent_at is not None and sent_at.tzinfo is not None and sent_at < ts:
        errors.append("sent_at_before_event")
    return errors


def infer_alightings(event: ETMEvent, tracker: OccupancyTracker) -> tuple[int, str, float]:
    if event.ticket_mode == "TAP_IN_OUT" and event.alightings is not None:
        return event.alightings, "DIRECT", 1.0
    if event.ticket_mode == "OD":
        count = sum(t.passengers for t in event.tickets if t.to_stop_id == event.stop_id)
        return min(count, tracker.occupancy), "OD_DESTINATION", 0.95
    # TAP_IN has no destination in the live event. Use a conservative historical-style
    # heuristic: about one sixth of onboard passengers alight at a normal intermediate stop.
    # This is deliberately marked estimated so later models can replace it.
    inferred = min(tracker.occupancy, max(0, round(tracker.occupancy * 0.17)))
    return inferred, "OD_MATRIX_ESTIMATE", 0.45


def apply_etm(state: IngestState, event: ETMEvent, now: float | None = None) -> OccupancyReading:
    errors = state.registry.validate_etm(event)
    errors.extend(validate_time(event.ts, event.sent_at))
    if event.boardings < 0 or (event.alightings is not None and event.alightings < 0):
        errors.append("negative_count")
    if event.ticket_mode == "TAP_IN_OUT" and event.alightings is None:
        errors.append("missing_alightings")

    key = (event.vehicle_id, event.route_id)
    previous_seq = state.last_stop_seq.get(key)
    if previous_seq is not None and event.stop_seq < previous_seq:
        errors.append("stop_seq_out_of_order")

    tracker = state.tracker_for(event.vehicle_id)
    manifest_key = (event.vehicle_id, event.trip_id)
    if event.ticket_mode == "OD":
        route_stops = state.registry.route_stops.get(event.route_id, [])
        errors.extend(validate_ticket_journeys(
            event_stop_id=event.stop_id,
            tickets=event.tickets,
            route_stops=route_stops,
            boardings=event.boardings,
            direction=event.direction,
        ))
        if event.alightings is not None:
            errors.append("od_alightings_must_come_from_ticket_ledger")
        manifest = state.od_ledger.get(manifest_key, [])
        seen_ticket_hashes = state.seen_od_ticket_hashes.get(manifest_key, set())
        if any(ticket.ticket_hash in seen_ticket_hashes for ticket in event.tickets):
            errors.append("duplicate_ticket_hash_in_trip")
        alightings, staying = alight_at_stop(manifest, event.stop_id)
        expected_occupancy = tracker.occupancy - alightings + event.boardings
        if tracker.occupancy != sum(j.passengers for j in manifest):
            # This catches partial/mixed ticket feeds rather than silently drifting.
            errors.append("od_ledger_occupancy_mismatch")
        if expected_occupancy > tracker.vehicle.maximum_capacity and not tracker.allow_over_capacity:
            errors.append(f"occupancy {expected_occupancy} would exceed capacity {tracker.vehicle.maximum_capacity}")
        source, confidence = "OD_DESTINATION_LEDGER", 1.0
    else:
        alightings, source, confidence = infer_alightings(event, tracker)
        staying = []

    if errors:
        raise ValueError(";".join(sorted(set(errors))))

    try:
        reading = tracker.apply(
            event.stop_id, event.ts.timestamp(), event.boardings, alightings,
            event.event_id, now or datetime.now(timezone.utc).timestamp(),
        )
    except DuplicateTransaction as exc:
        raise exc
    except (InvalidReading, OverCapacity) as exc:
        raise exc

    if event.ticket_mode == "OD":
        state.od_ledger[manifest_key] = append_boardings(staying, event.tickets, event.stop_id, event.ts)
        # A ledger total is the authoritative count for OD journeys.
        ledger_total = sum(j.passengers for j in state.od_ledger[manifest_key])
        if ledger_total != reading.occupancy:
            # Roll back the just-applied tracker mutation; this should only occur
            # if a malformed feed bypasses the ticket-total validations above.
            tracker.occupancy -= event.boardings - alightings
            state.od_ledger[manifest_key] = manifest
            tracker.seen_transactions.pop(event.event_id, None)
            raise ValueError("od_ledger_occupancy_mismatch_after_apply")
        state.seen_od_ticket_hashes.setdefault(manifest_key, set()).update(
            str(ticket.ticket_hash) for ticket in event.tickets
        )

    reading.alighting_source = source
    reading.alighting_confidence = confidence
    state.accepted_event_ids.add(event.event_id)
    state.last_stop_seq[key] = event.stop_seq
    state.last_event_ts[event.vehicle_id] = event.ts.timestamp()
    state.readings.append(reading)
    state.latest_etm[event.vehicle_id] = event
    state.latest_reading[event.vehicle_id] = reading
    return reading
