from datetime import date
import pytest
from domain.evaluation import evaluate_history
from domain.history import HistoryRow

def make_rows(count=20):
    rows=[]
    for i in range(count):
        rows.append(HistoryRow(date(2026, 11, 2+i//7), 10, 'weekday', 'R1', f'S{i%2}', 'clear', 0,
                               20+i, 100, 60, 10, 12))
    return rows

def test_evaluate_history_returns_report_and_metrics():
    report = evaluate_history(make_rows())
    assert report.train_rows + report.test_rows == 20
    assert report.test_rows > 0
    assert report.occupancy_mae >= 0
    assert 0 <= report.crowd_within_one_level_pct <= 100
    assert report.eta_mae_minutes >= 0
    assert report.to_dict()['baseline'] == 'historical stop x hour x day_type mean'

def test_evaluation_requires_ten_rows():
    with pytest.raises(ValueError, match='at least 10'):
        evaluate_history(make_rows(9))
