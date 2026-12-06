from datetime import datetime, timezone
from types import SimpleNamespace
from domain.capacity import Vehicle
from domain.forecast import HistoricalBaselineForecaster, prediction_validity
from domain.history import HistoryRow, HistoryStore

def row(day, stop, occupancy):
    return HistoryRow(day, 10, 'weekday', 'R1', stop, 'clear', 0, occupancy, 90, 0, 10, 10)

def test_historical_forecast_uses_history_and_clamps_capacity():
    today = datetime(2026, 11, 16, 10, tzinfo=timezone.utc)
    rows = [row(today.date(), 'S1', 30), row(today.date(), 'S2', 50)]
    history = HistoryStore(rows)
    vehicle = SimpleNamespace(route_id='R1', maximum_capacity=90)
    result = HistoricalBaselineForecaster(history, blend_live=0).predict(vehicle, 30, ['S1','S2'], 0, today, 1)
    assert len(result.predictions) == 1
    assert result.predictions[0].occupancy == 50
    assert result.method == 'HISTORICAL_BASELINE'

def test_forecast_without_profile_retains_current_occupancy():
    today = datetime(2026, 11, 16, 10, tzinfo=timezone.utc)
    history = HistoryStore([])
    vehicle = SimpleNamespace(route_id='R1', maximum_capacity=90)
    result = HistoricalBaselineForecaster(history).predict(vehicle, 25, ['S1','S2'], 0, today, 1)
    assert result.predictions[0].occupancy == 25

def test_forecast_stops_at_route_end_and_caps_horizon():
    today = datetime(2026, 11, 16, 10, tzinfo=timezone.utc)
    vehicle = SimpleNamespace(route_id='R1', maximum_capacity=90)
    result = HistoricalBaselineForecaster(HistoryStore([])).predict(vehicle, 20, ['S1','S2'], 0, today, 20)
    assert len(result.predictions) == 1

def test_blend_live_out_of_range_rejected():
    import pytest
    with pytest.raises(ValueError): HistoricalBaselineForecaster(HistoryStore([]), 1.1)

def test_prediction_validity_window():
    start, end = prediction_validity(90)
    assert (end-start).total_seconds() == 90
