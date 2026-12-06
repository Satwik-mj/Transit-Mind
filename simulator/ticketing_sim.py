#!/usr/bin/env python3
"""Small Stage-1 ETM contract smoke simulator.

Stage 2 will replace this with the full fleet/movement/demand simulator from the plan.
This version exists so the /v1/ingest/etm-events contract can be exercised today.
"""
import argparse
import json
import time
import urllib.error
import urllib.request
import uuid


def post(server: str, body: dict, key: str | None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-API-Key"] = key
    req = urllib.request.Request(server + "/v1/ingest/etm-events", json.dumps(body).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        print("server rejected:", exc.code, exc.read().decode())
    except OSError as exc:
        print("cannot reach server:", exc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default="http://localhost:8000")
    parser.add_argument("--bus", default="101A")
    parser.add_argument("--route", default="R1")
    parser.add_argument("--trip", default="R1-DEMO-001")
    parser.add_argument("--stop", default="S1")
    parser.add_argument("--boardings", type=int, default=5)
    parser.add_argument("--alightings", type=int, default=0)
    parser.add_argument("--key", default=None)
    args = parser.parse_args()

    now = time.time()
    event = {
        "event_id": str(uuid.uuid4()),
        "device_id": f"SIM-{args.bus}",
        "vehicle_id": args.bus,
        "route_id": args.route,
        "trip_id": args.trip,
        "stop_id": args.stop,
        "stop_seq": 1,
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "ticket_mode": "TAP_IN_OUT",
        "boardings": args.boardings,
        "alightings": args.alightings,
        "tickets": [],
        "lat": 13.34,
        "lon": 77.10,
        "device_battery": 90,
        "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "signature": "DEV" if not args.key else "REPLACE_WITH_HMAC",
    }
    result = post(args.server, event, args.key)
    if result:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
