from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
from statistics import mean
from typing import Iterable

from .capacity import classify_crowd
from .history import HistoryRow, HistoryStore


@dataclass(frozen=True)
class EvaluationReport:
    train_rows: int
    test_rows: int
    occupancy_mae: float
    crowd_within_one_level_pct: float
    eta_mae_minutes: float
    baseline: str = "historical stop x hour x day_type mean"

    def to_dict(self) -> dict:
        return asdict(self)


def _level_num(level: str) -> int:
    return {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "FULL": 3}[level]


def evaluate_history(rows: Iterable[HistoryRow], thresholds=None, test_fraction: float = 0.20) -> EvaluationReport:
    rows = sorted(list(rows), key=lambda r: (r.date, r.hour, r.route_id, r.stop_id))
    if len(rows) < 10:
        raise ValueError("at least 10 history rows are required for evaluation")
    cut = max(1, min(len(rows) - 1, int(len(rows) * (1 - test_fraction))))
    train, test = rows[:cut], rows[cut:]
    store = HistoryStore(train)
    occupancy_errors: list[float] = []
    within_one: list[bool] = []
    eta_errors: list[float] = []
    for row in test:
        when = datetime.combine(row.date, datetime.min.time()).replace(hour=row.hour)
        pred = store.occupancy_mean(row.route_id, row.stop_id, when)
        if pred is not None:
            occupancy_errors.append(abs(pred - row.occupancy))
            actual_level = _level_num(classify_crowd(int(round(row.occupancy)), row.capacity, thresholds).value)
            predicted_level = _level_num(classify_crowd(int(round(pred)), row.capacity, thresholds).value)
            within_one.append(abs(actual_level - predicted_level) <= 1)
        delay = store.delay_mean(row.route_id, when)
        predicted_eta = row.scheduled_travel_min + delay / 60.0
        eta_errors.append(abs(predicted_eta - row.actual_travel_min))
    return EvaluationReport(
        train_rows=len(train),
        test_rows=len(test),
        occupancy_mae=round(mean(occupancy_errors), 3) if occupancy_errors else 0.0,
        crowd_within_one_level_pct=round(mean(within_one) * 100, 2) if within_one else 0.0,
        eta_mae_minutes=round(mean(eta_errors), 3) if eta_errors else 0.0,
    )
