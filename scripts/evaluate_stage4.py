from __future__ import annotations
import argparse, json
from domain.evaluation import evaluate_history
from domain.history import HistoryStore


def main():
    p = argparse.ArgumentParser(description="Evaluate TransitMind Stage 4 baseline on a time-based holdout")
    p.add_argument("--history", default="simulator/data/history.csv")
    p.add_argument("--test-fraction", type=float, default=0.20)
    p.add_argument("--output", default="simulator/data/stage4_evaluation.json")
    args = p.parse_args()
    store = HistoryStore.from_csv(args.history)
    report = evaluate_history(store.rows, test_fraction=args.test_fraction)
    with open(args.output, "w", encoding="utf-8") as fh:
        json.dump(report.to_dict(), fh, indent=2)
    print(json.dumps(report.to_dict(), indent=2))

if __name__ == "__main__":
    main()
