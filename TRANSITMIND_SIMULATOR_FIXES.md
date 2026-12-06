# TransitMind simulator integration fixes

This revision addresses the two ingestion errors seen when running the demo simulator:

- GPS timestamps now retain microsecond precision and are strictly increasing per vehicle, including when the system clock produces an equal or earlier timestamp.
- OD ticket validation now evaluates the route in the bus's current direction. A return-direction passenger can therefore travel to a stop earlier in the route's canonical forward ordering, provided it is ahead in the return direction.

## Run on Windows PowerShell

From the `TransitMind_Product` directory, start the API in terminal 1:

```powershell
python -m uvicorn api.app:app --host 0.0.0.0 --port 8000
```

Start the simulator in terminal 2:

```powershell
python -m simulator.cli run simulator/scenarios/demo.yaml --server http://127.0.0.1:8000 --duration 3600
```

The project test suite was run after these changes: **95 passed**. Two existing FastAPI deprecation warnings remain; they are unrelated to simulator ingestion.
