from __future__ import annotations
import math
from pathlib import Path
import yaml
from .models import Route, Scenario, Stop, Vehicle


def load_scenario(path: str | Path) -> Scenario:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    stops = {
        s["id"]: Stop(s["id"], s["name"], float(s["lat"]), float(s["lon"]), int(s["seq"]))
        for s in raw["stops"]
    }
    routes = {r["id"]: Route(r["id"], r["name"], list(r["stops"])) for r in raw["routes"]}
    vehicles = []
    for v in raw["fleet"]:
        stop_index = int(v.get("stop_index", 0))
        route = routes[v["route_id"]]
        if not 0 <= stop_index < len(route.stop_ids):
            raise ValueError(f"{v['id']}: stop_index {stop_index} is outside route {route.route_id} ({len(route.stop_ids)} stops)")
        vehicles.append(Vehicle(v["id"], v["route_id"], int(v["capacity"]), v["ticket_mode"],
                                stop_index=stop_index, direction=int(v.get("direction", 1))))
    fault_raw = raw.get("faults", {})
    return Scenario(
        name=raw.get("name", "scenario"), city=raw.get("city", "demo"), stops=stops,
        routes=routes, vehicles=vehicles, seed=int(raw.get("seed", 42)),
        event_interval_seconds=float(raw.get("event_interval_seconds", 10)),
        dwell_seconds=float(raw.get("dwell_seconds", 20)),
        speed_multiplier=float(raw.get("speed_multiplier", 1)),
    )


def built_in_demo() -> Scenario:
    """Load the same 20-stop, three-route demo network used by the API."""
    return load_scenario(Path(__file__).parent / "scenarios" / "demo.yaml")


def load_gtfs_stops_routes(gtfs_zip: str, fleet: list[Vehicle] | None = None) -> Scenario:
    import csv, zipfile
    with zipfile.ZipFile(gtfs_zip) as z:
        def rows(name):
            with z.open(name) as f:
                return list(csv.DictReader((line.decode("utf-8-sig") for line in f)))
        stop_rows=rows("stops.txt"); route_rows=rows("routes.txt"); trip_rows=rows("trips.txt");
        stop_ids_by_trip={}
        try: stop_rows_order=rows("stop_times.txt")
        except KeyError: stop_rows_order=[]
    stops={r["stop_id"]: Stop(r["stop_id"], r.get("stop_name",r["stop_id"]), float(r["stop_lat"]), float(r["stop_lon"]), 0) for r in stop_rows}
    route_map={r["route_id"]: r.get("route_short_name") or r.get("route_long_name") or r["route_id"] for r in route_rows}
    for r in stop_rows_order:
        stop_ids_by_trip.setdefault(r["trip_id"], []).append((int(r.get("stop_sequence",0)), r["stop_id"]))
    route_stops={}
    for t in trip_rows:
        rid=t["route_id"]; seq=[sid for _,sid in sorted(stop_ids_by_trip.get(t["trip_id"],[]))]
        if seq and rid not in route_stops: route_stops[rid]=seq
    routes={rid: Route(rid,route_map.get(rid,rid),seq) for rid,seq in route_stops.items()}
    if not routes: raise ValueError("GTFS did not contain usable routes/trips/stop_times")
    if fleet is None: fleet=[Vehicle(f"GTFS-BUS-{i+1:02d}",rid,40,"TAP_IN_OUT") for i,rid in enumerate(routes)]
    return Scenario("gtfs-import", "GTFS", stops, routes, fleet, seed=42)
