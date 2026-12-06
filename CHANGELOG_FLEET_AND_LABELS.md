# Fleet expansion, station names and ETM direction labels

## Fleet: 5 up + 5 down buses on every route (30 buses)
- New single source of truth: `domain/demo_fleet.py`. The API's `VEHICLE_ROUTES` and the ingestion
  registry are built from it, so the simulator, API and validation can no longer disagree.
- `simulator/scenarios/demo.yaml` lists the same 30 buses. BUS-01..BUS-06 keep their old ids;
  BUS-07..BUS-30 are new. Ids are numeric because every bus turns round at the end of its trip, so
  "up"/"down" only describes where a bus *starts*.
- Buses are spread along each route (new optional `stop_index` per bus in the scenario file) instead of
  all starting at the terminus. No bus starts on its terminal stop.
- `tests/test_fleet.py` checks 5+5 per route, spacing, that demo.yaml == fleet table == API registry, and
  that the whole fleet is accepted by the API.

## ETM: up and down buses are now distinguishable
- Bus selector (Android + desktop `/etm`) shows `BUS-02 • R1 • Tollygunge → Maidan` (stops are already
  in the bus's own direction of travel), with `Down • now at <station> (<code>)` underneath in the list.
- Direction wording is now Up / Down everywhere on the ETM screens.

## Journey: station names next to codes
- Origin / destination are dropdowns listing `Name (CODE)` instead of free-text code fields (the old hint
  claimed names worked, but the API only accepts codes; it also mentioned S24 although the network ends at S20).
- Result cards and the bus-detail dialog show `Park Street (S03)` for the current stop, boarding stop and
  every stop in the along-route forecast.

## Not verified here
- Android Gradle build (no SDK in the authoring environment). Python: `pytest -q` -> 105 passed.
