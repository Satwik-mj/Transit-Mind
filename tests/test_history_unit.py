from datetime import date, datetime
from pathlib import Path
from domain.history import HistoryRow, HistoryStore

def make_row(day, hour, stop, occupancy, delay=60):
    return HistoryRow(day, hour, 'weekday', 'R1', stop, 'clear', 0, occupancy, 90, delay, 10, 11)

def test_profile_mean_std_and_sample_count():
    when = datetime(2026, 11, 16, 10)
    store = HistoryStore([make_row(date(2026,11,2),10,'S1',20), make_row(date(2026,11,3),10,'S1',40)])
    assert store.occupancy_mean('R1','S1',when) == 30
    assert store.occupancy_std('R1','S1',when) > 0
    assert store.sample_count('R1','S1',when) == 2

def test_fallback_mean_across_hours():
    when = datetime(2026, 11, 16, 10)
    store = HistoryStore([make_row(date(2026,11,2),8,'S1',20), make_row(date(2026,11,3),12,'S1',40)])
    assert store.occupancy_mean('R1','S1',when) == 30

def test_delay_mean_fallback():
    when = datetime(2026, 11, 16, 10)
    store = HistoryStore([make_row(date(2026,11,2),8,'S1',20,30), make_row(date(2026,11,3),12,'S2',40,90)])
    assert store.delay_mean('R1',when) == 60

def test_empty_store_has_no_occupancy_profile():
    store = HistoryStore([])
    assert store.occupancy_mean('R1','S1',datetime(2026,11,16,10)) is None
    assert store.delay_mean('R1',datetime(2026,11,16,10)) == 0

def test_load_history_csv(tmp_path: Path):
    path=tmp_path/'history.csv'
    path.write_text("date,hour,day_type,route_id,stop_id,occupancy,capacity,delay_seconds\n2026-11-02,10,weekday,R1,S1,25,90,30\n", encoding='utf-8')
    store=HistoryStore.from_csv(path)
    assert len(store.rows)==1 and store.rows[0].occupancy==25
