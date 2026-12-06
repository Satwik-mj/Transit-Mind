from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
import math
import random
from .models import Route, Stop, Vehicle

@dataclass(frozen=True)
class DemandContext:
    weather: str = "clear"
    festival: bool = False
    exam_day: bool = False
    special_event: bool = False

class DemandModel:
    """Deterministic stochastic passenger generator for repeatable simulator runs."""
    def __init__(self, seed: int = 42):
        self.rng = random.Random(seed)

    def rate(self, when: datetime, stop: Stop, context: DemandContext) -> float:
        hour = when.hour + when.minute / 60
        if 7 <= hour < 10 or 17 <= hour < 20:
            base = 7.0
        elif 10 <= hour < 17:
            base = 3.5
        else:
            base = 1.5
        if stop.seq % 5 == 0:
            base *= 1.25
        if context.weather in {"rain", "storm"}:
            base *= 1.35
        if context.festival:
            base *= 1.25
        if context.exam_day:
            base *= 1.20
        if context.special_event:
            base *= 1.40
        return base

    def poisson(self, lam: float) -> int:
        # Knuth algorithm; adequate for small demo rates.
        if lam <= 0:
            return 0
        limit = math.exp(-lam)
        k, p = 0, 1.0
        while p > limit:
            k += 1
            p *= self.rng.random()
        return k - 1

    def destinations(self, route: Route, current_index: int, count: int) -> list[int]:
        future = list(range(current_index + 1, len(route.stop_ids)))
        if not future:
            return []
        weights = [1.0 / (i - current_index) for i in future]
        chosen = []
        for _ in range(count):
            x = self.rng.random() * sum(weights)
            acc = 0.0
            for idx, weight in zip(future, weights):
                acc += weight
                if x <= acc:
                    chosen.append(idx)
                    break
        return chosen
