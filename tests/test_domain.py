from domain.capacity import CrowdThresholds, CrowdLevel, classify_crowd, Vehicle
from domain.occupancy import OccupancyTracker, InvalidReading, OverCapacity
from domain.recommendation import BusOption, recommend

def test_plan_thresholds_are_configurable():
    assert classify_crowd(59, 100) == CrowdLevel.LOW
    assert classify_crowd(60, 100) == CrowdLevel.MEDIUM
    assert classify_crowd(85, 100) == CrowdLevel.MEDIUM
    assert classify_crowd(86, 100) == CrowdLevel.HIGH
    assert classify_crowd(100, 100) == CrowdLevel.FULL
    custom = CrowdThresholds(.50, .75, .95)
    assert classify_crowd(50, 100, custom) == CrowdLevel.MEDIUM

def test_occupancy_formula_and_validation():
    t = OccupancyTracker(Vehicle("B1", "std", 35, 60, 90), occupancy=50)
    assert t.apply("S1", 1, 10, 5).occupancy == 55
    try:
        t.apply("S2", 2, -1, 0)
        assert False
    except InvalidReading:
        pass

def test_over_capacity_does_not_mutate():
    t = OccupancyTracker(Vehicle("B1", "std", 35, 60, 90), occupancy=50)
    try:
        t.apply("S2", 2, 60, 0)
        assert False
    except OverCapacity:
        pass
    assert t.occupancy == 50

def test_recommendation_waits_for_less_crowded_bus():
    v = Vehicle("x", "x", 40, 70, 100)
    opts = [BusOption("A", 2, 90, 100, classify_crowd(90, 100), .9),
            BusOption("B", 8, 50, 100, classify_crowd(50, 100), .9)]
    assert recommend(opts).chosen_bus == "B"
