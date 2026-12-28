"""Export a synthetic pilot JSON file without touching any database."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from app.markets.calendars import CALENDARS
from app.markets.data.synthetic import SEED, generate_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate fictional India equity data for development.")
    parser.add_argument("--count", type=int, default=20, choices=range(20, 501))
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=Path, default=Path("data/synthetic-pilot.json"))
    args = parser.parse_args()
    end = CALENDARS["XNSE"].last_complete_session()
    start = end - timedelta(days=1830)
    dataset = generate_dataset(start, end, count=args.count, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dataset, indent=2), encoding="utf-8")
    print(f"SIMULATED DATA: wrote {len(dataset['companies'])} fictional companies to {args.output}")
    print(f"Seed={args.seed}; range={start.isoformat()}..{end.isoformat()}; no database was modified.")


if __name__ == "__main__":
    main()
