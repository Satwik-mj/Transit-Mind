# TransitMind — Kolkata bus crowding prediction

TransitMind is a course-project prototype for showing commuters how crowded an approaching local bus is likely to be. The demo uses a simulated Electronic Ticketing Machine (ETM) feed. Each ticket records a journey from boarding stop **x** to destination stop **y**; the passenger is treated as onboard until the bus reaches **y**.

The repository contains three connected parts:

1. **Android commuter app** — a live map, stop arrivals, bus occupancy, crowd forecasts, journey comparison, alerts and settings.
2. **FastAPI backend** — validates ETM/GPS events, maintains a per-trip passenger ledger, calculates occupancy, forecasts upcoming stops and exposes the app API.
3. **ETM simulator + control panel** — creates passengers and origin–destination tickets, moves buses along predefined routes, sends simulated ETM/GPS events and shows the fleet and ticket stream in a browser.

The primary demo route is **Maidan → Esplanade → Park Street → Rabindra Sadan → Netaji Bhavan → Jatin Das Park → Kalighat → Tollygunge**. Its stops, order and bus capacity are predefined in the demo network.

## How the crowd calculation works

For a bus trip, the backend stores a manifest of ticketed passenger groups. At each stop `s`:

```text
alightings(s) = passengers in the onboard ledger whose ticket destination is s
occupancy(s) = previous occupancy - alightings(s) + new ticketed boardings(s)
```

Example:

- At Maidan, 3 people board: 2 have tickets `Maidan → Park Street`, 1 has `Maidan → Tollygunge`. Occupancy becomes 3.
- At Esplanade, nobody boards or leaves. Occupancy remains 3.
- At Park Street, the 2 passengers whose tickets end there leave. Occupancy becomes 1.
- The remaining passenger stays onboard until Tollygunge.

The OD ticket passenger total must equal the ETM event's `boardings`. The origin must match the event stop, the destination must be later on the same route, ticket IDs cannot be reused during the same trip, and the calculated load cannot exceed the configured capacity. Invalid events are rejected rather than silently changing the passenger count.

The demo emits an ETM stop heartbeat at every stop, including stops where nobody buys a ticket. That allows the simulator to update a bus's displayed stop even when no new ticket is issued. GPS events are also sent and are used for ETA estimation. A real ETM feed that only sends ticket-sale events would not be enough to locate a bus reliably when there are no boardings; a real deployment should use GPS or a stop-arrival heartbeat.

## Crowd labels

The current thresholds are configured in `.env.example` and `domain/capacity.py`:

| Occupancy / capacity | Label |
|---|---|
| Below 60% | Low |
| 60% through 85% | Medium |
| Above 85% but below 100% | High |
| 100% | Full |

Capacity is the configured maximum number of passengers onboard (including standing passengers), not the number of seats. The demo uses 40 passengers on R1/R2 buses and 50 on R3 buses.

## Run the complete demo

### 1. Prepare Python environment

From the repository root:

**Windows PowerShell**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

The supplied `.env.example` is configured for local development. In development mode the simulator uses the `DEV` signature and the API allows it. Do not use that setting for a public deployment.

### 2. Generate the historical profiles

Do this before starting the API so it loads the history at startup:

```bash
python -m simulator.cli history --days 90 --output simulator/data/history.csv
```

The repository also includes a generated sample history file, so this step can be skipped for a quick first run. The history is synthetic and should be regenerated when you want a fresh demo dataset.

### 3. Start the backend

In terminal 1:

```bash
uvicorn api.app:app --reload --host 0.0.0.0 --port 8000
```

Useful links:

- API health: `http://127.0.0.1:8000/v1/health`
- Interactive API docs: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/v1/openapi.json`

### 4. Start the ETM simulator

In terminal 2:

```bash
python -m simulator.cli run simulator/scenarios/demo.yaml --server http://127.0.0.1:8000 --speed 10 --duration 180
```

This runs the Kolkata demo fleet for 180 wall-clock seconds at 10× simulation speed. The simulator writes `simulator/data/ground_truth.csv` and `simulator/data/events.jsonl` for inspection. The ground-truth file is the simulator's actual onboard count and can be used to compare with backend readings.

### 5. Open the simulator control panel (optional)

In terminal 3:

```bash
uvicorn simulator.control_panel:app --reload --host 0.0.0.0 --port 8010
```

Open `http://127.0.0.1:8010/`. The panel shows route stops, live simulator fleet load, onboard ticket destinations, recent ETM ticket groups and simulation controls. Press **Start** to run the control-panel simulator. **Use either this Start button or the CLI simulator in step 4, not both at once**, because both produce events for the same demo buses.

## Run the Android app

1. Open `android-transitmind/` in Android Studio.
2. Let Android Studio sync the Gradle project and install the required Android SDK (compile SDK 35).
3. For an offline UI walkthrough, select the `fakeDebug` build variant.
4. To connect to the running local backend, select `prodDebug` and run on an Android emulator. The app's base URL is `http://10.0.2.2:8000`, which maps to the host computer from the standard Android emulator.
5. For a physical Android phone, change the base URL in `app/src/main/java/com/transitmind/app/MainActivity.kt` to the computer's LAN IP and allow port 8000 through the computer firewall.

The Android app manifest permits cleartext HTTP for this local development demo. Use HTTPS and disable cleartext traffic before any public/production deployment.

The Firebase token registration is optional for the course demo. The app will still open without a Firebase project; push delivery requires Firebase configuration and a connected delivery provider.

**Build verification note:** the source was reviewed and the Python/backend tests were run in this environment, but an Android APK was not built here because an Android SDK/Android Studio toolchain is not installed in the build environment. Android Studio should perform the final Gradle sync and build on your machine.

## Test the backend

From the repository root with the Python environment active:

```bash
python -m pytest -q
```

The current suite contains 89 tests covering capacity classification, ETM validation, OD ticket-ledger occupancy, route sequencing, API workflows, simulator events, forecasting, ETA, alerts and recommendations.

## Important API endpoints

| Endpoint | Purpose |
|---|---|
| `POST /v1/ingest/etm-events` | Receive ETM boarding tickets and update onboard passenger ledger |
| `POST /v1/ingest/gps` | Receive bus GPS updates |
| `POST /v1/ingest/trip-lifecycle` | Start/end a trip and reset trip-scoped state |
| `GET /v1/routes/{route_id}/stops` | Return the ordered route stops |
| `GET /v1/routes/{route_id}/buses` | Return live buses on a route |
| `GET /v1/buses/{bus_id}` | Return current bus occupancy and crowd label |
| `GET /v1/buses/{bus_id}/forecast?stop_id=S01` | Return up to five upcoming-stop forecasts |
| `POST /v1/journeys/search` | Compare buses by fastest, balanced or least-crowded preference |
| `GET /v1/stops/{stop_id}/typical-crowd` | Return historical crowd profile for a stop |
| `POST /v1/alerts/subscriptions` | Subscribe to crowd-level alerts |
| `GET /v1/alerts/events` | Read generated alert events |

An OD ticket in the ETM request has this shape:

```json
{
  "ticket_hash": "unique-ticket-id",
  "from_stop_id": "S01",
  "to_stop_id": "S03",
  "fare_type": "FULL",
  "passengers": 2
}
```

## Project structure

```text
api/                 FastAPI routes and Pydantic request/response schemas
domain/              Occupancy, OD ledger, crowd labels, forecasting and ETA
adapters/             Runtime configuration and Redis adapter
persistence/          SQLAlchemy models and repository boundary
simulator/             Bus/ETM simulator, demo routes, demand and control panel
android-transitmind/   Kotlin + Jetpack Compose commuter application
tests/                 Backend unit and integration tests
```

## Scope and assumptions to disclose in the course demo

- **The OD assumption is intentional:** the simulator treats ticket destination `y` as the actual alighting stop. If a passenger gets off early/late in reality, the model will be wrong unless corrected data is supplied.
- **All current passenger loads are simulated.** The sample is not connected to WBTC or a private Kolkata bus operator's production ETM system.
- **Current occupancy is deterministic from the ticket ledger in OD mode.** The forecasting problem is different: passengers who board at future stops are not yet ticketed, so future load uses the ticketed onboard destinations plus a historical stop-to-stop demand profile.
- **The forecaster is a historical baseline, not LightGBM/XGBoost/LSTM.** Those algorithms were proposed in the slides but are not implemented in this code version. Do not describe the present build as using a trained deep-learning model.
- **Synthetic evaluation is not real-world accuracy evidence.** The simulator can provide ground truth for testing the software pipeline, but a pilot with real passenger counts is needed to measure operational accuracy.
- **Location:** ETM stop heartbeats advance the demo's current-stop field even when zero tickets are sold; GPS is also ingested for ETA. On a real bus, use GPS/AVL or reliable stop-arrival messages rather than assuming that every stop has a ticket purchase.
- **No passenger identity is needed.** The backend stores ticket hashes and journey stop IDs for the ledger, not passenger names or personal identities.

For a real operator integration, the ETM adapter would need to map that operator's actual ticket format, trip/route identifiers, stop IDs, clock behavior and no-fare/passenger categories to the API contract.

## Interactive ETM ticket-purchase demo

TransitMind supports a conductor-operated ETM workflow in addition to the automatic-demand simulation.

1. Start the API from `TransitMind_Product`:
   `python -m uvicorn api.app:app --host 0.0.0.0 --port 8000`
2. Start the fleet in manual-ticket mode (the buses still move and report GPS/stop heartbeats, but the simulator creates no synthetic passenger boardings):
   `python -m simulator.cli run simulator/scenarios/demo.yaml --server http://127.0.0.1:8000 --duration 3600 --interactive-etm`
3. Open the desktop ETM at `http://127.0.0.1:8000/etm`.
4. In the Android app, use the **ETM** tab. Both interfaces issue tickets through `POST /v1/etm/tickets` and share the same backend OD passenger ledger and occupancy.

The boarding stop is always the bus's latest reported stop. Only forward destinations are offered. Capacity is enforced by the backend. A successful issue returns a ticket receipt and publishes the updated occupancy to live subscribers. The demo fare rule is ₹5 per route segment per full-fare passenger; half fare is 50%, while pass and zero-fare tickets cost ₹0. This is an illustrative demo tariff, not a real transit fare schedule.

For a physical Android phone, replace the default emulator API address (`10.0.2.2`) with the computer's LAN IP, e.g. `-PTRANSIT_API_URL=http://192.168.x.x:8000` when building the `prodDebug` variant. Keep the phone and computer on the same Wi-Fi network and allow inbound TCP port 8000 in the computer firewall.

To build the Android production-connected app from Windows PowerShell, run from `android-transitmind` (replace the LAN IP and API key if applicable):

` .\gradlew.bat assembleProdDebug -PTRANSIT_API_URL=http://192.168.1.10:8000 -PTRANSIT_API_KEY=YOUR_API_KEY `

For the local development server with no API key, omit `-PTRANSIT_API_KEY`. The ETM screen is available in the `prodDebug` app variant; the `fakeDebug` variant is sample-data-only.
