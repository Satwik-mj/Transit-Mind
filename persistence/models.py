from datetime import datetime
from sqlalchemy import DateTime, Float, Integer, String, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

class VehicleModel(Base):
    __tablename__ = "vehicles"
    vehicle_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    vehicle_type: Mapped[str] = mapped_column(String(64), default="city-standard")
    seated_capacity: Mapped[int] = mapped_column(Integer)
    comfortable_capacity: Mapped[int] = mapped_column(Integer)
    maximum_capacity: Mapped[int] = mapped_column(Integer)

class RouteModel(Base):
    __tablename__ = "routes"
    route_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))

class StopModel(Base):
    __tablename__ = "stops"
    stop_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)

class TripEventModel(Base):
    __tablename__ = "trip_events"
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), index=True)
    route_id: Mapped[str] = mapped_column(String(64), index=True)
    stop_id: Mapped[str] = mapped_column(String(64), index=True)
    stop_seq: Mapped[int] = mapped_column(Integer)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    boardings: Mapped[int] = mapped_column(Integer)
    alightings: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ticket_mode: Mapped[str] = mapped_column(String(16))
    payload_json: Mapped[str] = mapped_column(Text)

class OccupancyReadingModel(Base):
    __tablename__ = "occupancy_readings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), index=True)
    stop_id: Mapped[str] = mapped_column(String(64), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    occupancy: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer)
    crowd_level: Mapped[str] = mapped_column(String(16))
    alighting_source: Mapped[str] = mapped_column(String(32), default="TICKETING")
    alighting_confidence: Mapped[float] = mapped_column(Float, default=1.0)
    data_quality: Mapped[str] = mapped_column(String(32), default="VALID")

class PredictionModel(Base):
    __tablename__ = "predictions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(String(64), index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    crowd_pct: Mapped[float] = mapped_column(Float)
    crowd_level: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float)
    crowd_source: Mapped[str] = mapped_column(String(16))

class RejectedRecordModel(Base):
    __tablename__ = "rejected_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    vehicle_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str] = mapped_column(Text)

class ModelVersionModel(Base):
    __tablename__ = "model_versions"
    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    model_name: Mapped[str] = mapped_column(String(64))
    metrics_json: Mapped[str] = mapped_column(Text)
