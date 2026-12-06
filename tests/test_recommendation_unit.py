import pytest
from domain.capacity import CrowdLevel
from domain.recommendation import BusOption, recommend, cost

def bus(bus_id, eta, predicted, level, confidence=.9, fresh=True):
    return BusOption(bus_id, eta, predicted, 100, level, confidence, fresh)

def test_no_buses_rejected():
    with pytest.raises(ValueError): recommend([])

def test_single_bus_board_now():
    result = recommend([bus('A', 3, 30, CrowdLevel.LOW)])
    assert result.action == 'BOARD_NOW' and result.chosen_bus == 'A'

def test_unreliable_predictions_return_uncertain():
    result = recommend([bus('A', 2, 40, CrowdLevel.MEDIUM, .2), bus('B', 5, 30, CrowdLevel.LOW, .3)])
    assert result.action == 'UNCERTAIN'
    assert result.chosen_bus == 'A'

def test_preference_can_choose_less_crowded_bus():
    result = recommend([bus('A', 2, 95, CrowdLevel.FULL), bus('B', 8, 35, CrowdLevel.LOW)])
    assert result.action == 'WAIT_FOR_NEXT'
    assert result.chosen_bus == 'B'
    assert result.extra_wait_min == 6

def test_stale_data_increases_effective_crowd_cost():
    fresh = bus('A', 5, 80, CrowdLevel.HIGH, .9, True)
    stale = bus('A', 5, 80, CrowdLevel.HIGH, .9, False)
    assert cost(stale, 'BALANCED') < cost(fresh, 'BALANCED')  # lower confidence pulls crowd estimate toward neutral 60%
