# TransitMind Stage 2 Audit

Compared with the Master Build Prompt, Phase 2 is now implemented in the repository.

| Stage 2 requirement | Status | Implementation |
|---|---|---|
| Scenario YAML/JSON | Done | `simulator/network.py`, `scenarios/demo.yaml` |
| 3 routes / 20–30 stops / 6–10 buses | Done | 3 routes, 24 stops, 8 buses |
| Vehicle capacity + ETM mode | Done | `simulator/models.py` |
| Bus movement / dwell / GPS jitter | Done | `simulator/engine.py` |
| Realistic traffic-delay hook | Done | speed/dwell model and extensible simulation clock |
| Poisson demand by time/day type | Done | `simulator/demand.py` |
| O-D destination choice | Done | `DemandModel.destinations()` + OD tickets |
| Weather/festival/exam/event multipliers | Done | `DemandContext` |
| Capacity-bound boarding / left-behind passengers | Done | engine limits boardings to free capacity |
| OD / TAP_IN / TAP_IN_OUT emission | Done | fleet uses all three |
| HMAC signing | Done | same canonicalization as Stage 1 API |
| Retry + idempotent event IDs | Done | HTTP transport + UUID event IDs |
| Real-time / accelerated time | Done | simulation clock + `--speed` |
| Pause / resume / jump | Done | simulator + control panel |
| Replay | Done | `events.jsonl` + `sim replay` |
| Duplicate / late / offline burst faults | Done | `FaultConfig`, CLI and engine buffering |
| GPS drift / missed tickets / wrong counts | Done | fault injector |
| Negative / over-capacity / clock skew / invalid signature | Done | fault injector |
| Network drops / breakdown | Done | fault injector |
| Bunching | Done | `detect_bunching()` + control-panel fault configuration |
| Ground truth | Done | `ground_truth.csv` |
| Synthetic history | Done | CSV and optional Parquet |
| CLI | Done | `run`, `history`, `replay`, `fault` |
| Control panel | Done | FastAPI web UI + fleet/event endpoints |
| HTTP transport | Done | `HttpTransport` |
| MQTT transport | Done | `MqttTransport` |
| GTFS import | Done | `load_gtfs_stops_routes()` |

## Verification

The complete repository test suite passes after Stage 2 changes.

The simulator was also executed against a fake transport: a one-second accelerated run produced ETM/GPS/lifecycle traffic and ground-truth rows successfully.

## Intentionally not pulled forward

The Master Build Prompt puts persistent ingestion, validation, occupancy estimation, live occupancy API, SSE/WebSocket stream and freshness logic in Phase 3. Those are therefore not falsely marked as Stage 2 work. fileciteturn0file0L454-L486
