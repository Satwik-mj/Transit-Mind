"""Origin-destination passenger ledger for OD-enabled ETM tickets.

A ticket party remains onboard until the bus reaches its declared destination.
The ledger is scoped to a single vehicle trip so tickets from a previous trip
cannot leak into the next trip.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable


@dataclass(frozen=True)
class PassengerJourney:
    ticket_hash: str
    from_stop_id: str
    to_stop_id: str
    passengers: int
    boarded_at: datetime


def validate_ticket_journeys(
    *,
    event_stop_id: str,
    tickets: Iterable[object],
    route_stops: list[str],
    boardings: int,
    direction: int = 1,
) -> list[str]:
    errors: list[str] = []
    # Route stop order is directional: a return bus traverses the same route backwards.
    if direction == -1:
        route_stops = list(reversed(route_stops))
    try:
        origin_index = route_stops.index(event_stop_id)
    except ValueError:
        return ["boarding_stop_not_on_route"]

    tickets = list(tickets)
    ticket_boardings = sum(int(getattr(ticket, "passengers", 0)) for ticket in tickets)
    if ticket_boardings != boardings:
        errors.append("ticket_passenger_total_mismatch")

    seen_hashes: set[str] = set()
    for ticket in tickets:
        ticket_hash = str(getattr(ticket, "ticket_hash", ""))
        from_stop_id = getattr(ticket, "from_stop_id", None) or event_stop_id
        to_stop_id = getattr(ticket, "to_stop_id", None)
        if ticket_hash in seen_hashes:
            errors.append("duplicate_ticket_hash_in_event")
        seen_hashes.add(ticket_hash)
        if from_stop_id != event_stop_id:
            errors.append("ticket_origin_mismatch")
        if not to_stop_id:
            errors.append("od_ticket_missing_destination")
            continue
        if to_stop_id not in route_stops:
            errors.append("destination_not_on_route")
            continue
        if route_stops.index(to_stop_id) <= origin_index:
            errors.append("destination_not_ahead_of_origin")
    return sorted(set(errors))


def alight_at_stop(manifest: list[PassengerJourney], stop_id: str) -> tuple[int, list[PassengerJourney]]:
    leaving = [journey for journey in manifest if journey.to_stop_id == stop_id]
    staying = [journey for journey in manifest if journey.to_stop_id != stop_id]
    return sum(j.passengers for j in leaving), staying


def append_boardings(
    manifest: list[PassengerJourney],
    tickets: Iterable[object],
    event_stop_id: str,
    boarded_at: datetime,
) -> list[PassengerJourney]:
    additions = [
        PassengerJourney(
            ticket_hash=str(ticket.ticket_hash),
            from_stop_id=str(ticket.from_stop_id or event_stop_id),
            to_stop_id=str(ticket.to_stop_id),
            passengers=int(ticket.passengers),
            boarded_at=boarded_at,
        )
        for ticket in tickets
    ]
    return [*manifest, *additions]


def destination_counts(manifest: Iterable[PassengerJourney]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for journey in manifest:
        counts[journey.to_stop_id] = counts.get(journey.to_stop_id, 0) + journey.passengers
    return counts
