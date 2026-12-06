from __future__ import annotations

from collections import Counter
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .network import built_in_demo
from .engine import Simulator
from .transport import HttpTransport
from .faults import FaultConfig

app = FastAPI(title="TransitMind ETM Simulator Control Panel")
sim = Simulator(built_in_demo(), HttpTransport("http://localhost:8000"), speed=10, faults=FaultConfig())


class SpeedRequest(BaseModel):
    speed: float = Field(ge=0.1, le=500)


class JumpRequest(BaseModel):
    seconds: float = Field(ge=0, le=86400)


class FaultRequest(BaseModel):
    name: str
    enabled: bool = True
    value: float = Field(default=0.25, ge=0, le=1)


@app.get("/status")
def status():
    return {
        "running": sim.running,
        "paused": sim.clock.paused,
        "simTime": sim.clock.current.isoformat(),
        "speed": sim.clock.speed,
        "events": len(sim.event_log),
        "groundTruthRows": len(sim.ground_truth),
        "scenario": sim.scenario.name,
        "city": sim.scenario.city,
    }


@app.post("/start")
async def start():
    if not sim.running:
        import asyncio
        asyncio.create_task(sim.run(3600))
    return {"started": True}


@app.post("/stop")
def stop():
    sim.stop()
    return {"stopped": True}


@app.post("/pause")
def pause():
    sim.pause()
    return {"paused": True}


@app.post("/resume")
def resume():
    sim.resume()
    return {"resumed": True}


@app.post("/speed")
def speed(req: SpeedRequest):
    sim.clock.speed = req.speed
    return {"speed": sim.clock.speed}


@app.post("/jump")
def jump(req: JumpRequest):
    sim.jump(req.seconds)
    return {"simTime": sim.clock.current.isoformat()}


@app.get("/events")
def events():
    return sim.event_log[-80:][::-1]


@app.get("/route")
def route():
    route_data = []
    for route in sim.scenario.routes.values():
        route_data.append({
            "routeId": route.route_id,
            "routeName": route.name,
            "stops": [
                {"id": stop_id, "name": sim.scenario.stops[stop_id].name, "sequence": i + 1}
                for i, stop_id in enumerate(route.stop_ids)
            ],
        })
    return route_data


@app.get("/fleet")
def fleet():
    out = []
    for vehicle in sim.scenario.vehicles:
        route = sim.scenario.routes[vehicle.route_id]
        current_stop_id = route.stop_ids[vehicle.stop_index]
        next_stop_id = route.stop_ids[min(vehicle.stop_index + 1, len(route.stop_ids) - 1)]
        destinations = Counter(str(p["to_stop_id"]) for p in vehicle.onboard_manifest)
        pct = vehicle.onboard / vehicle.capacity * 100 if vehicle.capacity else 0
        level = "LOW" if pct < 60 else "MEDIUM" if pct <= 85 else "HIGH" if pct < 100 else "FULL"
        out.append({
            "vehicleId": vehicle.vehicle_id,
            "routeId": vehicle.route_id,
            "routeName": route.name,
            "currentStop": current_stop_id,
            "currentStopName": sim.scenario.stops[current_stop_id].name,
            "nextStop": next_stop_id,
            "nextStopName": sim.scenario.stops[next_stop_id].name,
            "occupancy": vehicle.onboard,
            "capacity": vehicle.capacity,
            "crowdPct": round(pct, 1),
            "crowdLevel": level,
            "active": vehicle.active,
            "onboardDestinations": dict(destinations),
            "passengersWithTicketDestination": sum(destinations.values()),
        })
    return out


@app.post("/fault")
def fault(req: FaultRequest):
    mapping = {
        "duplicates": "duplicate_rate", "late": "late_rate", "offline": "offline_seconds",
        "gps-drift": "gps_drift_m", "missed-tickets": "missed_ticket_rate",
        "wrong-counts": "wrong_count_rate", "negative": "negative_count_rate",
        "over-capacity": "over_capacity_rate", "clock-skew": "clock_skew_seconds",
        "invalid-signature": "invalid_signature_rate", "network-drops": "network_drop_rate",
        "breakdown": "breakdown_rate", "bunching": "bunching_rate",
    }
    if req.name not in mapping:
        return {"error": "unknown fault"}
    setattr(sim.faults.config, mapping[req.name], req.value if req.enabled else 0)
    return {"fault": req.name, "enabled": req.enabled, "value": getattr(sim.faults.config, mapping[req.name])}


@app.get("/", response_class=HTMLResponse)
def ui():
    return HTMLResponse(r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TransitMind • ETM Simulator</title>
<style>
:root{color-scheme:dark;--bg:#0b1220;--panel:#121d2e;--line:#25334a;--muted:#91a1b8;--text:#edf3fb;--blue:#5ba8ff;--green:#43c99a;--yellow:#e7bd5b;--red:#f07878}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% 0%,#172744 0,transparent 42%),var(--bg);color:var(--text);font:14px/1.45 Inter,ui-sans-serif,system-ui,Segoe UI,sans-serif}
header{padding:26px clamp(18px,4vw,52px);border-bottom:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:18px;flex-wrap:wrap}
.logo{font-size:22px;font-weight:800;letter-spacing:-.5px}.logo span{color:var(--blue)}.sub{color:var(--muted);margin-top:3px}.pill{padding:6px 11px;border:1px solid var(--line);border-radius:999px;color:var(--muted);font-size:12px}
main{max-width:1440px;margin:auto;padding:24px clamp(16px,4vw,52px) 48px}.toolbar,.grid{display:grid;gap:14px}.toolbar{grid-template-columns:1.2fr 1fr 1fr 1fr;align-items:stretch;margin-bottom:18px}.card{background:linear-gradient(180deg,#152238,#111b2c);border:1px solid var(--line);border-radius:16px;padding:17px;min-width:0}.metric{font-size:27px;font-weight:750;letter-spacing:-.8px;margin-top:4px}.muted{color:var(--muted)}.controls{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}button,select{background:#1d304b;color:var(--text);border:1px solid #385273;border-radius:9px;padding:9px 12px;cursor:pointer}button:hover{border-color:var(--blue)}button.primary{background:#1b68bc;border-color:#337fcd}.grid{grid-template-columns:minmax(0,1.5fr) minmax(300px,.9fr)}h2{font-size:16px;margin:0 0 14px;letter-spacing:-.2px}.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;min-width:680px}th,td{text-align:left;padding:12px 10px;border-bottom:1px solid var(--line);white-space:nowrap}th{color:var(--muted);font-weight:550;font-size:12px}td strong{font-weight:700}.progress{height:7px;background:#26364d;border-radius:99px;overflow:hidden;width:110px;margin-top:6px}.progress i{display:block;height:100%;background:var(--blue)}.badge{font-size:11px;border-radius:999px;padding:4px 8px;border:1px solid var(--line)}.LOW{color:var(--green)}.MEDIUM{color:var(--yellow)}.HIGH,.FULL{color:var(--red)}.feed{display:flex;flex-direction:column;gap:10px;max-height:520px;overflow:auto}.event{border:1px solid var(--line);background:#0e1828;border-radius:12px;padding:12px}.event-top{display:flex;justify-content:space-between;gap:12px}.route-list{display:grid;gap:12px}.route{padding:12px;border:1px solid var(--line);border-radius:12px}.stops{display:flex;gap:6px;flex-wrap:wrap;margin-top:9px}.stop{font-size:11px;padding:5px 7px;border-radius:7px;background:#1a2b43;color:#c7d8ec}.dest{font-size:11px;color:var(--muted);margin-top:5px;max-width:230px;white-space:normal}.section{margin-bottom:16px}.notice{margin-top:15px;color:var(--muted);font-size:12px}.bottom{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:16px}.empty{color:var(--muted);padding:18px;text-align:center}
@media(max-width:950px){.toolbar{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}.bottom{grid-template-columns:1fr}}@media(max-width:520px){.toolbar{grid-template-columns:1fr}.metric{font-size:23px}}
</style></head>
<body><header><div><div class="logo">Transit<span>Mind</span></div><div class="sub">ETM simulator · Kolkata demo route · origin–destination occupancy</div></div><div class="pill" id="connection">Connecting to simulator…</div></header>
<main>
<section class="toolbar">
 <div class="card"><div class="muted">Simulator status</div><div class="metric" id="runState">Stopped</div><div class="sub" id="simTime">Waiting for simulation</div></div>
 <div class="card"><div class="muted">Simulation speed</div><div class="metric" id="speedValue">10×</div><div class="controls"><select id="speedSelect" onchange="setSpeed(this.value)"><option value="1">1×</option><option value="5">5×</option><option value="10" selected>10×</option><option value="30">30×</option><option value="60">60×</option></select></div></div>
 <div class="card"><div class="muted">ETM events sent</div><div class="metric" id="eventCount">0</div><div class="sub" id="groundTruth">0 occupancy samples</div></div>
 <div class="card"><div class="muted">Simulation controls</div><div class="controls"><button class="primary" onclick="post('/start')">Start</button><button onclick="post('/pause')">Pause</button><button onclick="post('/resume')">Resume</button><button onclick="post('/stop')">Stop</button></div></div>
</section>
<section class="grid">
 <div class="card"><h2>Live fleet</h2><div class="table-wrap"><table><thead><tr><th>Bus</th><th>Route / position</th><th>Load</th><th>Crowd</th><th>Onboard ticket destinations</th></tr></thead><tbody id="fleet"><tr><td colspan="5" class="empty">Waiting for simulator…</td></tr></tbody></table></div><div class="notice">The simulator sends an ETM stop update at every stop, including stops where zero tickets are issued. Ticket destinations determine alighting.</div></div>
 <div class="card"><h2>Configured routes</h2><div class="route-list" id="routes"></div></div>
</section>
<section class="bottom">
 <div class="card"><h2>Latest ETM events</h2><div class="feed" id="events"><div class="empty">No events yet</div></div></div>
 <div class="card"><h2>What the ledger calculates</h2><div class="muted">For each bus trip:</div><div style="font-size:16px;font-weight:700;margin:12px 0">Occupancy = previous occupancy − passengers whose ticket destination is this stop + new ticketed boardings</div><div class="muted">Each ticket contains a boarding stop, destination stop, fare type, and passenger count. The backend rejects a batch when ticket passenger totals do not match ETM boardings, a destination is not later on the route, or capacity would be exceeded.</div><div class="notice">Current-load counts follow the declared simulator ticket assumption. Future passenger arrivals are forecast separately using historical route/stop patterns.</div></div>
</section></main>
<script>
async function get(path){const r=await fetch(path);if(!r.ok)throw new Error(r.status);return r.json()}
async function post(path,body={}){await fetch(path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});refresh()}
async function setSpeed(v){await post('/speed',{speed:Number(v)})}
function esc(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function renderFleet(rows){document.getElementById('fleet').innerHTML=rows.map(b=>`<tr><td><strong>${esc(b.vehicleId)}</strong><div class="muted">${b.active?'Active':'Inactive'}</div></td><td>${esc(b.currentStopName)} → ${esc(b.nextStopName)}<div class="muted">${esc(b.routeName)}</div></td><td>${b.occupancy}/${b.capacity}<div class="progress"><i style="width:${Math.min(100,b.crowdPct)}%"></i></div><span class="muted">${b.crowdPct}%</span></td><td><span class="badge ${esc(b.crowdLevel)}">${esc(b.crowdLevel)}</span></td><td><div class="dest">${Object.entries(b.onboardDestinations).map(([s,n])=>`${esc(s)}: ${n}`).join(' · ')||'No passengers onboard'}</div></td></tr>`).join('')||'<tr><td colspan="5" class="empty">No active bus readings yet</td></tr>'}
function renderRoutes(rows){document.getElementById('routes').innerHTML=rows.map(r=>`<div class="route"><strong>${esc(r.routeId)} · ${esc(r.routeName)}</strong><div class="stops">${r.stops.map(s=>`<span class="stop">${s.sequence}. ${esc(s.name)}</span>`).join('')}</div></div>`).join('')}
function renderEvents(rows){document.getElementById('events').innerHTML=rows.filter(e=>e.kind==='ETM').slice(0,24).map(e=>{const p=e.payload||{};const tickets=(p.tickets||[]).map(t=>`${t.from_stop_id||p.stop_id} → ${t.to_stop_id} (${t.passengers})`).join('<br>')||'No new tickets at this stop';return `<div class="event"><div class="event-top"><strong>${esc(e.vehicle)} · ${esc(p.stop_id||'')}</strong><span class="muted">${esc(e.ok===true?'Accepted':e.ok===false?'Rejected':'Sent')}</span></div><div class="muted">${esc(e.time)}</div><div style="margin-top:7px">Boardings: ${p.boardings??0} · Event sequence: ${p.stop_seq??'—'}</div><div class="dest">${tickets}</div></div>`}).join('')||'<div class="empty">No ETM events yet</div>'}
async function refresh(){try{const [s,f,e,r]=await Promise.all([get('/status'),get('/fleet'),get('/events'),get('/route')]);document.getElementById('connection').textContent='Simulator connected';document.getElementById('runState').textContent=s.running?(s.paused?'Paused':'Running'):'Stopped';document.getElementById('simTime').textContent=new Date(s.simTime).toLocaleString();document.getElementById('speedValue').textContent=s.speed+'×';document.getElementById('eventCount').textContent=s.events;document.getElementById('groundTruth').textContent=s.groundTruthRows+' occupancy samples';document.getElementById('speedSelect').value=String(s.speed);renderFleet(f);renderEvents(e);renderRoutes(r)}catch(err){document.getElementById('connection').textContent='Simulator unavailable'}}
setInterval(refresh,1000);refresh();
</script></body></html>''')
