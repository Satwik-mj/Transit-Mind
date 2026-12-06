from datetime import datetime, timezone
import hashlib, hmac, json
import pytest
from api.schemas import ETMEvent, ETMTicket
from domain.capacity import Vehicle
from domain.occupancy import OccupancyTracker, DuplicateTransaction
from domain.ingestion import (EntityRegistry, IngestState, verify_hmac, validate_time,
                              infer_alightings, apply_etm)

def event(**changes):
    now=datetime.now(timezone.utc)
    data=dict(event_id='EV-1', device_id='ETM-1', vehicle_id='BUS-01', route_id='R1', trip_id='T1',
              stop_id='S01', stop_seq=1, ts=now, ticket_mode='TAP_IN_OUT', boardings=5,
              alightings=2, tickets=[], sent_at=now, signature='DEV')
    data.update(changes)
    return ETMEvent(**data)

def test_demo_registry_accepts_known_route_stop():
    registry=EntityRegistry.demo()
    assert registry.validate_etm(event()) == []

def test_registry_rejects_unknown_vehicle():
    errors=EntityRegistry.demo().validate_etm(event(vehicle_id='UNKNOWN'))
    assert 'unknown_vehicle' in errors

def test_hmac_verification_and_development_mode():
    payload={'event_id':'E1','value':3}
    secret='test-secret'
    raw=json.dumps(payload, sort_keys=True, default=str).encode()
    signature=hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    assert verify_hmac(payload, signature, secret)
    assert not verify_hmac(payload, 'bad', secret)
    assert verify_hmac(payload, 'DEV', None, development=True)

def test_validate_time_requires_timezone():
    assert validate_time(datetime(2026,1,1)) == ['timestamp_missing_timezone']

def test_infer_direct_alightings():
    tracker=OccupancyTracker(Vehicle('BUS-01','city',20,30,40), occupancy=10)
    result=infer_alightings(event(), tracker)
    assert result == (2, 'DIRECT', 1.0)

def test_infer_od_alightings():
    tracker=OccupancyTracker(Vehicle('BUS-01','city',20,30,40), occupancy=10)
    od_event=event(ticket_mode='OD', alightings=None,
                   tickets=[ETMTicket(ticket_hash='h1',to_stop_id='S01',fare_type='FULL',passengers=3)])
    assert infer_alightings(od_event, tracker) == (3, 'OD_DESTINATION', .95)

def test_apply_etm_updates_state(monkeypatch):
    import domain.ingestion as ingestion
    monkeypatch.setattr(ingestion, 'validate_time', lambda *args, **kwargs: [])
    state=IngestState(EntityRegistry.demo())
    reading=apply_etm(state, event(), now=datetime.now(timezone.utc).timestamp())
    assert reading.occupancy == 5
    assert reading.suspicious is True
    assert reading.alighting_source == 'DIRECT'
    assert 'EV-1' in state.accepted_event_ids
    assert len(state.readings)==1

def test_apply_etm_rejects_out_of_order_sequence(monkeypatch):
    import domain.ingestion as ingestion
    monkeypatch.setattr(ingestion, 'validate_time', lambda *args, **kwargs: [])
    state=IngestState(EntityRegistry.demo())
    apply_etm(state, event(), now=datetime.now(timezone.utc).timestamp())
    with pytest.raises(ValueError, match='stop_seq_out_of_order'):
        apply_etm(state, event(event_id='EV-2', stop_id='S02', stop_seq=0), now=datetime.now(timezone.utc).timestamp())


def od_event(event_id, stop_id, seq, boardings, tickets):
    now = datetime.now(timezone.utc)
    return event(
        event_id=event_id,
        stop_id=stop_id,
        stop_seq=seq,
        ticket_mode="OD",
        boardings=boardings,
        alightings=None,
        tickets=tickets,
        ts=now,
        sent_at=now,
    )


def ticket(ticket_hash, origin, destination, passengers=1):
    return ETMTicket(
        ticket_hash=ticket_hash,
        from_stop_id=origin,
        to_stop_id=destination,
        fare_type="FULL",
        passengers=passengers,
    )


def test_od_ledger_alights_passengers_only_at_ticket_destination(monkeypatch):
    import domain.ingestion as ingestion
    monkeypatch.setattr(ingestion, "validate_time", lambda *args, **kwargs: [])
    state = IngestState(EntityRegistry.demo())

    first = od_event("OD-1", "S01", 1, 3, [ticket("t1", "S01", "S03", 2), ticket("t2", "S01", "S04", 1)])
    r1 = apply_etm(state, first, now=datetime.now(timezone.utc).timestamp())
    assert r1.occupancy == 3
    assert r1.alightings == 0

    second = od_event("OD-2", "S02", 2, 2, [ticket("t3", "S02", "S04", 2)])
    r2 = apply_etm(state, second, now=datetime.now(timezone.utc).timestamp())
    assert r2.occupancy == 5
    assert r2.alightings == 0

    third = od_event("OD-3", "S03", 3, 1, [ticket("t4", "S03", "S05", 1)])
    r3 = apply_etm(state, third, now=datetime.now(timezone.utc).timestamp())
    assert r3.alightings == 2
    assert r3.occupancy == 4
    assert r3.alighting_source == "OD_DESTINATION_LEDGER"
    assert sum(p.passengers for p in state.od_ledger[("BUS-01", "T1")]) == 4
    assert state.latest_etm["BUS-01"].stop_id == "S03"


def test_od_ticket_must_match_event_origin_and_future_route_stop(monkeypatch):
    import domain.ingestion as ingestion
    monkeypatch.setattr(ingestion, "validate_time", lambda *args, **kwargs: [])
    state = IngestState(EntityRegistry.demo())
    bad = od_event("OD-BAD", "S01", 1, 1, [ticket("tb", "S02", "S03", 1)])
    with pytest.raises(ValueError, match="ticket_origin_mismatch"):
        apply_etm(state, bad, now=datetime.now(timezone.utc).timestamp())


def test_od_ticket_passenger_total_must_match_boardings(monkeypatch):
    import domain.ingestion as ingestion
    monkeypatch.setattr(ingestion, "validate_time", lambda *args, **kwargs: [])
    state = IngestState(EntityRegistry.demo())
    bad = od_event("OD-BAD-COUNT", "S01", 1, 2, [ticket("tb", "S01", "S03", 1)])
    with pytest.raises(ValueError, match="ticket_passenger_total_mismatch"):
        apply_etm(state, bad, now=datetime.now(timezone.utc).timestamp())


def test_return_direction_ticket_destination_is_validated_in_reverse_order():
    from domain.od_ledger import validate_ticket_journeys
    from types import SimpleNamespace

    ticket = SimpleNamespace(
        ticket_hash="return-ticket", from_stop_id="S08", to_stop_id="S03", passengers=1
    )
    assert validate_ticket_journeys(
        event_stop_id="S08", tickets=[ticket],
        route_stops=[f"S{i:02d}" for i in range(1, 9)],
        boardings=1, direction=-1,
    ) == []


def test_forward_direction_rejects_destination_behind_origin():
    from domain.od_ledger import validate_ticket_journeys
    from types import SimpleNamespace

    ticket = SimpleNamespace(
        ticket_hash="forward-ticket", from_stop_id="S08", to_stop_id="S03", passengers=1
    )
    errors = validate_ticket_journeys(
        event_stop_id="S08", tickets=[ticket],
        route_stops=[f"S{i:02d}" for i in range(1, 9)],
        boardings=1, direction=1,
    )
    assert "destination_not_ahead_of_origin" in errors
