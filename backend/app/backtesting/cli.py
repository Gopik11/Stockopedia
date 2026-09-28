"""Standalone walk-forward backtesting CLI (run from the `backend/` directory):

    python -m app.backtesting.cli run
    python -m app.backtesting.cli run --symbols AAPL,MSFT --model random_forest
    python -m app.backtesting.cli run --output backtest_results.json

Reads directly from the database — no running backend/HTTP server required
(unlike `app.live_data.cli`, which needs a live server to POST/GET through).
Requires real ingested `PriceHistory` for whatever symbols are tested; run
`python -m app.live_data.cli ingest_all` first if you haven't.
"""

import pathlib
import sys

_BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

import argparse  # noqa: E402
import json  # noqa: E402

from app.backtesting.repository import BacktestRepository  # noqa: E402
from app.backtesting.walk_forward import backtest_ml_direction_signal  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.live_data.tickers import TICKER_UNIVERSE  # noqa: E402


def cmd_run(args: argparse.Namespace) -> None:
    symbols = args.symbols.split(",") if args.symbols else TICKER_UNIVERSE

    db = SessionLocal()
    try:
        repository = BacktestRepository(db)
        results = []
        for symbol in symbols:
            result = backtest_ml_direction_signal(
                db, symbol, model_type=args.model, fee_bps=args.fee_bps, slippage_bps=args.slippage_bps
            )
            repository.upsert(symbol=symbol, model_type=args.model, result=result)
            results.append(result)
    finally:
        db.close()

    print("\n=== Walk-Forward ML Signal Backtest ===")
    print(f"Model: {args.model}\n")
    for result in results:
        if result["sample_size"] == 0:
            print(f"{result['symbol']}: SKIPPED — {result['reason']}\n")
            continue

        print(
            f"{result['symbol']}: {result['sample_size']} day(s) tested "
            f"({result['date_range']['start']} -> {result['date_range']['end']})"
        )
        print(
            f"  Hit rate: {result['hit_rate']:.1%}  "
            f"(vs. always-predict-up baseline {result['baseline_always_up_hit_rate']:.1%}, vs. random 50.0%)"
        )
        print(
            f"  Beats always-up baseline: {result['beats_always_up_baseline']}   "
            f"Beats random baseline: {result['beats_random_baseline']}"
        )
        if result["precision"] is not None:
            print(f"  Precision: {result['precision']:.1%}   Recall: {result['recall']:.1%}")
        print(
            f"  Mean daily strategy return: {result['mean_daily_strategy_return']:+.4%}   "
            f"vs. buy-and-hold: {result['mean_daily_buy_and_hold_return']:+.4%}"
        )
        if result.get("fee_bps") or result.get("slippage_bps"):
            print(
                f"  Net of {result['fee_bps']:.1f} fee bps + {result['slippage_bps']:.1f} slippage bps, "
                f"{result['num_trades']} trade(s): {result['mean_daily_strategy_return_net_of_costs']:+.4%}"
            )
        print()

    print(f"Results for {len(results)} symbol(s) saved to the backtest_results table (visible at GET /backtesting/results).")

    tested = [r for r in results if r["sample_size"] > 0]
    if tested:
        beat_count = sum(1 for r in tested if r["beats_random_baseline"])
        print(f"Summary: beat the random baseline on {beat_count}/{len(tested)} tested symbol(s).")
        print(
            "This is a real walk-forward backtest against ingested price history, but it is still "
            "one model, one feature set, and (typically) a modest sample size — treat it as a "
            "sanity check, not proof of a tradeable edge."
        )

    if args.output:
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\nFull results written to {args.output}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="StockNova walk-forward signal backtesting CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a walk-forward ML direction-signal backtest")
    run_parser.add_argument(
        "--symbols", default=None, help="Comma-separated symbols (default: the live_data ticker universe)"
    )
    run_parser.add_argument(
        "--model", default="gradient_boosting", choices=["gradient_boosting", "random_forest"]
    )
    run_parser.add_argument("--output", default=None, help="Optional path to write full JSON results")
    run_parser.add_argument(
        "--fee-bps", type=float, default=0.0, dest="fee_bps", help="Per-trade fee in basis points (5.0 = 0.05%%)"
    )
    run_parser.add_argument(
        "--slippage-bps",
        type=float,
        default=0.0,
        dest="slippage_bps",
        help="Per-trade slippage in basis points (5.0 = 0.05%%)",
    )
    run_parser.set_defaults(func=cmd_run)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
