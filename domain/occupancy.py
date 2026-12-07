import math
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional
from .capacity import Vehicle

class InvalidReading(ValueError):
    pass

class OverCapacity(InvalidReading):
    pass

class DuplicateTransaction(InvalidReading):
    def __init__(self, reading: "OccupancyReading"):
        super().__init__("duplicate transaction")
        self.reading = reading

@dataclass
class OccupancyReading:
    vehicle_id: str
    stop_id: str
    timestamp: float
    boardings: int
    alightings: int
    occupancy: int
    alighting_source: str = "TICKETING"
    alighting_confidence: float = 1.0
    suspicious: bool = False
    anomalies: list[str] = field(default_factory=list)
    duplicate: bool = False

@dataclass
class OccupancyTracker:
    vehicle: Vehicle
    max_jump: int = 40
    occupancy: int = 0
    allow_over_capacity: bool = False
    seen_transactions: "OrderedDict[str, OccupancyReading]" = field(default_factory=OrderedDict)
    max_seen: int = 5000

    def apply(self, stop_id: str, timestamp: float, boardings: int,
              alightings: Optional[int] = None, transaction_id: Optional[str] = None,
              now: Optional[float] = None) -> OccupancyReading:
        if transaction_id is not None and transaction_id in self.seen_transactions:
            raise DuplicateTransaction(self.seen_transactions[transaction_id])
        if not math.isfinite(timestamp):
            raise InvalidReading("timestamp is not a finite number")
        if boardings < 0 or (alightings is not None and alightings < 0):
            raise InvalidReading("negative count")
        if now is not None:
            if timestamp > now + 60:
                raise InvalidReading("timestamp in the future")
            if timestamp < now - 6 * 3600:
                raise InvalidReading("timestamp too old")
        anomalies: list[str] = []
        source = "TICKETING" if alightings is not None else "ESTIMATED"
        confidence = 1.0 if alightings is not None else 0.5
        alight = alightings if alightings is not None else 0
        if alight > self.occupancy:
            anomalies.append("alightings_exceed_onboard")
            alight = self.occupancy
            confidence = min(confidence, 0.5)
        new_occ = self.occupancy + boardings - alight
        if new_occ > self.vehicle.maximum_capacity:
            if not self.allow_over_capacity:
                raise OverCapacity(f"occupancy {new_occ} would exceed capacity {self.vehicle.maximum_capacity}")
            anomalies.append("over_capacity")
        if abs(boardings - alight) > self.max_jump:
            anomalies.append("large_net_change")
        reading = OccupancyReading(self.vehicle.vehicle_id, stop_id, timestamp, boardings, alight,
                                   new_occ, source, confidence, bool(anomalies), anomalies)
        if transaction_id is not None:
            self.seen_transactions[transaction_id] = reading
            while len(self.seen_transactions) > self.max_seen:
                self.seen_transactions.popitem(last=False)
        self.occupancy = new_occ
        return reading
