from dataclasses import dataclass
from typing import Optional
from .capacity import Vehicle, CrowdLevel, CrowdThresholds, classify_crowd

@dataclass(frozen=True)
class Context:
    ticketing_age_s: Optional[float] = 0
    gps_age_s: Optional[float] = 0
    history_samples: int = 0
    inferred_alighting: bool = False

@dataclass(frozen=True)
class Prediction:
    stops_ahead: int
    occupancy: int
    crowd_level: CrowdLevel
    confidence: float
    source: str

class BaselinePredictor:
    def predict(self, vehicle: Vehicle, current: int, net_profile: list[float],
                ctx: Context, horizon: int = 5, thresholds: CrowdThresholds | None = None) -> list[Prediction]:
        penalty = 0.0
        if ctx.ticketing_age_s is None or ctx.ticketing_age_s >= 60: penalty += 0.05
        if ctx.gps_age_s is None or ctx.gps_age_s > 120: penalty += 0.08
        if ctx.history_samples < 20: penalty += 0.15
        if ctx.inferred_alighting: penalty += 0.05
        source = "LIVE" if ctx.ticketing_age_s is not None and ctx.ticketing_age_s < 60 else "ESTIMATED"
        if ctx.ticketing_age_s is not None and ctx.ticketing_age_s >= 60: source = "STALE"
        out, occ = [], float(current)
        for k in range(1, horizon + 1):
            delta = net_profile[k - 1] if k - 1 < len(net_profile) else 0.0
            occ = max(0.0, occ + delta)
            n = min(vehicle.maximum_capacity, int(round(occ)))
            conf = max(0.05, min(0.99, 0.93 - penalty - 0.03 * k))
            out.append(Prediction(k, n, classify_crowd(n, vehicle.maximum_capacity, thresholds), round(conf, 2), source))
        return out
