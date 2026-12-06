from __future__ import annotations
import argparse, asyncio, json
from .demand import DemandContext
from .engine import Simulator
from .faults import FaultConfig
from .history import generate_history
from .network import built_in_demo, load_scenario
from .transport import HttpTransport, MqttTransport

def main():
    p=argparse.ArgumentParser(prog="sim")
    sub=p.add_subparsers(dest="cmd", required=True)
    run=sub.add_parser("run"); run.add_argument("scenario", nargs="?", default=None); run.add_argument("--fault-config", default="simulator/data/faults.json"); run.add_argument("--server", default="http://localhost:8000"); run.add_argument("--speed", type=float, default=None); run.add_argument("--duration", type=float, default=60); run.add_argument("--interactive-etm", action="store_true", help="disable synthetic passenger demand; passengers board only when tickets are issued from an ETM"); run.add_argument("--transport", choices=["http","mqtt"], default="http"); run.add_argument("--mqtt-broker", default="localhost"); run.add_argument("--api-key", default=""); run.add_argument("--ground-truth", default="simulator/data/ground_truth.csv"); run.add_argument("--rain", action="store_true"); run.add_argument("--festival", action="store_true"); run.add_argument("--exam-day", action="store_true"); run.add_argument("--special-event", action="store_true")
    hist=sub.add_parser("history"); hist.add_argument("--days", type=int, default=90); hist.add_argument("--output", default="simulator/data/history.csv")
    replay=sub.add_parser("replay"); replay.add_argument("file"); replay.add_argument("--server", default="http://localhost:8000"); replay.add_argument("--speed", type=float, default=1.0); replay.add_argument("--api-key", default="")
    fault=sub.add_parser("fault"); fault.add_argument("action", choices=["enable","disable"]); fault.add_argument("name", choices=["duplicates","late","offline","gps-drift","missed-tickets","wrong-counts","negative","over-capacity","clock-skew","invalid-signature","network-drops","breakdown","bunching"]); fault.add_argument("--rate", type=float, default=0.25); fault.add_argument("--state", default="simulator/data/faults.json")
    args=p.parse_args()
    if args.cmd=="history":
        print(f"generated {generate_history(args.days,args.output)} rows -> {args.output}"); return
    if args.cmd=="replay":
        asyncio.run(replay_events(args.file, args.server, args.api_key, args.speed)); return
    if args.cmd=="fault":
        state={}
        import os
        if os.path.exists(args.state):
            state=json.loads(open(args.state, encoding="utf-8").read())
        fields={"duplicates":"duplicate_rate","late":"late_rate","offline":"offline_seconds","gps-drift":"gps_drift_m","missed-tickets":"missed_ticket_rate","wrong-counts":"wrong_count_rate","negative":"negative_count_rate","over-capacity":"over_capacity_rate","clock-skew":"clock_skew_seconds","invalid-signature":"invalid_signature_rate","network-drops":"network_drop_rate","breakdown":"breakdown_rate","bunching":"bunching_rate"}
        field=fields[args.name]
        state[field]=args.rate if args.action=="enable" else 0
        import os; os.makedirs(os.path.dirname(args.state) or ".", exist_ok=True)
        open(args.state,"w",encoding="utf-8").write(json.dumps(state,indent=2))
        print(f"{args.action}d fault '{args.name}' -> {state[field]}"); return
    scenario=load_scenario(args.scenario) if args.scenario else built_in_demo()
    fault_data={}
    import os
    if os.path.exists(args.fault_config): fault_data=json.loads(open(args.fault_config, encoding="utf-8").read())
    faults=FaultConfig(**fault_data)
    mapping={"duplicates":"duplicate_rate","late":"late_rate","gps-drift":"gps_drift_m","missed-tickets":"missed_ticket_rate","wrong-counts":"wrong_count_rate","negative":"negative_count_rate","over-capacity":"over_capacity_rate","clock-skew":"clock_skew_seconds","invalid-signature":"invalid_signature_rate","network-drops":"network_drop_rate","breakdown":"breakdown_rate","bunching":"bunching_rate"}
    # CLI keeps fault toggles simple; scenario files can provide detailed rates.
    if args.transport=="mqtt": transport=MqttTransport(args.mqtt_broker)
    else: transport=HttpTransport(args.server,args.api_key)
    context=DemandContext(weather="rain" if args.rain else "clear", festival=args.festival, exam_day=args.exam_day, special_event=args.special_event)
    # Interactive ticket sales need human-scale dwell time. The demo scenario is
    # configured at 60x for unattended data generation; use 1x unless explicitly
    # overridden when the conductor is expected to issue tickets.
    sim_speed = resolve_speed(scenario.speed_multiplier, args.speed, args.interactive_etm)
    sim=Simulator(scenario,transport,sim_speed,faults,context,interactive_etm=args.interactive_etm)
    asyncio.run(run_and_close(sim, transport, args.duration, args.ground_truth))

def resolve_speed(scenario_speed: float, requested_speed: float | None, interactive_etm: bool) -> float:
    """Use human-scale movement for conductor-operated ETM sessions by default."""
    if requested_speed is not None:
        return requested_speed
    return 1.0 if interactive_etm else scenario_speed


async def replay_events(path, server, api_key, speed):
    import json
    from datetime import datetime
    transport=HttpTransport(server, api_key)
    previous=None
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                row=json.loads(line); payload=row.get("payload")
                if not isinstance(payload,dict) or "event_id" not in payload: continue
                current=datetime.fromisoformat(payload["ts"].replace("Z","+00:00"))
                if previous is not None:
                    delay=max(0,(current-previous).total_seconds()/max(speed,0.01))
                    await asyncio.sleep(min(delay,5))
                await transport.send("/v1/ingest/etm-events", payload)
                previous=current
    finally:
        await transport.close()

async def run_and_close(sim, transport, duration, ground_truth):
    try:
        await sim.run(duration); sim.write_ground_truth(ground_truth); sim.write_event_log("simulator/data/events.jsonl")
        print(f"simulation complete: {len(sim.event_log)} log entries, {len(sim.ground_truth)} ground-truth rows")
    finally:
        await transport.close()

if __name__ == "__main__":
    main()
