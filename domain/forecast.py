from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Mapping, Sequence

from .capacity import CrowdThresholds, Vehicle, classify_crowd
from .history import HistoryStore
from .prediction import Prediction


@dataclass(frozen=True)
class ForecastResult:
    predictions: list[Prediction]
    method: str = "HISTORICAL_BASELINE"


class HistoricalBaselineForecaster:
    """Phase-4 baseline: historical occupancy by route/stop/hour/day type.

    The current live load is blended with the historical stop profile so the baseline
    remains responsive while still using historical seasonality.
    """

    def __init__(self, history: HistoryStore, blend_live: float = 0.30):
        if not 0 <= blend_live <= 1:
            raise ValueError("blend_live must be between 0 and 1")
        self.history = history
        self.blend_live = blend_live

    def predict(
        self,
        vehicle: Vehicle,
        current_occupancy: int,
        route_stops: Sequence[str],
        current_stop_index: int,
        when: datetime | None = None,
        horizon: int = 5,
        thresholds: CrowdThresholds | None = None,
        destination_counts: Mapping[str, int] | None = None,
    ) -> ForecastResult:
        when = when or datetime.now(timezone.utc)
        out: list[Prediction] = []
        route_id = getattr(vehicle, "route_id", "")
        horizon = max(1, min(horizon, 5))
        current_profile = self.history.occupancy_mean(route_id, route_stops[current_stop_index], when)
        known_alightings_before_target = 0
        for ahead in range(1, horizon + 1):
            target_idx = current_stop_index + ahead
            if target_idx >= len(route_stops):
                break
            stop_id = route_stops[target_idx]
            historical = self.history.occupancy_mean(route_id, stop_id, when)
            samples = self.history.sample_count(route_id, stop_id, when)
            if destination_counts is not None:
                # Passengers already onboard have known destinations. Remove them
                # exactly when the forecast crosses their ticketed destination.
                known_alightings_before_target += max(0, int(destination_counts.get(stop_id, 0)))
                known_survivors = max(0, current_occupancy - known_alightings_before_target)
                if historical is None or current_profile is None:
                    # No usable profile: show the known ticket-ledger survivors,
                    # and let low confidence communicate the missing demand signal.
                    expected_new_net_demand = 0.0
                    samples = 0
                else:
                    # Historical stop-to-stop growth estimates additional net
                    # demand from passengers who board after the current stop.
                    # It is not represented as observed tickets or exact truth.
                    expected_new_net_demand = max(0.0, historical - current_profile)
                predicted = known_survivors + expected_new_net_demand
            elif historical is None:
                # No profile: retain current occupancy rather than fabricate a number.
                predicted = float(current_occupancy)
                samples = 0
            else:
                if current_profile is None:
                    predicted = historical
                else:
                    # Preserve the observed bus's relative load compared with its
                    # historical state at the current stop.
                    relative_offset = current_occupancy - current_profile
                    predicted = (1 - self.blend_live) * historical + self.blend_live * (historical + relative_offset)
            predicted_i = max(0, min(vehicle.maximum_capacity, int(round(predicted))))
            pct = predicted_i / vehicle.maximum_capacity * 100
            confidence = 0.55 + min(0.35, samples / 1000.0)
            if samples < 10:
                confidence -= 0.15
            if destination_counts is not None and samples == 0:
                confidence = min(confidence, 0.40)
            std = self.history.occupancy_std(route_id, stop_id, when)
            if std > vehicle.maximum_capacity * 0.20:
                confidence -= 0.05
            confidence = max(0.20, min(0.95, confidence))
            out.append(
                Prediction(
                    stops_ahead=ahead,
                    occupancy=predicted_i,
                    crowd_level=classify_crowd(predicted_i, vehicle.maximum_capacity, thresholds),
                    confidence=round(confidence, 2),
                    source="HISTORICAL",
                )
            )
        return ForecastResult(out)


def prediction_validity(seconds: int = 60) -> tuple[datetime, datetime]:
    now = datetime.now(timezone.utc)
    return now, now + timedelta(seconds=seconds)
