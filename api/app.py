from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import math
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from typing import Any
import uuid
import threading

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import StreamingResponse, HTMLResponse

from adapters.config import settings
from adapters.mdns import MdnsAdvertiser
from adapters.redis import RedisAdapter
from api.schemas import *
from domain.capacity import CrowdThresholds, Vehicle, LABELS, classify_crowd
from domain.freshness import state_for_age, confidence_for_age
from domain.demo_fleet import DEMO_FLEET
from domain.ingestion import EntityRegistry, IngestState, apply_etm, verify_hmac, validate_time
from domain.occupancy import InvalidReading, OverCapacity, DuplicateTransaction
from domain.history import HistoryStore
from domain.forecast import HistoricalBaselineForecaster
from domain.eta import estimate_eta_minutes
from persistence.repository import EventRepository

MDNS_ADVERTISER: MdnsAdvertiser | None = None


def startup():
    global HISTORY
    redis.connect()
    try:
        from pathlib import Path
        path = Path(settings.history_path)
        if path.exists():
            HISTORY = HistoryStore.from_csv(path)
    except Exception:
        HISTORY = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global MDNS_ADVERTISER
    startup()
    if settings.auto_seed_demo and not STATE.latest_etm:
        with ETM_LOCK:
            for spec in DEMO_FLEET:
                path = ROUTES[spec.route_id] if spec.direction == 1 else list(reversed(ROUTES[spec.route_id]))
                start_stop = path[min(spec.start_index, len(path) - 1)]
                _seed_demo_bus(spec.vehicle_id, spec.route_id, spec.direction, start_stop)
    if settings.mdns_enabled:
        port = int(os.getenv("PORT", str(settings.api_port)))
        MDNS_ADVERTISER = MdnsAdvertiser(
            service_type=settings.mdns_service_type,
            service_name=settings.mdns_service_name,
            port=port,
            properties={"version": "1.1.0"},
        )
        await MDNS_ADVERTISER.start()
    try:
        yield
    finally:
        if MDNS_ADVERTISER is not None:
            await MDNS_ADVERTISER.stop()
            MDNS_ADVERTISER = None


app = FastAPI(title="TransitMind API", version="1.1.0", openapi_url="/v1/openapi.json", lifespan=lifespan)
redis = RedisAdapter(settings.redis_url)
THRESHOLDS = CrowdThresholds(settings.crowd_low_max, settings.crowd_medium_max, settings.crowd_high_max)
STATE = IngestState(EntityRegistry.demo())
REPOSITORY = EventRepository()
EVENT_QUEUES: set[asyncio.Queue] = set()
ALERT_SUBSCRIPTIONS: list[dict[str, Any]] = []
DEVICE_TOKENS: dict[str, str] = {}
ALERT_HISTORY: list[AlertEvent] = []
HISTORY: HistoryStore | None = None
ETM_LOCK = threading.RLock()
ETM_STOP_MODES: dict[str, str] = {}
ADMIN_TOKENS: set[str] = set()

_DEMO_STOP_ROWS = [
    ("Maidan",22.5577,88.3450),("Esplanade",22.5646,88.3514),("Park Street",22.5528,88.3526),("Rabindra Sadan",22.5448,88.3469),("Netaji Bhavan",22.5377,88.3427),("Jatin Das Park",22.5245,88.3432),("Kalighat",22.5187,88.3426),("Tollygunge",22.4982,88.3500),
    ("Hazra",22.5258,88.3470),("Gariahat",22.5180,88.3660),("Ballygunge",22.5280,88.3640),("Rashbehari",22.5160,88.3510),("Sealdah",22.5670,88.3690),("College Street",22.5730,88.3630),("Shyambazar",22.6010,88.3730),("Ultadanga",22.5930,88.3920),("Salt Lake Stadium",22.5690,88.4000),("Karunamoyee",22.5800,88.4170),("City Centre",22.5890,88.4080),("Sector V",22.5690,88.4330),
]
DEMO_STOPS = {f"S{i:02d}": {"stopId":f"S{i:02d}","name":row[0],"lat":row[1],"lon":row[2]} for i,row in enumerate(_DEMO_STOP_ROWS,1)}
ROUTES = {"R1":[f"S{i:02d}" for i in range(1,9)], "R2":[f"S{i:02d}" for i in range(9,16)], "R3":[f"S{i:02d}" for i in range(15,21)]}
ROUTE_NAMES = {"R1":"Maidan to Tollygunge", "R2":"South Kolkata Connector", "R3":"North to Salt Lake Express"}
VEHICLE_ROUTES = {bus.vehicle_id: bus.route_id for bus in DEMO_FLEET}  # ordered: route, then up buses, then down buses



def auth(x_api_key: str | None = Header(default=None)):
    if settings.environment == "development" and not settings.api_key:
        return
    if not settings.api_key or not x_api_key or not hmac.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(401, "bad or missing X-API-Key")


def admin_auth(x_admin_token: str | None = Header(default=None)):
    if not x_admin_token or x_admin_token not in ADMIN_TOKENS:
        raise HTTPException(401, "admin authentication required")


def reject(event_id: str | None, vehicle_id: str | None, reason: str):
    received_at = datetime.now(timezone.utc)
    STATE.rejected.append({"event_id": event_id, "vehicle_id": vehicle_id, "reason": reason, "received_at": received_at})
    REPOSITORY.save_rejection(event_id, vehicle_id, reason)


def _schedule_publish(message: dict[str, Any]):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    loop.create_task(publish(message))


async def publish(message: dict[str, Any]):
    dead: list[asyncio.Queue] = []
    for q in list(EVENT_QUEUES):
        try:
            q.put_nowait(message)
        except asyncio.QueueFull:
            dead.append(q)
    for q in dead:
        EVENT_QUEUES.discard(q)


# startup/shutdown managed by FastAPI lifespan above



ETM_DESKTOP_HTML = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TransitMind • ETM</title><style>
:root{font-family:Inter,system-ui,Arial;color:#182230;background:#f2f5f9}*{box-sizing:border-box}body{margin:0}.top{background:#102b46;color:white;padding:20px 5vw}.top small{color:#a9c4dc;letter-spacing:2px}.wrap{max-width:980px;margin:26px auto;padding:0 18px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.card{background:white;border:1px solid #e0e7ef;border-radius:16px;padding:22px;box-shadow:0 4px 18px #17324d0b}h1{margin:5px 0 0;font-size:26px}h2{font-size:17px;margin:0 0 16px}.field{margin:13px 0}label{display:block;font-size:13px;font-weight:650;margin-bottom:7px;color:#44566a}select,input{width:100%;padding:12px;border:1px solid #ccd6e1;border-radius:9px;background:white;font-size:15px}button{background:#087e78;color:white;border:0;padding:14px 18px;border-radius:10px;font-weight:700;width:100%;font-size:15px;cursor:pointer}button:disabled{opacity:.5}.muted{color:#68798b;font-size:13px}.status{padding:12px;border-radius:9px;background:#edf5f8;margin-top:14px;white-space:pre-wrap}.receipt{border-left:4px solid #087e78}.metrics{display:flex;gap:10px;flex-wrap:wrap}.pill{background:#edf3f8;padding:8px 11px;border-radius:20px;font-size:13px}.warn{color:#a03b26}.success{color:#087e78}@media(max-width:700px){.grid{grid-template-columns:1fr}.top{padding:18px}}
</style></head><body><header class="top"><small>TRANSITMIND / CONDUCTOR CONSOLE</small><h1>Electronic Ticket Machine</h1><div class="muted" style="color:#c5d7e7">Live bus position • Shared occupancy • Digital ticket receipts</div></header><main class="wrap"><section class="card" style="margin-bottom:18px"><label>API key (only if your backend requires one)</label><input id="apikey" type="password" placeholder="Leave blank for local development"></section><div class="grid"><section class="card"><h2>1. Select service</h2><div class="field"><label>Bus</label><select id="bus"><option>Loading live buses…</option></select></div><div class="metrics" id="businfo"></div><div class="field"><label>Boarding stop (live bus position)</label><input id="origin" disabled></div><div class="field"><label>Destination</label><select id="destination"></select></div><div class="field"><label>Fare category</label><select id="fare"><option value="FULL">Adult / Full fare</option><option value="HALF">Child / Half fare</option><option value="PASS">Pass holder</option><option value="ZERO_FARE">Zero fare</option></select></div><div class="field"><label>Passenger count</label><input id="count" type="number" min="1" max="20" value="1"></div><div class="muted" id="farehint">Demo fare: ₹5 per stop segment per full-fare passenger.</div><div class="field"><button id="issue">Issue ticket</button></div><div class="status" id="status">Connecting to TransitMind…</div></section><section class="card"><h2>2. Issued ticket</h2><div id="receipt" class="muted">A successful purchase will generate a receipt here.</div></section></div><p class="muted" style="margin:18px 4px">This console and the Android ETM use the same backend ticket ledger. Ticket issue is rejected if the destination is behind the bus or the bus is full.</p></main><script>
let buses=[];const $=id=>document.getElementById(id);$('apikey').value=sessionStorage.getItem('transitmind-etm-key')||'';$('apikey').onchange=()=>sessionStorage.setItem('transitmind-etm-key',$('apikey').value);function headers(extra={}){const h={...extra};if($('apikey').value)h['X-API-Key']=$('apikey').value;return h}function money(n){return '₹'+Number(n).toFixed(2)}function busLabel(b){const s=b.stops;return b.vehicleId+' • '+b.routeId+' • '+s[0].name+' → '+s[s.length-1].name+' ('+(b.direction===1?'Up':'Down')+') • now at '+b.currentStopName}function selected(){return buses.find(x=>x.vehicleId===$('bus').value)}async function refresh(){try{let r=await fetch('/v1/etm/context',{headers:headers()});if(!r.ok)throw Error(await r.text());let d=await r.json();buses=d.buses;let old=$('bus').value;$('bus').innerHTML='';buses.forEach(b=>{let o=document.createElement('option');o.value=b.vehicleId;o.textContent=busLabel(b);$('bus').append(o)});if(buses.some(b=>b.vehicleId===old))$('bus').value=old;draw();$('status').textContent=buses.length?'Live bus data connected.':'No buses have reported a stop yet. Start the simulator.'}catch(e){$('status').textContent='Backend connection failed: '+e.message}}function draw(){let b=selected();if(!b)return;const previous=$('destination').value;$('origin').value=b.currentStopName+' ('+b.currentStopId+')';$('businfo').innerHTML=`<span class="pill">Occupancy: ${b.occupancy}/${b.capacity}</span><span class="pill">${b.direction===1?'Up':'Down'} direction</span>`;$('destination').innerHTML='';let current=b.stops.findIndex(s=>s.stopId===b.currentStopId);b.stops.slice(current+1).forEach(s=>{let o=document.createElement('option');o.value=s.stopId;o.textContent=s.name+' ('+s.stopId+')';$('destination').append(o)});if([...$('destination').options].some(o=>o.value===previous))$('destination').value=previous;if(!$('destination').options.length)$('destination').innerHTML='<option value="">No forward stops available</option>'} $('bus').onchange=draw;$('issue').onclick=async()=>{let b=selected();if(!b)return;let btn=$('issue');btn.disabled=true;try{let r=await fetch('/v1/etm/tickets',{method:'POST',headers:headers({'Content-Type':'application/json'}),body:JSON.stringify({vehicle_id:b.vehicleId,to_stop_id:$('destination').value,fare_type:$('fare').value,passengers:Number($('count').value),device_id:'DESKTOP-ETM'})});let d=await r.json();if(!r.ok)throw Error(d.detail||JSON.stringify(d));$('receipt').innerHTML=`<div class="receipt card"><div class="success"><b>✓ TICKET ISSUED</b></div><h2>${d.vehicleId} • ${d.ticketId.slice(0,12).toUpperCase()}</h2><p>${d.fromStopName} → ${d.toStopName}</p><p>${d.passengers} passenger(s) • ${d.fareType}</p><h2>${money(d.totalFare)}</h2><p class="muted">Fare per passenger: ${money(d.farePerPassenger)}<br>Occupancy after issue: ${d.occupancy}/${d.capacity}<br>Issued: ${new Date(d.issuedAt).toLocaleString()}</p></div>`;$('status').textContent='Ticket successfully issued and occupancy updated.';await refresh()}catch(e){$('status').textContent='Ticket not issued: '+e.message;$('status').className='status warn'}finally{btn.disabled=false}};refresh();setInterval(refresh,4000);
</script></body></html>"""



@app.get("/etm", response_class=HTMLResponse, include_in_schema=False)
def etm_desktop():
    return HTMLResponse(ETM_DESKTOP_HTML)


def _sign_etm_event(event: ETMEvent) -> None:
    if settings.api_key:
        unsigned = event.model_dump(mode="json")
        raw = json.dumps({k: v for k, v in unsigned.items() if k != "signature"}, sort_keys=True, default=str).encode()
        event.signature = hmac.new(settings.api_key.encode(), raw, hashlib.sha256).hexdigest()
    elif settings.environment != "development":
        raise HTTPException(503, "ETM ticket signing is not configured for this environment")


def _build_etm_context_bus(vehicle_id: str) -> ETMContextBus:
    route_id = VEHICLE_ROUTES[vehicle_id]
    latest = STATE.latest_etm[vehicle_id]
    direction = STATE.bus_directions.get(vehicle_id, latest.direction)
    route_path = ROUTES[route_id] if direction == 1 else list(reversed(ROUTES[route_id]))
    stops = [{"stopId": sid, "name": DEMO_STOPS[sid]["name"], "sequence": i + 1} for i, sid in enumerate(route_path)]
    return ETMContextBus(
        vehicleId=vehicle_id,
        routeId=route_id,
        routeName=ROUTE_NAMES[route_id],
        direction=direction,
        currentStopId=latest.stop_id,
        currentStopName=DEMO_STOPS[latest.stop_id]["name"],
        stopSeq=latest.stop_seq,
        tripId=latest.trip_id,
        occupancy=STATE.tracker_for(vehicle_id).occupancy,
        capacity=STATE.tracker_for(vehicle_id).vehicle.maximum_capacity,
        stopMode=ETM_STOP_MODES.get(vehicle_id, "AUTO"),
        stops=stops,
    )


@app.get("/v1/etm/context", response_model=ETMContextResponse, dependencies=[Depends(auth)])
def etm_context():
    buses = []
    for vehicle_id in VEHICLE_ROUTES:
        if vehicle_id not in STATE.trackers or vehicle_id not in STATE.latest_etm:
            continue
        buses.append(_build_etm_context_bus(vehicle_id))
    return ETMContextResponse(buses=buses)


@app.post("/v1/etm/stop-mode", response_model=dict, dependencies=[Depends(auth)])
def set_etm_stop_mode(req: ETMStopModeRequest):
    if req.vehicle_id not in VEHICLE_ROUTES:
        raise HTTPException(404, "unknown vehicle")
    with ETM_LOCK:
        ETM_STOP_MODES[req.vehicle_id] = req.mode
        if req.mode == "MANUAL" and req.vehicle_id in STATE.latest_etm:
            latest = STATE.latest_etm[req.vehicle_id]
            stop_info = DEMO_STOPS.get(latest.stop_id)
            if stop_info:
                now = datetime.now(timezone.utc)
                STATE.gps[req.vehicle_id] = GPSIngest(
                    event_id=str(uuid.uuid4()),
                    vehicle_id=req.vehicle_id,
                    route_id=VEHICLE_ROUTES[req.vehicle_id],
                    direction=latest.direction,
                    ts=now,
                    lat=stop_info["lat"],
                    lon=stop_info["lon"],
                    speed_kph=0.0,
                    signature="DEV",
                )
    return {"vehicleId": req.vehicle_id, "stopMode": req.mode}


@app.post("/v1/etm/advance-stop", response_model=ETMContextBus, dependencies=[Depends(auth)])
def advance_etm_stop(req: ETMAdvanceStopRequest):
    with ETM_LOCK:
        route_id = VEHICLE_ROUTES.get(req.vehicle_id)
        latest = STATE.latest_etm.get(req.vehicle_id)
        if not route_id or not latest:
            raise HTTPException(409, "bus has not reported a current ETM stop yet")
        if ETM_STOP_MODES.get(req.vehicle_id, "AUTO") != "MANUAL":
            raise HTTPException(409, "bus is in AUTO mode; switch to MANUAL mode first")
        direction = latest.direction
        path = ROUTES[route_id] if direction == 1 else list(reversed(ROUTES[route_id]))
        if latest.stop_id not in path:
            raise HTTPException(422, "current stop is not on this bus route")
        current_index = path.index(latest.stop_id)
        if current_index + 1 >= len(path):
            raise HTTPException(422, "already_at_terminal_stop")
        next_stop_id = path[current_index + 1]
        next_seq = current_index + 2
        now = datetime.now(timezone.utc)
        stop_info = DEMO_STOPS.get(next_stop_id)
        event = ETMEvent(
            event_id=str(uuid.uuid4()),
            device_id=req.device_id,
            vehicle_id=req.vehicle_id,
            route_id=route_id,
            trip_id=latest.trip_id,
            stop_id=next_stop_id,
            stop_seq=next_seq,
            direction=direction,
            ts=now,
            ticket_mode="OD",
            boardings=0,
            alightings=None,
            tickets=[],
            lat=stop_info["lat"] if stop_info else None,
            lon=stop_info["lon"] if stop_info else None,
            device_battery=None,
            sent_at=now,
            signature="DEV",
        )
        _sign_etm_event(event)
        try:
            reading = apply_etm(STATE, event)
        except (ValueError, InvalidReading, OverCapacity, DuplicateTransaction) as exc:
            reject(event.event_id, req.vehicle_id, str(exc))
            raise HTTPException(422, str(exc))
        STATE.bus_directions[req.vehicle_id] = direction
        if stop_info:
            gps_event = GPSIngest(
                event_id=str(uuid.uuid4()),
                vehicle_id=req.vehicle_id,
                route_id=route_id,
                direction=direction,
                ts=now,
                lat=stop_info["lat"],
                lon=stop_info["lon"],
                speed_kph=0.0,
                signature="DEV",
            )
            STATE.gps[req.vehicle_id] = gps_event
            _schedule_publish({"type": "gps", **gps_event.model_dump(mode="json")})
        tracker = STATE.tracker_for(req.vehicle_id)
        pct = reading.occupancy / tracker.vehicle.maximum_capacity * 100
        level = classify_crowd(reading.occupancy, tracker.vehicle.maximum_capacity, THRESHOLDS)
        REPOSITORY.save_etm(event, reading, level.value, tracker.vehicle.maximum_capacity)
        _schedule_publish({
            "type": "occupancy",
            "busId": req.vehicle_id,
            "stopId": next_stop_id,
            "occupancy": reading.occupancy,
            "capacity": tracker.vehicle.maximum_capacity,
            "crowdPct": pct,
            "crowdLevel": level.value,
            "timestamp": now.isoformat(),
            "alightingSource": reading.alighting_source,
            "alightingConfidence": reading.alighting_confidence,
        })
        return _build_etm_context_bus(req.vehicle_id)


@app.post("/v1/etm/tickets", response_model=ETMTicketReceipt, dependencies=[Depends(auth)])
def issue_etm_ticket(req: ETMTicketPurchaseRequest):
    with ETM_LOCK:
        route_id = VEHICLE_ROUTES.get(req.vehicle_id)
        latest = STATE.latest_etm.get(req.vehicle_id)
        if not route_id or not latest:
            raise HTTPException(409, "bus has not reported a current ETM stop yet")
        direction = STATE.bus_directions.get(req.vehicle_id, latest.direction)
        path = ROUTES[route_id] if direction == 1 else list(reversed(ROUTES[route_id]))
        if latest.stop_id not in path or req.to_stop_id not in path:
            raise HTTPException(422, "selected stop is not on this bus route")
        from_index, to_index = path.index(latest.stop_id), path.index(req.to_stop_id)
        if to_index <= from_index:
            raise HTTPException(422, "destination_not_ahead_of_origin")
        tracker = STATE.tracker_for(req.vehicle_id)
        if not settings.allow_over_capacity and tracker.occupancy + req.passengers > tracker.vehicle.maximum_capacity:
            raise HTTPException(409, "bus_capacity_exceeded")
        ticket_id = uuid.uuid4().hex
        fare_per_hop = 5.0
        fare_multiplier = {"FULL": 1.0, "HALF": 0.5, "PASS": 0.0, "ZERO_FARE": 0.0}[req.fare_type]
        fare = round((to_index - from_index) * fare_per_hop * fare_multiplier * req.passengers, 2)
        now = datetime.now(timezone.utc)
        event = ETMEvent(event_id=str(uuid.uuid4()), device_id=req.device_id, vehicle_id=req.vehicle_id,
            route_id=route_id, trip_id=latest.trip_id, stop_id=latest.stop_id, stop_seq=latest.stop_seq,
            direction=direction, ts=now, ticket_mode="OD", boardings=req.passengers, alightings=None,
            tickets=[ETMTicket(ticket_hash=ticket_id, from_stop_id=latest.stop_id, to_stop_id=req.to_stop_id,
                fare_type=req.fare_type, passengers=req.passengers)], lat=None, lon=None, device_battery=None,
            sent_at=now, signature="DEV")
        # Ticket issuance is server-signed and enters the exact same OD ledger as simulator events.
        _sign_etm_event(event)
        try:
            reading = apply_etm(STATE, event)
        except (ValueError, InvalidReading, OverCapacity, DuplicateTransaction) as exc:
            reject(event.event_id, req.vehicle_id, str(exc))
            raise HTTPException(422, str(exc))
        STATE.bus_directions[req.vehicle_id] = direction
        pct = reading.occupancy / tracker.vehicle.maximum_capacity * 100
        level = classify_crowd(reading.occupancy, tracker.vehicle.maximum_capacity, THRESHOLDS)
        REPOSITORY.save_etm(event, reading, level.value, tracker.vehicle.maximum_capacity)
        _schedule_publish({"type":"occupancy", "busId":req.vehicle_id, "stopId":latest.stop_id,
            "occupancy":reading.occupancy, "capacity":tracker.vehicle.maximum_capacity, "crowdPct":pct,
            "crowdLevel":level.value, "timestamp":now.isoformat(), "alightingSource":reading.alighting_source,
            "alightingConfidence":reading.alighting_confidence})
        _evaluate_alerts(req.vehicle_id)
        return ETMTicketReceipt(accepted=True, ticketId=ticket_id, eventId=event.event_id, vehicleId=req.vehicle_id,
            routeId=route_id, fromStopId=latest.stop_id, fromStopName=DEMO_STOPS[latest.stop_id]["name"],
            toStopId=req.to_stop_id, toStopName=DEMO_STOPS[req.to_stop_id]["name"], passengers=req.passengers,
            fareType=req.fare_type, farePerPassenger=round(fare / req.passengers, 2), totalFare=fare,
            occupancy=reading.occupancy, capacity=tracker.vehicle.maximum_capacity, issuedAt=now)

@app.get("/v1/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok", database="configured", redis="configured")


@app.post("/v1/ingest/etm-events", response_model=IngestAccepted, dependencies=[Depends(auth)])
def ingest_etm(event: ETMEvent):
    if event.event_id in STATE.accepted_event_ids:
        return IngestAccepted(accepted=True, event_id=event.event_id, duplicate=True)
    if not verify_hmac(event.model_dump(mode="json"), event.signature, settings.api_key, settings.environment == "development"):
        reject(event.event_id, event.vehicle_id, "invalid_signature")
        raise HTTPException(401, "invalid HMAC signature")
    try:
        with ETM_LOCK:
            if ETM_STOP_MODES.get(event.vehicle_id, "AUTO") == "MANUAL" and event.device_id.startswith("SIM-"):
                latest = STATE.latest_etm.get(event.vehicle_id)
                tracker = STATE.tracker_for(event.vehicle_id)
                pct = tracker.occupancy / tracker.vehicle.maximum_capacity * 100
                level = classify_crowd(tracker.occupancy, tracker.vehicle.maximum_capacity, THRESHOLDS)
                return IngestAccepted(
                    accepted=True,
                    event_id=event.event_id,
                    occupancy=tracker.occupancy,
                    boardings=0,
                    alightings=0,
                    currentStop=latest.stop_id if latest else event.stop_id,
                    crowdPct=round(pct, 1),
                    crowdLevel=level.value,
                    freshness="FRESH",
                )
            reading = apply_etm(STATE, event)
            STATE.bus_directions[event.vehicle_id] = event.direction
    except DuplicateTransaction:
        return IngestAccepted(accepted=True, event_id=event.event_id, duplicate=True)
    except (ValueError, InvalidReading, OverCapacity) as exc:
        reject(event.event_id, event.vehicle_id, str(exc))
        raise HTTPException(422, str(exc))
    pct = reading.occupancy / STATE.tracker_for(event.vehicle_id).vehicle.maximum_capacity * 100
    level = classify_crowd(reading.occupancy, STATE.tracker_for(event.vehicle_id).vehicle.maximum_capacity, THRESHOLDS)
    REPOSITORY.save_etm(event, reading, level.value, STATE.tracker_for(event.vehicle_id).vehicle.maximum_capacity)
    payload = {
        "type": "occupancy",
        "busId": event.vehicle_id,
        "stopId": event.stop_id,
        "occupancy": reading.occupancy,
        "capacity": STATE.tracker_for(event.vehicle_id).vehicle.maximum_capacity,
        "crowdPct": pct,
        "crowdLevel": level.value,
        "timestamp": event.ts.isoformat(),
        "alightingSource": reading.alighting_source,
        "alightingConfidence": reading.alighting_confidence,
    }
    _schedule_publish(payload)
    _evaluate_alerts(event.vehicle_id)
    return IngestAccepted(
        accepted=True,
        event_id=event.event_id,
        occupancy=reading.occupancy,
        boardings=reading.boardings,
        alightings=reading.alightings,
        currentStop=event.stop_id,
        crowdPct=round(pct, 1),
        crowdLevel=level.value,
        freshness="FRESH",
    )


@app.post("/v1/ingest/gps", response_model=IngestAccepted, dependencies=[Depends(auth)])
def ingest_gps(event: GPSIngest):
    if event.event_id in STATE.accepted_event_ids:
        return IngestAccepted(accepted=True, event_id=event.event_id, duplicate=True)
    errors = validate_time(event.ts)
    if event.vehicle_id not in STATE.registry.vehicles:
        errors.append("unknown_vehicle")
    if event.route_id and event.route_id not in STATE.registry.routes:
        errors.append("unknown_route")
    if not verify_hmac(event.model_dump(mode="json"), event.signature, settings.api_key, settings.environment == "development"):
        errors.append("invalid_signature")
    if errors:
        reject(event.event_id, event.vehicle_id, ";".join(sorted(set(errors))))
        raise HTTPException(422, ";".join(sorted(set(errors))))
    if ETM_STOP_MODES.get(event.vehicle_id, "AUTO") == "MANUAL":
        return IngestAccepted(accepted=True, event_id=event.event_id, freshness="FRESH")
    previous_gps = STATE.gps.get(event.vehicle_id)
    if previous_gps and event.ts <= previous_gps.ts:
        reject(event.event_id, event.vehicle_id, "gps_timestamp_out_of_order")
        raise HTTPException(409, "gps_timestamp_out_of_order")
    STATE.accepted_event_ids.add(event.event_id)
    STATE.gps[event.vehicle_id] = event
    STATE.bus_directions[event.vehicle_id] = event.direction
    STATE.last_event_ts[event.vehicle_id] = event.ts.timestamp()
    _schedule_publish({"type": "gps", **event.model_dump(mode="json")})
    return IngestAccepted(accepted=True, event_id=event.event_id, freshness="FRESH")


@app.post("/v1/ingest/trip-lifecycle", response_model=IngestAccepted, dependencies=[Depends(auth)])
def ingest_trip(event: TripLifecycle):
    if event.event_id in STATE.accepted_event_ids:
        return IngestAccepted(accepted=True, event_id=event.event_id, duplicate=True)
    errors = validate_time(event.ts)
    if event.vehicle_id not in STATE.registry.vehicles:
        errors.append("unknown_vehicle")
    if event.route_id and event.route_id not in STATE.registry.routes:
        errors.append("unknown_route")
    if not verify_hmac(event.model_dump(mode="json"), event.signature, settings.api_key, settings.environment == "development"):
        errors.append("invalid_signature")
    if errors:
        reject(event.event_id, event.vehicle_id, ";".join(sorted(set(errors))))
        raise HTTPException(422, ";".join(sorted(set(errors))))
    if ETM_STOP_MODES.get(event.vehicle_id, "AUTO") == "MANUAL":
        return IngestAccepted(accepted=True, event_id=event.event_id, freshness="FRESH")
    STATE.bus_directions[event.vehicle_id] = event.direction
    if event.event_type == "STARTED" and event.capacity:
        # The simulator's configured capacity is authoritative at trip start.
        STATE.registry.vehicles[event.vehicle_id] = event.capacity
    if event.event_type in {"STARTED", "DEPOT"}:
        STATE.trackers.pop(event.vehicle_id, None)
        STATE.latest_etm.pop(event.vehicle_id, None)
        STATE.latest_reading.pop(event.vehicle_id, None)
        STATE.last_stop_seq.pop((event.vehicle_id, event.route_id or VEHICLE_ROUTES.get(event.vehicle_id, "")), None)
        for ledger_key in [key for key in STATE.od_ledger if key[0] == event.vehicle_id]:
            STATE.od_ledger.pop(ledger_key, None)
        for ledger_key in [key for key in STATE.seen_od_ticket_hashes if key[0] == event.vehicle_id]:
            STATE.seen_od_ticket_hashes.pop(ledger_key, None)
    if event.event_type == "CAPACITY_CHANGED" and event.capacity:
        STATE.registry.vehicles[event.vehicle_id] = event.capacity
        tracker = STATE.trackers.get(event.vehicle_id)
        if tracker:
            from dataclasses import replace
            tracker.vehicle = replace(tracker.vehicle, maximum_capacity=event.capacity,
                                      comfortable_capacity=min(event.capacity, max(tracker.vehicle.seated_capacity, int(event.capacity * .75))),
                                      seated_capacity=min(tracker.vehicle.seated_capacity, event.capacity))
    STATE.accepted_event_ids.add(event.event_id)
    STATE.lifecycle[event.event_id] = event
    _schedule_publish({"type": "lifecycle", **event.model_dump(mode="json")})
    return IngestAccepted(accepted=True, event_id=event.event_id, freshness="FRESH")


def _live_bus(bus_id: str) -> LiveOccupancy:
    tracker = STATE.trackers.get(bus_id)
    now = datetime.now(timezone.utc)
    if not tracker:
        raise HTTPException(404, "bus not found")
    latest_reading = STATE.latest_reading.get(bus_id)
    latest_event = STATE.latest_etm.get(bus_id)
    last_ts = latest_reading.timestamp if latest_reading else None
    age = None if last_ts is None else max(0.0, now.timestamp() - last_ts)
    freshness = state_for_age(age)
    pct = tracker.occupancy / tracker.vehicle.maximum_capacity * 100
    level = classify_crowd(tracker.occupancy, tracker.vehicle.maximum_capacity, THRESHOLDS)
    source = "LIVE_TICKETS" if freshness == "FRESH" else "ESTIMATED"
    confidence = confidence_for_age(1.0 if latest_reading and latest_reading.alighting_source == "OD_DESTINATION_LEDGER" else 0.95, age)
    # The simulator emits an ETM stop heartbeat even when nobody boards. That
    # keeps location moving when the most recent issued ticket is several stops old.
    current_stop = latest_event.stop_id if latest_event else "UNKNOWN"
    gps = STATE.gps.get(bus_id)
    return LiveOccupancy(busId=bus_id, currentStop=current_stop, currentOccupancy=tracker.occupancy,
                         capacity=tracker.vehicle.maximum_capacity, crowdPct=pct,
                         crowdLevel=level.value, crowdLabel=LABELS[level], confidence=confidence,
                         crowdSource=source, freshness=freshness, dataAge=age, updatedAt=now,
                         latitude=gps.lat if gps else None, longitude=gps.lon if gps else None,
                         speedKph=gps.speed_kph if gps else None, direction=STATE.bus_directions.get(bus_id, 1))


@app.get("/v1/stops/nearby", response_model=NearbyStopsResponse)
def nearby_stops(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180), radius_m: int = Query(20000, ge=1, le=50000)):
    def dist(a, b):
        # equirectangular approximation is sufficient for the small demo network
        dy = math.radians(a["lat"] - lat) * 6371000
        dx = math.radians(a["lon"] - lon) * 6371000 * math.cos(math.radians(lat))
        return math.hypot(dx, dy)
    out = []
    for s in DEMO_STOPS.values():
        d = math.hypot(math.radians(s["lon"] - lon) * 6371000 * math.cos(math.radians(lat)),
                       math.radians(s["lat"] - lat) * 6371000)
        if d <= radius_m:
            out.append({**s, "distanceM": round(d, 1)})
    return {"stops": sorted(out, key=lambda x: x["distanceM"])}


@app.get("/v1/routes/{route_id}/stops")
def route_stops(route_id: str):
    if route_id not in ROUTES:
        raise HTTPException(404, "route not found")
    return {
        "routeId": route_id,
        "routeName": ROUTE_NAMES.get(route_id, route_id),
        "stops": [DEMO_STOPS[stop_id] | {"sequence": index + 1} for index, stop_id in enumerate(ROUTES[route_id])],
    }


def _estimate_with_arrival(
    route_stops: list[str],
    current_index: int,
    target_index: int,
    gps: GPSIngest | None,
    route_id: str,
) -> tuple[float, datetime]:
    now = datetime.now(timezone.utc)
    eta = estimate_eta_minutes(
        DEMO_STOPS,
        route_stops,
        current_index,
        target_index,
        gps.lat if gps else None,
        gps.lon if gps else None,
        gps.speed_kph if gps else None,
        route_id,
        when=now,
        history=HISTORY,
    )
    return eta, now + timedelta(minutes=eta)


@app.get("/v1/routes/{route_id}/buses", response_model=BusesResponse)
def route_buses(route_id: str, stop_id: str | None = Query(default=None)):
    if route_id not in ROUTES:
        raise HTTPException(404, "route not found")
    buses = []
    for bus, route in VEHICLE_ROUTES.items():
        if route == route_id and bus in STATE.trackers:
            live = _live_bus(bus)
            route_stops = ROUTES[route]
            if live.direction == -1:
                route_stops = list(reversed(route_stops))
            current_index = route_stops.index(live.currentStop) if live.currentStop in route_stops else 0
            if stop_id is not None and stop_id in route_stops:
                target_index = route_stops.index(stop_id)
                if target_index < current_index:
                    continue
            else:
                target_index = min(current_index + 1, len(route_stops) - 1)
            gps = STATE.gps.get(bus)
            eta, arrival_at = _estimate_with_arrival(route_stops, current_index, target_index, gps, route)
            buses.append(BusSummary(**live.model_dump(), etaMin=eta, estimatedArrivalAt=arrival_at))
    buses.sort(key=lambda b: b.etaMin)
    return {"routeId": route_id, "buses": buses}


@app.get("/v1/buses/{bus_id}", response_model=BusSummary)
def bus_detail(bus_id: str):
    live = _live_bus(bus_id)
    route_id = VEHICLE_ROUTES.get(bus_id)
    if not route_id:
        raise HTTPException(404, "bus not found")
    route_stops = ROUTES[route_id]
    if live.direction == -1:
        route_stops = list(reversed(route_stops))
    current_index = route_stops.index(live.currentStop) if live.currentStop in route_stops else 0
    next_index = min(current_index + 1, len(route_stops) - 1)
    gps = STATE.gps.get(bus_id)
    eta, arrival_at = _estimate_with_arrival(route_stops, current_index, next_index, gps, route_id)
    return BusSummary(**live.model_dump(), etaMin=eta, estimatedArrivalAt=arrival_at)


@app.get("/v1/buses/{bus_id}/eta", response_model=ETAResponse)
def bus_eta(bus_id: str, stop_id: str = Query(...)):
    live = _live_bus(bus_id)
    route_id = VEHICLE_ROUTES.get(bus_id)
    if not route_id or stop_id not in ROUTES[route_id]:
        raise HTTPException(404, "stop not found on bus route")
    route_stops = ROUTES[route_id]
    if live.direction == -1:
        route_stops = list(reversed(route_stops))
    current_stop = live.currentStop
    current_index = route_stops.index(current_stop) if current_stop in route_stops else 0
    target_index = route_stops.index(stop_id)
    if target_index <= current_index:
        raise HTTPException(422, "ETA stop must be ahead of the current bus stop")
    gps = STATE.gps.get(bus_id)
    eta, arrival_at = _estimate_with_arrival(route_stops, current_index, target_index, gps, route_id)
    source = "LIVE_GPS" if gps else ("HISTORICAL_DELAY" if HISTORY else "SCHEDULED")
    confidence = 0.85 if gps else (0.65 if HISTORY else 0.45)
    return ETAResponse(busId=bus_id, stopId=stop_id, etaMin=eta, estimatedArrivalAt=arrival_at, source=source, confidence=confidence)


@app.get("/v1/buses/{bus_id}/forecast", response_model=ForecastResponse)
def forecast(bus_id: str, stop_id: str = Query(...), horizon: int = Query(5, ge=1, le=5)):
    live = _live_bus(bus_id)
    route_id = VEHICLE_ROUTES.get(bus_id)
    if not route_id or stop_id not in ROUTES[route_id]:
        raise HTTPException(404, "stop not found on bus route")
    route_stops = ROUTES[route_id]
    if live.direction == -1:
        route_stops = list(reversed(route_stops))
    current_stop = live.currentStop
    current_index = route_stops.index(current_stop) if current_stop in route_stops else 0
    target_index = route_stops.index(stop_id)
    if target_index < current_index:
        raise HTTPException(422, "forecast stop cannot be behind the current bus stop")
    now = datetime.now(timezone.utc)
    if HISTORY is None:
        raise HTTPException(503, "synthetic history is not loaded; run sim history first")
    from domain.capacity import Vehicle
    vehicle = Vehicle(bus_id, "city-standard", int(live.capacity * .5), int(live.capacity * .75), live.capacity, route_id)
    latest_event = STATE.latest_etm.get(bus_id)
    ledger = STATE.od_ledger.get((bus_id, latest_event.trip_id), []) if latest_event else []
    from domain.od_ledger import destination_counts
    result = HistoricalBaselineForecaster(HISTORY, settings.forecast_blend_live).predict(
        vehicle, live.currentOccupancy, route_stops, current_index, now, horizon, THRESHOLDS,
        destination_counts(ledger) if latest_event and latest_event.ticket_mode == "OD" else None,
    )
    predictions = []
    for item in result.predictions:
        target = route_stops[current_index + item.stops_ahead]
        predictions.append(Prediction(
            generatedAt=now, validUntil=now + timedelta(seconds=60),
            crowdPct=item.occupancy / live.capacity * 100, crowdLevel=item.crowd_level.value,
            confidence=item.confidence, crowdSource="HISTORICAL", forStop=target,
            stopsAhead=item.stops_ahead, dataAge=live.dataAge, freshness=live.freshness
        ))
    return {"busId": bus_id, "stopId": stop_id, "predictions": predictions}


@app.get("/v1/journeys/search", include_in_schema=False)
def journey_search_get():
    raise HTTPException(405, "use POST")


@app.post("/v1/journeys/search", response_model=JourneySearchResponseV2)
def journey_search(req: JourneySearchRequest):
    options: list[JourneyOption] = []
    for bus in VEHICLE_ROUTES:
        if bus not in STATE.trackers:
            continue
        live = _live_bus(bus)
        route = VEHICLE_ROUTES[bus]
        route_stops = ROUTES[route]
        if STATE.bus_directions.get(bus, 1) == -1:
            route_stops = list(reversed(route_stops))
        if req.originStopId not in route_stops or req.destinationStopId not in route_stops:
            continue
        current_index = route_stops.index(live.currentStop) if live.currentStop in route_stops else 0
        origin_index = route_stops.index(req.originStopId)
        destination_index = route_stops.index(req.destinationStopId)
        if destination_index <= origin_index or origin_index < current_index:
            continue
        gps = STATE.gps.get(bus)
        eta, arrival_at = _estimate_with_arrival(route_stops, current_index, origin_index, gps, route)
        dest_eta, dest_arrival_at = _estimate_with_arrival(route_stops, current_index, destination_index, gps, route)
        summary = BusSummary(**live.model_dump(), etaMin=eta, estimatedArrivalAt=arrival_at)
        boarding: Prediction | None = None
        route_predictions: list[Prediction] = []
        if HISTORY is not None:
            vehicle = Vehicle(bus, "city-standard", int(live.capacity * .5), int(live.capacity * .75), live.capacity, route)
            horizon = max(1, min(5, destination_index - current_index))
            latest_event = STATE.latest_etm.get(bus)
            ledger = STATE.od_ledger.get((bus, latest_event.trip_id), []) if latest_event else []
            from domain.od_ledger import destination_counts
            result = HistoricalBaselineForecaster(HISTORY, settings.forecast_blend_live).predict(
                vehicle, live.currentOccupancy, route_stops, current_index,
                datetime.now(timezone.utc), horizon, THRESHOLDS,
                destination_counts(ledger) if latest_event and latest_event.ticket_mode == "OD" else None,
            )
            for item in result.predictions:
                target = route_stops[current_index + item.stops_ahead]
                prediction = Prediction(
                    generatedAt=datetime.now(timezone.utc),
                    validUntil=datetime.now(timezone.utc) + timedelta(seconds=60),
                    crowdPct=item.occupancy / live.capacity * 100,
                    crowdLevel=item.crowd_level.value,
                    confidence=item.confidence,
                    crowdSource="HISTORICAL",
                    forStop=target,
                    stopsAhead=item.stops_ahead,
                    dataAge=live.dataAge,
                    freshness=live.freshness,
                )
                route_predictions.append(prediction)
                if target == req.originStopId:
                    boarding = prediction
        # Fall back to current crowd when synthetic history is not loaded.
        if boarding is None:
            boarding = Prediction(
                generatedAt=datetime.now(timezone.utc),
                validUntil=datetime.now(timezone.utc) + timedelta(seconds=60),
                crowdPct=live.crowdPct, crowdLevel=live.crowdLevel,
                confidence=live.confidence, crowdSource=live.crowdSource,
                forStop=req.originStopId, stopsAhead=max(0, origin_index-current_index),
                dataAge=live.dataAge, freshness=live.freshness,
            )
        options.append(
            JourneyOption(
                bus=summary,
                boardingPrediction=boarding,
                routePredictions=route_predictions,
                destinationEtaMin=dest_eta,
                estimatedDestinationArrivalAt=dest_arrival_at,
            )
        )

    if req.preference == "MAX_COMFORT":
        options.sort(key=lambda o: (o.boardingPrediction.crowdPct if o.boardingPrediction else o.bus.crowdPct, o.bus.etaMin))
    elif req.preference == "FASTEST":
        options.sort(key=lambda o: o.bus.etaMin)
    else:
        options.sort(key=lambda o: (
            o.bus.etaMin + (o.boardingPrediction.crowdPct if o.boardingPrediction else o.bus.crowdPct) * 0.05,
            o.bus.etaMin,
        ))

    recommendation = None
    if options:
        best = options[0]
        wait = next((o for o in options[1:] if o.boardingPrediction and best.boardingPrediction and
                     o.boardingPrediction.crowdPct + 10 < best.boardingPrediction.crowdPct), None)
        if wait:
            extra = max(0, wait.bus.etaMin - best.bus.etaMin)
            recommendation = {
                "busId": wait.bus.busId,
                "reason": f"wait {round(extra)} min longer for a much emptier bus",
                "waitMin": round(extra, 1),
                "crowdPct": round(wait.boardingPrediction.crowdPct, 1),
                "currentBestCrowdPct": round(best.boardingPrediction.crowdPct, 1),
            }
        else:
            recommendation = {
                "busId": best.bus.busId,
                "reason": "best balance of arrival time and crowd at boarding stop",
                "waitMin": 0,
                "crowdPct": round(best.boardingPrediction.crowdPct, 1) if best.boardingPrediction else round(best.bus.crowdPct, 1),
            }
    return JourneySearchResponseV2(originStopId=req.originStopId, destinationStopId=req.destinationStopId,
                                   options=options, recommendation=recommendation)


@app.get("/v1/stops/{stop_id}/typical-crowd", response_model=TypicalCrowdResponse)
def typical_crowd(stop_id: str):
    if stop_id not in DEMO_STOPS:
        raise HTTPException(404, "stop not found")
    if HISTORY is None:
        return {"stopId": stop_id, "points": []}
    points = []
    for hour in range(24):
        when = datetime.now(timezone.utc).replace(hour=hour, minute=0, second=0, microsecond=0)
        values = []
        for route_id, route_stops in ROUTES.items():
            if stop_id in route_stops:
                value = HISTORY.occupancy_mean(route_id, stop_id, when)
                if value is not None:
                    capacity = 50 if route_id == "R3" else 40
                    values.append(round(value / capacity * 100, 1))
        points.append({"hour": hour, "crowdPct": round(sum(values) / len(values), 1) if values else None})
    return {"stopId": stop_id, "points": points}


@app.get("/v1/ingest/rejected", response_model=list[RejectedRecordResponse], dependencies=[Depends(auth)])
def rejected_records(limit: int = Query(100, ge=1, le=1000)):
    return STATE.rejected[-limit:][::-1]


@app.post("/v1/feedback/crowd-report", response_model=dict)
def crowd_report(req: CrowdReportRequest):
    return {"accepted": True, "report": req.model_dump(mode="json")}


@app.post("/v1/alerts/subscriptions", response_model=dict)
def alert_subscription(req: AlertSubscriptionRequest):
    subscription = req.model_dump()
    subscription["id"] = str(uuid.uuid4())
    ALERT_SUBSCRIPTIONS.append(subscription)
    return {"accepted": True, "subscription": subscription}


@app.post("/v1/alerts/devices", response_model=dict)
def register_device(req: DeviceRegistrationRequest):
    DEVICE_TOKENS[req.deviceId] = req.fcmToken
    return {"accepted": True, "deviceId": req.deviceId}


@app.get("/v1/alerts/events", response_model=AlertEventsResponse)
def alert_events(limit: int = Query(50, ge=1, le=200)):
    return {"events": ALERT_HISTORY[-limit:][::-1]}


def _publish_alert(title: str, body: str, bus_id: str | None = None, route_id: str | None = None,
                   stop_id: str | None = None, crowd_level: str | None = None):
    event = AlertEvent(id=str(uuid.uuid4()), title=title, body=body, busId=bus_id,
                       routeId=route_id, stopId=stop_id, crowdLevel=crowd_level,
                       createdAt=datetime.now(timezone.utc))
    ALERT_HISTORY.append(event)
    if len(ALERT_HISTORY) > 500:
        del ALERT_HISTORY[:-500]
    _schedule_publish({"type": "alert", **event.model_dump(mode="json")})
    # Production FCM delivery is intentionally adapter-backed; this dev build keeps
    # device tokens registered so an FCM provider can be swapped in without changing API contracts.


def _evaluate_alerts(bus_id: str):
    if bus_id not in STATE.trackers:
        return
    live = _live_bus(bus_id)
    route_id = VEHICLE_ROUTES.get(bus_id)
    if live.capacity > 0 and (live.currentOccupancy / live.capacity) > settings.high_alert_ratio:
        _publish_alert(
            "High crowd alert",
            f"{bus_id} crowd is HIGH ({live.currentOccupancy}/{live.capacity}, {round(live.crowdPct)}% full).",
            bus_id,
            route_id,
            live.currentStop,
            "HIGH",
        )
    for sub in ALERT_SUBSCRIPTIONS:
        if not sub.get("enabled", True):
            continue
        if sub.get("routeId") and sub["routeId"] != route_id:
            continue
        if sub.get("stopId") and sub["stopId"] != live.currentStop:
            continue
        threshold = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "FULL": 4}[sub.get("crowdThreshold", "MEDIUM")]
        level_rank = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "FULL": 4}.get(live.crowdLevel, 4)
        if level_rank <= threshold:
            _publish_alert("Less crowded bus is arriving", f"{bus_id} is {live.crowdLabel.lower()} ({round(live.crowdPct)}% full).",
                           bus_id, route_id, live.currentStop, live.crowdLevel)
            break



@app.get("/v1/stream")
async def stream():
    q: asyncio.Queue = asyncio.Queue(maxsize=100)
    EVENT_QUEUES.add(q)

    async def generator():
        try:
            yield ": connected\n\n"
            while True:
                try:
                    message = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"event: {message.get('type', 'update')}\ndata: {json.dumps(message, default=str)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            EVENT_QUEUES.discard(q)

    return StreamingResponse(generator(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"})


def _seed_demo_bus(vehicle_id: str, route_id: str, direction: int, stop_id: str, trip_id: str | None = None) -> None:
    path = ROUTES[route_id] if direction == 1 else list(reversed(ROUTES[route_id]))
    stop_seq = path.index(stop_id) + 1
    now = datetime.now(timezone.utc)
    stop_info = DEMO_STOPS[stop_id]
    event = ETMEvent(
        event_id=str(uuid.uuid4()),
        device_id=f"ADMIN-{vehicle_id}",
        vehicle_id=vehicle_id,
        route_id=route_id,
        trip_id=trip_id or f"ADMIN-TRIP-{vehicle_id}-{uuid.uuid4().hex[:6]}",
        stop_id=stop_id,
        stop_seq=stop_seq,
        direction=direction,
        ts=now,
        ticket_mode="OD",
        boardings=0,
        alightings=None,
        tickets=[],
        lat=stop_info["lat"],
        lon=stop_info["lon"],
        device_battery=100,
        sent_at=now,
        signature="DEV",
    )
    _sign_etm_event(event)
    STATE.last_stop_seq.pop((vehicle_id, route_id), None)
    apply_etm(STATE, event)
    STATE.bus_directions[vehicle_id] = direction
    gps_event = GPSIngest(
        event_id=str(uuid.uuid4()),
        vehicle_id=vehicle_id,
        route_id=route_id,
        direction=direction,
        ts=now,
        lat=stop_info["lat"],
        lon=stop_info["lon"],
        speed_kph=0.0,
        signature="DEV",
    )
    STATE.gps[vehicle_id] = gps_event
    _schedule_publish({"type": "gps", **gps_event.model_dump(mode="json")})


@app.post("/v1/admin/login", response_model=AdminLoginResponse)
def admin_login(req: AdminLoginRequest):
    user_ok = hmac.compare_digest(req.username, settings.admin_username)
    pass_ok = hmac.compare_digest(req.password, settings.admin_password)
    if not (user_ok and pass_ok):
        raise HTTPException(401, "Invalid admin ID or password")
    token = secrets.token_urlsafe(32)
    ADMIN_TOKENS.add(token)
    return AdminLoginResponse(authenticated=True, token=token, username=settings.admin_username)


@app.post("/v1/admin/logout", response_model=dict)
def admin_logout(x_admin_token: str | None = Header(default=None)):
    if x_admin_token:
        ADMIN_TOKENS.discard(x_admin_token)
    return {"loggedOut": True}


@app.get("/v1/admin/overview", response_model=AdminOverviewResponse, dependencies=[Depends(admin_auth)])
def admin_overview():
    with ETM_LOCK:
        buses: list[ETMContextBus] = []
        total_occ = 0
        total_cap = 0
        high_crowd = 0
        for spec in DEMO_FLEET:
            vid = spec.vehicle_id
            if vid in STATE.latest_etm and vid in STATE.trackers:
                bus_ctx = _build_etm_context_bus(vid)
                buses.append(bus_ctx)
                total_occ += bus_ctx.occupancy
                total_cap += bus_ctx.capacity
                if bus_ctx.capacity > 0 and (bus_ctx.occupancy / bus_ctx.capacity) > settings.high_alert_ratio:
                    high_crowd += 1
            else:
                path = ROUTES[spec.route_id] if spec.direction == 1 else list(reversed(ROUTES[spec.route_id]))
                start_stop = path[min(spec.start_index, len(path) - 1)]
                stops = [{"stopId": sid, "name": DEMO_STOPS[sid]["name"], "sequence": i + 1} for i, sid in enumerate(path)]
                buses.append(
                    ETMContextBus(
                        vehicleId=vid,
                        routeId=spec.route_id,
                        routeName=ROUTE_NAMES[spec.route_id],
                        direction=spec.direction,
                        currentStopId=start_stop,
                        currentStopName=DEMO_STOPS[start_stop]["name"],
                        stopSeq=path.index(start_stop) + 1,
                        tripId="UNSTARTED",
                        occupancy=0,
                        capacity=spec.capacity,
                        stopMode=ETM_STOP_MODES.get(vid, "AUTO"),
                        stops=stops,
                    )
                )
                total_cap += spec.capacity
        active_count = sum(1 for spec in DEMO_FLEET if spec.vehicle_id in STATE.latest_etm)
        return AdminOverviewResponse(
            activeBuses=active_count,
            totalBuses=len(DEMO_FLEET),
            totalOccupancy=total_occ,
            totalCapacity=total_cap,
            highCrowdCount=high_crowd,
            alertsCount=len(ALERT_HISTORY),
            rejectedCount=len(STATE.rejected),
            buses=buses,
        )


@app.post("/v1/admin/buses/{vehicle_id}/position", response_model=ETMContextBus, dependencies=[Depends(admin_auth)])
def admin_set_bus_position(vehicle_id: str, req: AdminBusPositionRequest):
    route_id = VEHICLE_ROUTES.get(vehicle_id)
    if not route_id:
        raise HTTPException(404, "unknown vehicle")
    with ETM_LOCK:
        latest = STATE.latest_etm.get(vehicle_id)
        direction = req.direction if req.direction is not None else (latest.direction if latest else next(b.direction for b in DEMO_FLEET if b.vehicle_id == vehicle_id))
        path = ROUTES[route_id] if direction == 1 else list(reversed(ROUTES[route_id]))
        if req.stop_id not in path:
            raise HTTPException(422, "selected stop is not on this bus route")
        if req.stop_mode is not None:
            ETM_STOP_MODES[vehicle_id] = req.stop_mode
        if req.reset_occupancy:
            STATE.trackers.pop(vehicle_id, None)
            if latest:
                STATE.od_ledger.pop((vehicle_id, latest.trip_id), None)
                STATE.seen_od_ticket_hashes.pop((vehicle_id, latest.trip_id), None)
        _seed_demo_bus(vehicle_id, route_id, direction, req.stop_id, latest.trip_id if latest else None)
        return _build_etm_context_bus(vehicle_id)


@app.post("/v1/admin/buses/{vehicle_id}/occupancy", response_model=ETMContextBus, dependencies=[Depends(admin_auth)])
def admin_set_bus_occupancy(vehicle_id: str, req: AdminBusOccupancyRequest):
    route_id = VEHICLE_ROUTES.get(vehicle_id)
    if not route_id:
        raise HTTPException(404, "unknown vehicle")
    with ETM_LOCK:
        if vehicle_id not in STATE.latest_etm:
            spec = next(b for b in DEMO_FLEET if b.vehicle_id == vehicle_id)
            path = ROUTES[route_id] if spec.direction == 1 else list(reversed(ROUTES[route_id]))
            _seed_demo_bus(vehicle_id, route_id, spec.direction, path[min(spec.start_index, len(path) - 1)])
        latest = STATE.latest_etm[vehicle_id]
        tracker = STATE.tracker_for(vehicle_id)
        tracker.occupancy = req.occupancy
        manifest_key = (vehicle_id, latest.trip_id)
        if req.occupancy == 0:
            STATE.od_ledger[manifest_key] = []
        else:
            from domain.od_ledger import PassengerJourney
            direction = STATE.bus_directions.get(vehicle_id, latest.direction)
            path = ROUTES[route_id] if direction == 1 else list(reversed(ROUTES[route_id]))
            STATE.od_ledger[manifest_key] = [
                PassengerJourney(
                    ticket_hash=f"admin-adjust-{uuid.uuid4().hex[:8]}",
                    from_stop_id=latest.stop_id,
                    to_stop_id=path[-1],
                    passengers=req.occupancy,
                    boarded_at=datetime.now(timezone.utc),
                )
            ]
        _evaluate_alerts(vehicle_id)
        return _build_etm_context_bus(vehicle_id)


@app.post("/v1/admin/reset", response_model=AdminOverviewResponse, dependencies=[Depends(admin_auth)])
def admin_reset_emulator(req: AdminResetRequest):
    with ETM_LOCK:
        ETM_STOP_MODES.clear()
        STATE.trackers.clear()
        STATE.accepted_event_ids.clear()
        STATE.rejected.clear()
        STATE.gps.clear()
        STATE.bus_directions.clear()
        STATE.lifecycle.clear()
        STATE.last_stop_seq.clear()
        STATE.last_event_ts.clear()
        STATE.readings.clear()
        STATE.od_ledger.clear()
        STATE.seen_od_ticket_hashes.clear()
        STATE.latest_etm.clear()
        STATE.latest_reading.clear()
        ALERT_HISTORY.clear()
        if req.reseed_demo:
            for spec in DEMO_FLEET:
                path = ROUTES[spec.route_id] if spec.direction == 1 else list(reversed(ROUTES[spec.route_id]))
                start_stop = path[min(spec.start_index, len(path) - 1)]
                _seed_demo_bus(spec.vehicle_id, spec.route_id, spec.direction, start_stop)
    return admin_overview()


@app.post("/v1/admin/alerts/clear", response_model=dict, dependencies=[Depends(admin_auth)])
def admin_clear_alerts():
    ALERT_HISTORY.clear()
    return {"cleared": True}
