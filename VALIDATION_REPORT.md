# TransitMind validation report

Validated in the preparation environment on 5 December 2026.

## Passed

- Python bytecode compilation: `python -m compileall -q api adapters domain simulator persistence`
- Backend/unit/integration test suite: **89 passed**
- Simulator control-panel HTTP smoke checks: `/`, `/status`, `/route`, `/fleet`, `/events` — **5/5 passed**
- Android manifest XML parse: valid
- Live HTTP integration: started the FastAPI backend, ran the CLI simulator against it, confirmed R1 bus readings/current stop/occupancy/ETA, retrieved a five-stop forecast, and confirmed the rejected ETM event list was empty

## Not built here

The Android APK was not compiled in this environment because Android SDK / Android Studio tooling is unavailable. The Kotlin/Gradle project is included; open `android-transitmind/` in Android Studio, sync Gradle, then build `fakeDebug` or `prodDebug` on a machine with Android SDK platform 35 installed.

## Warnings

Pytest reports two FastAPI deprecation warnings because the API startup hook still uses `@app.on_event("startup")`. They do not fail the suite. This can be migrated to a FastAPI lifespan handler in a later cleanup.

## Interpretation

All passenger-flow tests use the simulator's declared assumption that a passenger alights exactly at the destination stop printed on the ticket. Synthetic test results validate software behavior under that assumption; they are not evidence of real-world passenger-counting accuracy.
