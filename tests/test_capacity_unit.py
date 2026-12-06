import pytest
from domain.capacity import CrowdLevel, CrowdThresholds, Vehicle, classify_crowd

def test_default_crowd_boundaries():
    assert classify_crowd(59, 100) == CrowdLevel.LOW
    assert classify_crowd(60, 100) == CrowdLevel.MEDIUM
    assert classify_crowd(85, 100) == CrowdLevel.MEDIUM
    assert classify_crowd(86, 100) == CrowdLevel.HIGH
    assert classify_crowd(100, 100) == CrowdLevel.FULL
    assert classify_crowd(110, 100) == CrowdLevel.FULL

@pytest.mark.parametrize('occupancy,capacity', [(0, 0), (1, -1)])
def test_invalid_capacity(occupancy, capacity):
    with pytest.raises(ValueError): classify_crowd(occupancy, capacity)

def test_negative_occupancy_rejected():
    with pytest.raises(ValueError): classify_crowd(-1, 100)

def test_custom_thresholds():
    thresholds = CrowdThresholds(.50, .75, .95)
    assert classify_crowd(50, 100, thresholds) == CrowdLevel.MEDIUM

def test_invalid_threshold_order_rejected():
    with pytest.raises(ValueError): CrowdThresholds(.8, .7, 1.0)

def test_vehicle_capacity_invariant():
    with pytest.raises(ValueError): Vehicle('B1', 'city', 40, 30, 50)
