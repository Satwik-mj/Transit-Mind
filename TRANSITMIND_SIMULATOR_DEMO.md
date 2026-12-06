# TransitMind simulator-driven demo

## What's in this build

- 20 preloaded Kolkata demo stops, three routes and 30 buses (5 starting up and 5 starting down on each route, spread along the route).
- Two buses per route: one forward and one return.
- The simulator is authoritative for passenger occupancy, bus capacity, direction and GPS coordinates.
- Android `prodDebug` reads the API. `fakeDebug` is only a static UI/sample-data mode and is not live simulator data.
- The map polls all three routes and plots the latest simulator GPS coordinates when present.

The stop names and coordinates are illustrative demo data, not a verified public-transit timetable or route feed.

## Run the backend

From the project root, install the Python dependencies if needed, then run:

```bash
uvicorn api.app:app --host 0.0.0.0 --port 8000
```

## Run the simulator

In a second terminal, from the project root:

```bash
python -m simulator.cli run simulator/scenarios/demo.yaml --server http://127.0.0.1:8000 --duration 3600
```

The simulator emits ETM occupancy/ticket events, simulated GPS coordinates and trip lifecycle events. Each bus reverses direction when it reaches the end of its route.

## Change a bus capacity

Capacity is configured per bus in `simulator/scenarios/demo.yaml`. At runtime, call the simulator's `change_capacity()` method from simulator-side control code; it updates the `Vehicle.capacity` value and sends a `CAPACITY_CHANGED` lifecycle event. It rejects a capacity below the current onboard passenger count. Do not change capacity in Android or in the API manually.

## Connect a physical Android phone

The default API URL (`http://10.0.2.2:8000`) is for the Android emulator. For a physical phone, pass the computer's LAN address when building:

```bash
./gradlew :app:assembleProdDebug -PTRANSIT_API_URL=http://YOUR_PC_LAN_IP:8000
```

Then install/run the `prodDebug` variant. Keep the phone and computer on the same Wi-Fi network and allow inbound TCP port 8000 in the computer firewall. The backend is bound to `0.0.0.0` above so the phone can reach it.

## Validation

Python simulator/backend tests: `pytest -q`.
