import pytest
from domain.capacity import Vehicle
from domain.occupancy import OccupancyTracker, InvalidReading, OverCapacity, DuplicateTransaction

@pytest.fixture
def tracker():
    return OccupancyTracker(Vehicle('B1', 'city', 35, 60, 90), occupancy=30)

def test_boarding_and_alighting_update_occupancy(tracker):
    reading = tracker.apply('S1', 1000, 10, 5)
    assert reading.occupancy == 35
    assert tracker.occupancy == 35

def test_negative_counts_rejected_without_mutation(tracker):
    with pytest.raises(InvalidReading): tracker.apply('S1', 1000, -1, 0)
    assert tracker.occupancy == 30

def test_over_capacity_rejected_without_mutation(tracker):
    with pytest.raises(OverCapacity): tracker.apply('S1', 1000, 61, 0)
    assert tracker.occupancy == 30

def test_excess_alightings_are_capped_and_flagged(tracker):
    reading = tracker.apply('S1', 1000, 0, 50)
    assert reading.occupancy == 0
    assert reading.suspicious is True
    assert 'alightings_exceed_onboard' in reading.anomalies

def test_duplicate_transaction_raises(tracker):
    first = tracker.apply('S1', 1000, 2, 0, 'TX-1')
    with pytest.raises(DuplicateTransaction) as exc:
        tracker.apply('S2', 1001, 2, 0, 'TX-1')
    assert exc.value.reading is first
    assert tracker.occupancy == 32

def test_future_timestamp_rejected(tracker):
    with pytest.raises(InvalidReading): tracker.apply('S1', 2000, 1, 0, now=1000)
