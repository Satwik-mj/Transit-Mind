from datetime import datetime, timezone
from pathlib import Path

from domain.history import HistoryStore
from domain.forecast import HistoricalBaselineForecaster
from domain.evaluation import evaluate_history
from domain.eta import estimate_eta_minutes
from domain.capacity import Vehicle
from simulator.history import generate_history
from simulator.network import built_in_demo


def test_stage4_history_forecast_and_evaluation(tmp_path):
    path = tmp_path / "history.csv"
    count = generate_history(14, str(path), seed=7)
    assert count > 1000
    store = HistoryStore.from_csv(path)
    scenario = built_in_demo()
    vehicle = Vehicle("BUS-01", "city-standard", 20, 30, 40)
    result = HistoricalBaselineForecaster(store).predict(
        vehicle, 10, scenario.routes["R1"].stop_ids, 0,
        datetime.now(timezone.utc), 5
    )
    assert 1 <= len(result.predictions) <= 5
    assert all(0 <= p.occupancy <= 40 for p in result.predictions)
    report = evaluate_history(store.rows)
    assert report.test_rows > 0
    assert report.occupancy_mae >= 0
    assert 0 <= report.crowd_within_one_level_pct <= 100
    assert report.eta_mae_minutes >= 0


def test_stage4_eta_is_positive():
    scenario = built_in_demo()
    route = scenario.routes["R1"].stop_ids
    eta = estimate_eta_minutes(scenario.stops, route, 0, 3, None, None, 24, "R1")
    assert eta > 0


def test_stage4_api_forecast_and_eta():
    from datetime import datetime, timezone
    from fastapi.testclient import TestClient
    from api.app import app, STATE, HISTORY
    from adapters.config import settings
    from domain.history import HistoryStore

    settings.environment, settings.api_key = "development", None
    history_path = Path("simulator/data/history.csv")
    assert history_path.exists()
    import api.app as app_module
    app_module.HISTORY = HistoryStore.from_csv(history_path)
    STATE.accepted_event_ids.clear(); STATE.rejected.clear(); STATE.trackers.clear(); STATE.readings.clear()
    STATE.last_stop_seq.clear(); STATE.last_event_ts.clear(); STATE.gps.clear()
    now = datetime.now(timezone.utc).isoformat()
    payload = {"event_id":"stage4-api-1","device_id":"ETM-1","vehicle_id":"BUS-01","route_id":"R1","trip_id":"T1",
               "stop_id":"S01","stop_seq":1,"ts":now,"ticket_mode":"TAP_IN_OUT","boardings":5,
               "alightings":0,"tickets":[],"sent_at":now,"signature":"DEV"}
    with TestClient(app) as client:
        assert client.post("/v1/ingest/etm-events", json=payload).status_code == 200
        forecast = client.get("/v1/buses/BUS-01/forecast?stop_id=S04&horizon=3")
        assert forecast.status_code == 200
        assert len(forecast.json()["predictions"]) == 3
        assert forecast.json()["predictions"][0]["crowdSource"] == "HISTORICAL"
        eta = client.get("/v1/buses/BUS-01/eta?stop_id=S04")
        assert eta.status_code == 200
        assert eta.json()["etaMin"] > 0
