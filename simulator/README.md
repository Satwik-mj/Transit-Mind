# TransitMind ETM simulator — Kolkata OD demo

The simulator creates a small Kolkata bus network with predefined routes, ordered stops and bus capacities. Its main R1 example runs from **Maidan to Tollygunge**. Every demo bus uses OD ticket mode.

## Core behavior

When passengers board at stop `x`, the simulator gives them a destination `y` and records that journey in the vehicle's onboard manifest. On a later stop, only passengers whose recorded destination equals that stop are removed. ETM events group passengers by destination and send `from_stop_id`, `to_stop_id`, `ticket_hash`, `fare_type` and `passengers` to the API.

The simulator also emits an ETM stop heartbeat at every visited stop (even with zero boardings) and separate GPS updates. The heartbeat keeps the displayed current stop current in this demo; GPS supports ETA calculation.

## Commands

Generate historical profiles:

```bash
python -m simulator.cli history --days 90 --output simulator/data/history.csv
```

Run the simulator after starting the API:

```bash
python -m simulator.cli run simulator/scenarios/demo.yaml --server http://127.0.0.1:8000 --speed 10 --duration 180
```

Open the browser control panel:

```bash
uvicorn simulator.control_panel:app --reload --host 0.0.0.0 --port 8010
```

Then visit `http://127.0.0.1:8010/`. The panel includes start/stop/pause/resume controls, simulation speed, route stops, live fleet occupancy, onboard destination counts, ETM ticket groups and fault toggles.

Use either the CLI simulator or the control-panel **Start** button, not both at once.

## Output files

- `simulator/data/ground_truth.csv` — actual simulator occupancy at each visited bus stop.
- `simulator/data/events.jsonl` — ETM/GPS/lifecycle event log.
- `simulator/data/history.csv` — generated synthetic historical occupancy and delay profiles.

These are synthetic demo data, not operator data or validation of real-world prediction accuracy.
