# TransitMind ETM follow-up fix

This update addresses the empty bus selector in the conductor ETM workflow.

## Why this happened
The demo scenario is configured for 60x speed for unattended simulation. The CLI also used 60x as its default, even in interactive ETM mode. Buses therefore moved through stops and trip turnarounds much too quickly for a human-operated ticket machine. The backend also cleared the previous trip's ETM context at trip start and waited until the next simulation tick to publish the new first stop.

## What changed
- Interactive ETM now defaults to 1x speed. Ordinary non-interactive simulation keeps the scenario speed.
- The simulator publishes the first stop of a new trip immediately after a turnaround.
- Android ETM shows its configured backend URL and a more useful status when the backend responds with an empty bus list.
- Android ETM keeps a selected destination while it remains ahead of the bus.

## Start it
From `TransitMind_Product`:

Terminal 1:
```powershell
python -m uvicorn api.app:app --host 0.0.0.0 --port 8000
```

Terminal 2:
```powershell
python -m simulator.cli run simulator/scenarios/demo.yaml --server http://127.0.0.1:8000 --duration 3600 --interactive-etm
```

Do not add `--speed 60` for a conductor-operated session. The default is now 1x.

## Android build
From `android-transitmind` (replace the sample IP with the PC's Wi-Fi IPv4 address):
```powershell
.\gradlew.bat :app:assembleProdDebug -PTRANSIT_API_URL=http://192.168.1.5:8000
```
Install the newly built `prodDebug` APK on the phone. Building alone does not install it.

## Validation
- `pytest -q`: 101 passed.
- Python compile check: passed.
- Android Gradle compile: not verified here because `services.gradle.org` was unreachable while downloading Gradle 8.13.
