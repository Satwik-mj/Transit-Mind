from simulator.history import generate_history
import argparse

p=argparse.ArgumentParser(description="Generate synthetic TransitMind history")
p.add_argument("--days", type=int, default=90)
p.add_argument("--output", default="simulator/data/history.csv")
p.add_argument("--seed", type=int, default=42)
a=p.parse_args()
print(f"generated {generate_history(a.days, a.output, a.seed)} rows -> {a.output}")
