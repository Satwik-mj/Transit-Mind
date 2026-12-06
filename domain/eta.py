from __future__ import annotations

import math
from datetime import datetime, timezone

from .history import HistoryStore


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def route_distance_km(stops: dict, route_stops: list[str], start_index: int, target_index: int) -> float:
    if target_index <= start_index:
        return 0.0
    total = 0.0
    for i in range(start_index, target_index):
        a, b = stops[route_stops[i]], stops[route_stops[i + 1]]
        a_lat = a.lat if hasattr(a, "lat") else a["lat"]
        a_lon = a.lon if hasattr(a, "lon") else a["lon"]
        b_lat = b.lat if hasattr(b, "lat") else b["lat"]
        b_lon = b.lon if hasattr(b, "lon") else b["lon"]
        total += haversine_km(a_lat, a_lon, b_lat, b_lon)
    return total


def estimate_eta_minutes(
    stops: dict,
    route_stops: list[str],
    current_index: int,
    target_index: int,
    current_lat: float | None,
    current_lon: float | None,
    current_speed_kph: float | None,
    route_id: str,
    when: datetime | None = None,
    history: HistoryStore | None = None,
    dwell_seconds_per_stop: float = 20.0,
) -> float:
    if target_index <= current_index:
        return 0.0
    when = when or datetime.now(timezone.utc)
    if current_lat is not None and current_lon is not None:
        # A live GPS position already lies somewhere along the route segment.
        # Measure from that point to the target instead of adding the full
        # stop-to-stop route distance again (which would double-count distance).
        target = stops[route_stops[target_index]]
        target_lat = target.lat if hasattr(target, "lat") else target["lat"]
        target_lon = target.lon if hasattr(target, "lon") else target["lon"]
        distance = haversine_km(current_lat, current_lon, target_lat, target_lon)
    else:
        distance = route_distance_km(stops, route_stops, current_index, target_index)
    speed = current_speed_kph if current_speed_kph and current_speed_kph > 3 else 24.0
    travel_min = distance / speed * 60.0
    dwell_min = max(0, target_index - current_index - 1) * dwell_seconds_per_stop / 60.0
    delay_min = (history.delay_mean(route_id, when) / 60.0) if history else 0.0
    return max(0.0, round(travel_min + dwell_min + delay_min, 1))
