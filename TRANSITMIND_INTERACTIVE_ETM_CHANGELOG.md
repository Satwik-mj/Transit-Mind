# Interactive ETM workflow changes

- Added `GET /v1/etm/context` to expose each active bus's route, direction, current ETM stop, occupancy, capacity and forward stops.
- Added `POST /v1/etm/tickets` to issue a unique origin-destination ticket, apply it through the existing OD ledger, enforce route direction and bus capacity, and return a fare receipt.
- Added a desktop conductor console at `/etm` with live bus refresh, forward-only destination selection, fare category, passenger quantity, ticket receipt and optional API-key entry.
- Added an Android **ETM** navigation tab with the same live context and ticket purchase API. Android API-key configuration is supported through `TRANSIT_API_KEY` at build time.
- Added `--interactive-etm` simulator mode: buses continue moving and emitting GPS/stop heartbeats, but synthetic passenger boarding is disabled. Passenger occupancy changes only when tickets are issued, then passengers alight at their ticket destinations.
- Ticket issuance and ETM ingestion share a lock around OD ledger mutation to prevent simultaneous ticket sales from bypassing capacity checks.
- Demo fare policy: ₹5 per route segment for full fare, 50% half fare, and ₹0 for pass/zero-fare categories. This is only a demo tariff.
- Added integration tests for successful ticket issue, shared occupancy updates, invalid backward destinations and capacity rejection.

## Validation

- Python compile check: passed.
- Backend test suite: 97 passed; two existing FastAPI `on_event` deprecation warnings.
- Desktop ETM route smoke test: passed.
- Android Gradle build: not verified in this environment because the Gradle 8.13 wrapper distribution could not be downloaded (`UnknownHostException: services.gradle.org`).

## Follow-up fix: Android ETM empty bus list

- Interactive ETM mode now defaults to 1x simulation speed instead of inheriting the demo scenario's 60x unattended speed. This keeps stops available long enough for a conductor to select a bus and issue tickets.
- At a route turnaround, the simulator now publishes the new trip's first-stop ETM/GPS heartbeat immediately after the lifecycle reset. The ETM context therefore does not wait for the next simulator tick to repopulate that bus.
- Android ETM now displays the compiled backend URL, distinguishes a reachable backend with zero active ETM buses from a network failure, and preserves the selected destination while it remains ahead of the bus.
- Added regression tests for interactive speed selection and immediate turnaround heartbeat.

Validation: 101 Python tests passed; Python compilation passed. Android Gradle compilation remains unverified because this environment cannot resolve `services.gradle.org` to download the Gradle 8.13 wrapper distribution.
