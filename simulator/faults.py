from __future__ import annotations
from dataclasses import dataclass
from random import Random

@dataclass
class FaultConfig:
    duplicate_rate: float = 0.0
    late_rate: float = 0.0
    offline_seconds: float = 0.0
    gps_drift_m: float = 0.0
    missed_ticket_rate: float = 0.0
    wrong_count_rate: float = 0.0
    negative_count_rate: float = 0.0
    over_capacity_rate: float = 0.0
    clock_skew_seconds: float = 0.0
    invalid_signature_rate: float = 0.0
    network_drop_rate: float = 0.0
    breakdown_rate: float = 0.0
    bunching_rate: float = 0.0

class FaultInjector:
    def __init__(self, config: FaultConfig | None = None, seed: int = 42):
        self.config = config or FaultConfig()
        self.rng = Random(seed)
        self.offline_until = 0.0

    def hit(self, rate: float) -> bool:
        return rate > 0 and self.rng.random() < rate

    def count(self, boardings: int, alightings: int, capacity: int) -> tuple[int, int]:
        b, a = boardings, alightings
        if self.hit(self.config.missed_ticket_rate):
            b = max(0, b - 1)
        if self.hit(self.config.wrong_count_rate):
            b += self.rng.choice([-2, -1, 1, 2])
        if self.hit(self.config.negative_count_rate):
            b = -abs(b or 1)
        if self.hit(self.config.over_capacity_rate):
            b = capacity + 1
        return b, a
