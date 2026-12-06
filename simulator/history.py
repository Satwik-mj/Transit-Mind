from __future__ import annotations
import csv, math, random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .network import built_in_demo


def generate_history(days: int, output: str, seed: int = 42):
    """Generate clearly synthetic occupancy + delay history for Stage 4 demos/evaluation."""
    scenario = built_in_demo(); rng = random.Random(seed)
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    rows=[]
    for d in range(days):
        day = start + timedelta(days=d)
        day_type = "weekend" if day.weekday() >= 5 else "weekday"
        for route in scenario.routes.values():
            for stop_pos, stop_id in enumerate(route.stop_ids):
                for hour in range(24):
                    base = 0.12 if hour < 6 else (0.68 if 7 <= hour <= 9 else (0.58 if 17 <= hour <= 19 else 0.28))
                    base *= 1.15 if day_type == "weekday" else 0.75
                    base *= 1.25 if stop_pos in {0, 4} else 1.0
                    weather = "rain" if rng.random() < 0.12 else "clear"
                    festival = int(rng.random() < 0.03)
                    exam = int(rng.random() < 0.04 and day_type == "weekday")
                    if weather == "rain": base *= 1.20
                    if festival: base *= 1.30
                    if exam: base *= 1.12
                    capacity = 40 if route.route_id != "R3" else 50
                    occupancy = max(0, min(capacity, round(capacity * base + rng.gauss(0, 2))))
                    delay_seconds = max(0.0, rng.gauss(55 if 7 <= hour <= 9 or 17 <= hour <= 19 else 20, 25))
                    scheduled_travel_min = 2.4 + stop_pos * 0.03
                    actual_travel_min = scheduled_travel_min + delay_seconds / 60.0 + rng.gauss(0, 0.12)
                    rows.append({
                        "date": day.date().isoformat(), "hour": hour, "day_type": day_type,
                        "route_id": route.route_id, "stop_id": stop_id, "weather": weather,
                        "festival": festival, "exam": exam, "occupancy": occupancy, "capacity": capacity,
                        "delay_seconds": round(delay_seconds, 2),
                        "scheduled_travel_min": round(scheduled_travel_min, 3),
                        "actual_travel_min": round(max(0.1, actual_travel_min), 3),
                    })
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0].keys())); writer.writeheader(); writer.writerows(rows)
    parquet = str(Path(output).with_suffix(".parquet"))
    try:
        import pandas as pd
        pd.DataFrame(rows).to_parquet(parquet, index=False)
    except Exception:
        parquet = ""
    return len(rows)
