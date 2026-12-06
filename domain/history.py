from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from typing import Iterable


@dataclass(frozen=True)
class HistoryRow:
    date: date
    hour: int
    day_type: str
    route_id: str
    stop_id: str
    weather: str
    festival: int
    occupancy: float
    capacity: int
    delay_seconds: float
    scheduled_travel_min: float
    actual_travel_min: float


class HistoryStore:
    """Small, dependency-light historical profile store used by the Stage 4 baseline."""

    def __init__(self, rows: Iterable[HistoryRow]):
        self.rows = list(rows)
        self._profile: dict[tuple[str, str, int, str], list[HistoryRow]] = {}
        self._route_delay: dict[tuple[str, int, str], list[float]] = {}
        for row in self.rows:
            self._profile.setdefault((row.route_id, row.stop_id, row.hour, row.day_type), []).append(row)
            self._route_delay.setdefault((row.route_id, row.hour, row.day_type), []).append(row.delay_seconds)

    @classmethod
    def from_csv(cls, path: str | Path) -> "HistoryStore":
        rows: list[HistoryRow] = []
        with open(path, newline="", encoding="utf-8") as fh:
            for raw in csv.DictReader(fh):
                rows.append(
                    HistoryRow(
                        date=datetime.strptime(raw["date"], "%Y-%m-%d").date(),
                        hour=int(raw["hour"]),
                        day_type=raw["day_type"],
                        route_id=raw["route_id"],
                        stop_id=raw["stop_id"],
                        weather=raw.get("weather", "clear"),
                        festival=int(raw.get("festival", 0)),
                        occupancy=float(raw["occupancy"]),
                        capacity=int(raw["capacity"]),
                        delay_seconds=float(raw.get("delay_seconds", 0)),
                        scheduled_travel_min=float(raw.get("scheduled_travel_min", 2.5)),
                        actual_travel_min=float(raw.get("actual_travel_min", 2.5)),
                    )
                )
        return cls(rows)

    def samples(self, route_id: str, stop_id: str, when: datetime) -> list[HistoryRow]:
        day_type = "weekend" if when.weekday() >= 5 else "weekday"
        return self._profile.get((route_id, stop_id, when.hour, day_type), [])

    def occupancy_mean(self, route_id: str, stop_id: str, when: datetime) -> float | None:
        rows = self.samples(route_id, stop_id, when)
        if not rows:
            # Graceful fallback: same route/stop across all hours and day types.
            candidates = [r for r in self.rows if r.route_id == route_id and r.stop_id == stop_id]
            return mean(r.occupancy for r in candidates) if candidates else None
        return mean(r.occupancy for r in rows)

    def occupancy_std(self, route_id: str, stop_id: str, when: datetime) -> float:
        rows = self.samples(route_id, stop_id, when)
        values = [r.occupancy for r in rows]
        if len(values) < 2:
            return 0.0
        m = mean(values)
        return (sum((x - m) ** 2 for x in values) / (len(values) - 1)) ** 0.5

    def delay_mean(self, route_id: str, when: datetime) -> float:
        day_type = "weekend" if when.weekday() >= 5 else "weekday"
        values = self._route_delay.get((route_id, when.hour, day_type), [])
        if values:
            return mean(values)
        values = [r.delay_seconds for r in self.rows if r.route_id == route_id]
        return mean(values) if values else 0.0

    def sample_count(self, route_id: str, stop_id: str, when: datetime) -> int:
        return len(self.samples(route_id, stop_id, when))
