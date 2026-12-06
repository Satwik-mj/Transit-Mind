from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from adapters.config import settings


class EventRepository:
    """Best-effort persistence boundary. In-memory state remains the hot path/cache."""

    def __init__(self):
        self.enabled = getattr(settings, "persistence_enabled", False)

    def save_etm(self, event: Any, reading: Any, crowd_level: str, capacity: int) -> bool:
        if not self.enabled:
            return False
        try:
            from sqlalchemy.exc import SQLAlchemyError
            from .database import SessionLocal
            from .models import TripEventModel, OccupancyReadingModel
            with SessionLocal() as db:
                db.add(TripEventModel(
                    event_id=event.event_id, vehicle_id=event.vehicle_id,
                    route_id=event.route_id, stop_id=event.stop_id,
                    stop_seq=event.stop_seq, ts=event.ts,
                    boardings=event.boardings, alightings=reading.alightings,
                    ticket_mode=event.ticket_mode,
                    payload_json=json.dumps(event.model_dump(mode="json"), sort_keys=True),
                ))
                db.add(OccupancyReadingModel(
                    vehicle_id=event.vehicle_id, stop_id=event.stop_id, ts=event.ts,
                    occupancy=reading.occupancy,
                    capacity=capacity,
                    crowd_level=crowd_level,
                    alighting_source=reading.alighting_source,
                    alighting_confidence=reading.alighting_confidence,
                    data_quality="ANOMALY" if reading.suspicious else "VALID",
                ))
                db.commit()
                return True
        except Exception:
            return False

    def save_rejection(self, event_id: str | None, vehicle_id: str | None, reason: str) -> bool:
        if not self.enabled:
            return False
        try:
            from sqlalchemy.exc import SQLAlchemyError
            from .database import SessionLocal
            from .models import RejectedRecordModel
            with SessionLocal() as db:
                db.add(RejectedRecordModel(received_at=datetime.now(timezone.utc), vehicle_id=vehicle_id, reason=reason))
                db.commit()
                return True
        except Exception:
            return False
