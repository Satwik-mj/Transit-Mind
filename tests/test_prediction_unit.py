from domain.capacity import Vehicle, CrowdLevel
from domain.prediction import BaselinePredictor, Context

def test_prediction_applies_net_profile():
    vehicle = Vehicle('B1', 'city', 35, 60, 90)
    result = BaselinePredictor().predict(vehicle, 40, [5, 10, -5], Context(history_samples=50), horizon=3)
    assert [p.occupancy for p in result] == [45, 55, 50]
    assert [p.stops_ahead for p in result] == [1, 2, 3]

def test_prediction_caps_at_vehicle_capacity():
    vehicle = Vehicle('B1', 'city', 35, 60, 90)
    result = BaselinePredictor().predict(vehicle, 85, [20], Context(), horizon=1)
    assert result[0].occupancy == 90
    assert result[0].crowd_level == CrowdLevel.FULL

def test_prediction_floors_occupancy_at_zero():
    vehicle = Vehicle('B1', 'city', 35, 60, 90)
    result = BaselinePredictor().predict(vehicle, 3, [-10], Context(), horizon=1)
    assert result[0].occupancy == 0

def test_missing_profile_steps_default_to_zero_change():
    vehicle = Vehicle('B1', 'city', 35, 60, 90)
    result = BaselinePredictor().predict(vehicle, 20, [2], Context(), horizon=3)
    assert [p.occupancy for p in result] == [22, 22, 22]
