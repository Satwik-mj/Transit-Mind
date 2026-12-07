from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class HealthResponse(BaseModel):
    status: Literal["ok"]
    database: Literal["configured"]
    redis: Literal["configured"]

class ETMTicket(BaseModel):
    """A conductor-issued journey ticket: board at `from_stop_id`, alight at `to_stop_id`."""
    model_config = ConfigDict(extra="forbid")
    ticket_hash: str = Field(min_length=1, max_length=128)
    from_stop_id: str | None = Field(default=None, max_length=64)
    to_stop_id: str | None = Field(default=None, max_length=64)
    fare_type: Literal["FULL", "HALF", "PASS", "ZERO_FARE"]
    passengers: int = Field(ge=1, le=200)

class ETMEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=128)
    device_id: str = Field(min_length=1, max_length=64)
    vehicle_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")
    route_id: str = Field(min_length=1, max_length=64)
    trip_id: str = Field(min_length=1, max_length=64)
    stop_id: str = Field(min_length=1, max_length=64)
    stop_seq: int = Field(ge=0)
    direction: Literal[-1, 1] = 1
    ts: datetime
    ticket_mode: Literal["OD", "TAP_IN", "TAP_IN_OUT"]
    boardings: int = Field(ge=0, le=200)
    alightings: int | None = Field(default=None, ge=0, le=200)
    tickets: list[ETMTicket] = Field(default_factory=list)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    device_battery: int | None = Field(default=None, ge=0, le=100)
    sent_at: datetime
    signature: str = Field(min_length=1, max_length=256)

class GPSIngest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=128)
    vehicle_id: str = Field(min_length=1, max_length=64)
    route_id: str | None = Field(default=None, max_length=64)
    direction: Literal[-1, 1] = 1
    ts: datetime
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    speed_kph: float = Field(ge=0, le=200)
    signature: str = Field(min_length=1, max_length=256)

class TripLifecycle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(min_length=1, max_length=128)
    vehicle_id: str = Field(min_length=1, max_length=64)
    trip_id: str = Field(min_length=1, max_length=64)
    route_id: str | None = Field(default=None, max_length=64)
    event_type: Literal["STARTED", "ENDED", "DEPOT", "CAPACITY_CHANGED", "CREW_CHANGED"]
    ts: datetime
    capacity: int | None = Field(default=None, ge=1, le=500)
    direction: Literal[-1, 1] = 1
    signature: str = Field(min_length=1, max_length=256)

class IngestAccepted(BaseModel):
    accepted: bool
    event_id: str
    duplicate: bool = False
    occupancy: int | None = None
    boardings: int | None = None
    alightings: int | None = None
    currentStop: str | None = None
    crowdPct: float | None = None
    crowdLevel: str | None = None
    freshness: str | None = None

class RejectedRecordResponse(BaseModel):
    event_id: str | None
    vehicle_id: str | None
    reason: str
    received_at: datetime

class LiveOccupancy(BaseModel):
    busId: str
    currentStop: str
    currentOccupancy: int
    capacity: int
    crowdPct: float = Field(ge=0)
    crowdLevel: str
    crowdLabel: str
    confidence: float = Field(ge=0, le=1)
    crowdSource: Literal["LIVE_TICKETS", "ESTIMATED", "HISTORICAL", "TIMETABLE"]
    freshness: Literal["FRESH", "STALE", "UNAVAILABLE"]
    dataAge: float | None = Field(default=None, ge=0)
    updatedAt: datetime | None = None
    latitude: float | None = None
    longitude: float | None = None
    speedKph: float | None = None
    direction: Literal[-1, 1] = 1

class Prediction(BaseModel):
    generatedAt: datetime
    validUntil: datetime
    crowdPct: float = Field(ge=0)
    crowdLevel: str
    confidence: float = Field(ge=0, le=1)
    crowdSource: Literal["LIVE_TICKETS", "ESTIMATED", "HISTORICAL", "TIMETABLE"]
    forStop: str
    stopsAhead: int = Field(ge=0)
    dataAge: float | None = Field(default=None, ge=0)
    freshness: Literal["FRESH", "STALE", "UNAVAILABLE"] = "FRESH"

class BusSummary(LiveOccupancy):
    busId: str
    etaMin: float = Field(ge=0)
    estimatedArrivalAt: datetime | None = None

class NearbyStopsResponse(BaseModel):
    stops: list[dict]

class BusesResponse(BaseModel):
    routeId: str
    buses: list[BusSummary]


class ETAResponse(BaseModel):
    busId: str
    stopId: str
    etaMin: float = Field(ge=0)
    estimatedArrivalAt: datetime | None = None
    source: Literal["LIVE_GPS", "HISTORICAL_DELAY", "SCHEDULED"]
    confidence: float = Field(ge=0, le=1)

class ForecastResponse(BaseModel):
    busId: str
    stopId: str
    predictions: list[Prediction]

class JourneySearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    originStopId: str = Field(min_length=1, max_length=64)
    destinationStopId: str = Field(min_length=1, max_length=64)
    preference: Literal["MAX_COMFORT", "BALANCED", "FASTEST"] = "BALANCED"

class JourneySearchResponse(BaseModel):
    originStopId: str
    destinationStopId: str
    buses: list[BusSummary]
    recommendation: dict | None = None

class TypicalCrowdResponse(BaseModel):
    stopId: str
    points: list[dict]

class CrowdReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    busId: str
    stopId: str
    actualLevel: Literal["LOW", "MEDIUM", "HIGH", "FULL"]
    reportedAt: datetime

class AlertSubscriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stopId: str | None = None
    routeId: str | None = None
    crowdThreshold: Literal["LOW", "MEDIUM", "HIGH", "FULL"] = "MEDIUM"
    enabled: bool = True

class JourneyOption(BaseModel):
    bus: BusSummary
    boardingPrediction: Prediction | None = None
    routePredictions: list[Prediction] = Field(default_factory=list)
    recommendation: str | None = None
    destinationEtaMin: float | None = Field(default=None, ge=0)
    estimatedDestinationArrivalAt: datetime | None = None

class JourneySearchResponseV2(BaseModel):
    originStopId: str
    destinationStopId: str
    options: list[JourneyOption]
    recommendation: dict | None = None

class DeviceRegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deviceId: str = Field(min_length=1, max_length=128)
    fcmToken: str = Field(min_length=1, max_length=4096)

class AlertEvent(BaseModel):
    id: str
    title: str
    body: str
    busId: str | None = None
    routeId: str | None = None
    stopId: str | None = None
    crowdLevel: str | None = None
    createdAt: datetime

class AlertEventsResponse(BaseModel):
    events: list[AlertEvent]


class ETMTicketPurchaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle_id: str = Field(min_length=1, max_length=32)
    to_stop_id: str = Field(min_length=1, max_length=64)
    fare_type: Literal["FULL", "HALF", "PASS", "ZERO_FARE"] = "FULL"
    passengers: int = Field(default=1, ge=1, le=20)
    device_id: str = Field(default="ETM-DEVICE", min_length=1, max_length=64)

class ETMStopModeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle_id: str = Field(min_length=1, max_length=32)
    mode: Literal["AUTO", "MANUAL"]


class ETMAdvanceStopRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle_id: str = Field(min_length=1, max_length=32)
    device_id: str = Field(default="ETM-DEVICE", min_length=1, max_length=64)


class ETMContextBus(BaseModel):
    vehicleId: str
    routeId: str
    routeName: str
    direction: Literal[-1, 1]
    currentStopId: str
    currentStopName: str
    stopSeq: int
    tripId: str
    occupancy: int
    capacity: int
    stopMode: Literal["AUTO", "MANUAL"] = "AUTO"
    stops: list[dict]

class ETMContextResponse(BaseModel):
    buses: list[ETMContextBus]

class ETMTicketReceipt(BaseModel):
    accepted: bool
    ticketId: str
    eventId: str
    vehicleId: str
    routeId: str
    fromStopId: str
    fromStopName: str
    toStopId: str
    toStopName: str
    passengers: int
    fareType: str
    farePerPassenger: float
    totalFare: float
    occupancy: int
    capacity: int
    issuedAt: datetime


class AdminLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class AdminLoginResponse(BaseModel):
    authenticated: bool
    token: str
    username: str


class AdminBusPositionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stop_id: str = Field(min_length=1, max_length=64)
    direction: Literal[-1, 1] | None = None
    stop_mode: Literal["AUTO", "MANUAL"] | None = None
    reset_occupancy: bool = False


class AdminBusOccupancyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    occupancy: int = Field(ge=0, le=500)


class AdminResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reseed_demo: bool = True


class AdminOverviewResponse(BaseModel):
    activeBuses: int
    totalBuses: int
    totalOccupancy: int
    totalCapacity: int
    highCrowdCount: int
    alertsCount: int
    rejectedCount: int
    buses: list[ETMContextBus]
