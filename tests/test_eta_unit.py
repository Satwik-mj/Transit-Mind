import pytest
from domain.eta import haversine_km, route_distance_km, estimate_eta_minutes

def test_haversine_same_point_is_zero():
    assert haversine_km(12.0, 77.0, 12.0, 77.0) == pytest.approx(0)

def test_haversine_known_distance_is_positive():
    assert haversine_km(0, 0, 0, 1) == pytest.approx(111.2, rel=.01)

def test_route_distance_sums_segments():
    stops = {'A': {'lat':0, 'lon':0}, 'B': {'lat':0, 'lon':1}, 'C': {'lat':0, 'lon':2}}
    assert route_distance_km(stops, ['A','B','C'], 0, 2) == pytest.approx(222.4, rel=.01)

def test_eta_returns_zero_for_target_at_or_behind_current():
    assert estimate_eta_minutes({}, ['A','B'], 1, 1, None, None, 20, 'R1') == 0

def test_eta_positive_for_forward_route():
    stops = {'A': {'lat':0, 'lon':0}, 'B': {'lat':0, 'lon':.1}}
    eta = estimate_eta_minutes(stops, ['A','B'], 0, 1, None, None, 30, 'R1')
    assert eta > 0


def test_live_gps_eta_uses_distance_from_gps_without_double_counting():
    stops = {
        "A": {"lat": 0, "lon": 0},
        "B": {"lat": 0, "lon": 0.1},
    }
    # GPS is halfway between A and B. At 30 km/h, the remaining journey is
    # about 5.56 km, or 11.1 minutes (not the full route plus GPS distance).
    eta = estimate_eta_minutes(stops, ["A", "B"], 0, 1, 0, 0.05, 30, "R1")
    assert eta == pytest.approx(11.1, abs=0.2)
