import pytest
from domain.freshness import FRESH, STALE, UNAVAILABLE, state_for_age, confidence_for_age

@pytest.mark.parametrize('age,expected', [(0,FRESH),(59.9,FRESH),(60,STALE),(300,STALE),(300.1,UNAVAILABLE),(None,UNAVAILABLE)])
def test_age_state_boundaries(age, expected):
    assert state_for_age(age) == expected

def test_confidence_is_capped_for_stale_and_unavailable_data():
    assert confidence_for_age(.9, 100) == .6
    assert confidence_for_age(.9, None) == .25
    assert confidence_for_age(.2, None) == .2
