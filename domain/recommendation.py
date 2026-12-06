from dataclasses import dataclass
from .capacity import CrowdLevel, LABELS

PREF_WEIGHT = {"MAX_COMFORT": 0.8, "BALANCED": 0.5, "FASTEST": 0.2}
SEVERE_PENALTY = {CrowdLevel.HIGH: 10, CrowdLevel.FULL: 20}
MIN_GAIN_MIN = 2.0

@dataclass(frozen=True)
class BusOption:
    bus_id: str
    eta_min: float
    predicted: int
    capacity: int
    crowd_level: CrowdLevel
    confidence: float
    data_fresh: bool = True

@dataclass(frozen=True)
class Recommendation:
    action: str
    chosen_bus: str
    reason: str
    extra_wait_min: float = 0.0

def cost(bus: BusOption, pref: str) -> float:
    pressure = bus.predicted / bus.capacity * 100
    c = bus.confidence if bus.data_fresh else bus.confidence * 0.7
    effective = c * pressure + (1 - c) * 60
    return bus.eta_min + PREF_WEIGHT[pref] * effective + SEVERE_PENALTY.get(bus.crowd_level, 0)

def recommend(buses: list[BusOption], pref: str = "BALANCED") -> Recommendation:
    if not buses:
        raise ValueError("no buses")
    buses = sorted(buses, key=lambda b: b.eta_min)
    first = buses[0]
    if all(b.confidence < 0.4 for b in buses):
        return Recommendation("UNCERTAIN", first.bus_id,
                              "Crowd predictions are unreliable right now; board the earliest bus if you are in a hurry.")
    if len(buses) == 1:
        return Recommendation("BOARD_NOW", first.bus_id,
                              f"Bus {first.bus_id} is the only bus approaching ({first.eta_min:.0f} min, "
                              f"{LABELS[first.crowd_level].lower()}, {first.predicted}/{first.capacity}); no alternative is available yet.")
    best = min(buses, key=lambda b: cost(b, pref))
    gain = cost(first, pref) - cost(best, pref)
    if best.bus_id == first.bus_id or gain < MIN_GAIN_MIN:
        return Recommendation("BOARD_NOW", first.bus_id,
                              f"Bus {first.bus_id} arrives in {first.eta_min:.0f} min and is {LABELS[first.crowd_level].lower()}; waiting would not help much.")
    extra = best.eta_min - first.eta_min
    return Recommendation("WAIT_FOR_NEXT", best.bus_id,
        f"Bus {best.bus_id} is expected to be less crowded ({LABELS[best.crowd_level].lower()}, "
        f"{best.predicted}/{best.capacity}) vs Bus {first.bus_id} ({LABELS[first.crowd_level].lower()}, "
        f"{first.predicted}/{first.capacity}), adding about {extra:.0f} min to your journey.", extra)
