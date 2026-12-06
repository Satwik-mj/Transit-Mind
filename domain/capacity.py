from dataclasses import dataclass
from enum import Enum

class CrowdLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    FULL = "FULL"

LABELS = {
    CrowdLevel.LOW: "Low",
    CrowdLevel.MEDIUM: "Medium",
    CrowdLevel.HIGH: "High",
    CrowdLevel.FULL: "Full",
}

@dataclass(frozen=True)
class CrowdThresholds:
    low_max: float = 0.60
    medium_max: float = 0.85
    high_max: float = 1.00

    def __post_init__(self):
        if not (0 < self.low_max < self.medium_max < self.high_max):
            raise ValueError("thresholds must satisfy 0 < low < medium < high")

def classify_crowd(occupancy: int, capacity: int, thresholds: CrowdThresholds | None = None) -> CrowdLevel:
    """Single configurable crowd-threshold function used by the domain."""
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    if occupancy < 0:
        raise ValueError("occupancy cannot be negative")
    t = thresholds or CrowdThresholds()
    ratio = occupancy / capacity
    if ratio < t.low_max:
        return CrowdLevel.LOW
    if ratio <= t.medium_max:
        return CrowdLevel.MEDIUM
    if ratio < t.high_max:
        return CrowdLevel.HIGH
    return CrowdLevel.FULL

@dataclass(frozen=True)
class Vehicle:
    vehicle_id: str
    vehicle_type: str
    seated_capacity: int
    comfortable_capacity: int
    maximum_capacity: int
    route_id: str = ""

    def __post_init__(self):
        if not (0 < self.seated_capacity <= self.comfortable_capacity <= self.maximum_capacity):
            raise ValueError("require 0 < seated <= comfortable <= maximum")
