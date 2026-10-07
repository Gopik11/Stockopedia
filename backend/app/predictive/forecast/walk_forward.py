"""Walk-forward evaluation and the rule that decides which model ships.

Monthly test blocks; for each month the models are fit only on rows whose
label was already known on the month's first trading day (purged expanding
window: a training row at date t with horizon h needs t+h <= month start), so
no test-month information and no overlapping label leaks into training.

Feature rows are sampled every SAMPLE_EVERY trading days to keep fits small.
Costs: COST_BPS_PER_SIDE per trade side with full turnover at each monthly
rebalance — 4 sides (40 bps) per long-short rebalance, 2 sides (20 bps) for
long-only.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.predictive.forecast.features import classify
from app.predictive.forecast.models import BASELINES, MODEL_CLASSES, PRIMARY, direction, predicted_class

SAMPLE_EVERY = 5
MIN_TRAIN_DAYS = 3 * 252
MIN_TRAIN_ROWS = 200
COST_BPS_PER_SIDE = 10.0
EDGE_MARGIN = 0.02  # "within 2 points of the baseline" = no measured edge
COIN_FLIP = 0.5


@dataclass
class WalkForwardResult:
    horizon: int
    metrics: dict[str, dict]
    shipped: str
    measured_edge: bool
    reason: str
    test_start: str | None
    test_end: str | None
    months: int
    splits: list[dict] = field(default_factory=list)  # (train_end_label, test_month) audit trail


def sample_dates(calendar: pd.DatetimeIndex, every: int = SAMPLE_EVERY) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(sorted(calendar))[::every]


def _tail_mean(values: np.ndarray) -> float:
    return float(np.mean(values)) if len(values) else float("nan")


def _portfolio_returns(frame: pd.DataFrame) -> tuple[float | None, float | None]:
    """Top-minus-bottom decile and top-decile excess at one rebalance date,
    net of costs. None when the model doesn't rank (flat baseline)."""
    ranked = frame.dropna(subset=["rank_score"])
    if len(ranked) < 2:
        return None, None
    ranked = ranked.sort_values("rank_score")
    k = max(1, len(ranked) // 10)
    bottom = ranked["actual"].to_numpy()[:k]
    top = ranked["actual"].to_numpy()[-k:]
    cost = COST_BPS_PER_SIDE / 10_000
    long_short = _tail_mean(top) - _tail_mean(bottom) - 4 * cost
    long_only = _tail_mean(top) - 2 * cost
    return long_short, long_only


def score_metrics(name: str, preds: pd.DataFrame, horizon: int) -> dict:
    """`preds` has model outputs plus `actual`, `date`, `direction`."""
    if preds.empty:
        return {"n_test": 0}
    actual = preds["actual"].to_numpy()
    actual_class = np.array([classify(value, horizon) for value in actual])
    hit_rate = float(np.mean(preds["predicted_class"].to_numpy() == actual_class))
    non_flat = actual_class != "flat"
    if name == "flat":
        sign_hit = COIN_FLIP
    elif non_flat.any():
        sign_hit = float(np.mean(preds["direction"].to_numpy()[non_flat] == np.sign(actual[non_flat])))
    else:
        sign_hit = None

    long_short, long_only = [], []
    for _date, group in preds.groupby("rebalance"):
        ls, lo = _portfolio_returns(group)
        if ls is not None:
            long_short.append(ls)
            long_only.append(lo)
    return {
        "n_test": int(len(preds)),
        "mae": float(np.mean(np.abs(preds["expected_excess"].to_numpy() - actual))),
        "hit_rate": hit_rate,
        "sign_hit_rate": sign_hit,
        "flat_share": float(np.mean(~non_flat)),
        "long_short_net_mean": float(np.mean(long_short)) if long_short else None,
        "long_only_net_mean": float(np.mean(long_only)) if long_only else None,
        "rebalances": len(long_short),
    }


def choose_shipped(metrics: dict[str, dict]) -> tuple[str, bool, str]:
    """(shipped model, measured edge?, reason)."""
    momentum_hit = (metrics.get("momentum") or {}).get("sign_hit_rate") or 0.0
    flat_mae = (metrics.get("flat") or {}).get("mae")
    candidates = [m for m in PRIMARY if (metrics.get(m) or {}).get("sign_hit_rate") is not None]
    if candidates:
        best = max(candidates, key=lambda m: metrics[m]["sign_hit_rate"])
        bar = max(COIN_FLIP, momentum_hit)
        beats_hit = metrics[best]["sign_hit_rate"] > bar + EDGE_MARGIN
        beats_mae = flat_mae is None or metrics[best]["mae"] <= flat_mae
        if beats_hit and beats_mae:
            return best, True, (
                f"{best} beat coin-flip and momentum by more than {EDGE_MARGIN:.0%} on sign hit rate "
                "out of sample, with MAE no worse than the flat baseline"
            )
    if momentum_hit > COIN_FLIP + EDGE_MARGIN:
        return "momentum", True, (
            "No model beat Baseline B (12-1 momentum) out of sample by more than "
            f"{EDGE_MARGIN:.0%}; the momentum baseline ships"
        )
    return "flat", False, "Neither the models nor the momentum baseline beat a coin flip out of sample; no measured edge"


def run_walk_forward(
    panel: pd.DataFrame,
    calendar: pd.DatetimeIndex,
    horizon: int,
    models: tuple[str, ...] = BASELINES + PRIMARY,
    min_train_days: int | None = None,
    sample_every: int | None = None,
) -> WalkForwardResult:
    min_train_days = MIN_TRAIN_DAYS if min_train_days is None else min_train_days
    sample_every = SAMPLE_EVERY if sample_every is None else sample_every
    target, label_end = f"excess_{horizon}d", f"label_end_{horizon}d"
    calendar = pd.DatetimeIndex(sorted(calendar))
    sampled_dates = set(sample_dates(calendar, sample_every))
    rows = panel[panel["date"].isin(sampled_dates)].dropna(subset=[target, label_end]).copy()
    rows["date"] = pd.to_datetime(rows["date"])
    rows[label_end] = pd.to_datetime(rows[label_end])
    if rows.empty:
        return WalkForwardResult(horizon, {m: {"n_test": 0} for m in models}, "flat", False,
                                 "Not enough history for a walk-forward", None, None, 0)

    first_date = rows["date"].min()
    first_index = calendar.searchsorted(first_date)
    earliest_test = calendar[min(len(calendar) - 1, first_index + min_train_days)]
    rows["month"] = rows["date"].dt.to_period("M")
    month_starts = pd.Series(calendar, index=calendar).groupby(calendar.to_period("M")).min()

    collected: dict[str, list[pd.DataFrame]] = {m: [] for m in models}
    splits: list[dict] = []
    for month in sorted(rows["month"].unique()):
        month_start = month_starts.get(month)
        if month_start is None or month_start < earliest_test:
            continue
        test = rows[rows["month"] == month]
        train = rows[rows[label_end] <= month_start]
        if len(train) < MIN_TRAIN_ROWS or test.empty:
            continue
        rebalance = test["date"].min()
        splits.append({
            "test_month": str(month),
            "train_rows": int(len(train)),
            "train_last_label": train[label_end].max().date().isoformat(),
            "test_first_date": test["date"].min().date().isoformat(),
        })
        for name in models:
            model = MODEL_CLASSES[name]().fit(train, horizon)
            preds = model.predict(test)
            preds["actual"] = test[target].to_numpy()
            preds["date"] = test["date"].to_numpy()
            preds["rebalance"] = test["date"].where(test["date"] == rebalance).to_numpy()
            preds["direction"] = direction(name, preds, test)
            preds["predicted_class"] = predicted_class(name, preds, test)
            collected[name].append(preds)

    metrics = {}
    for name in models:
        frames = collected[name]
        preds = pd.concat(frames) if frames else pd.DataFrame()
        metrics[name] = score_metrics(name, preds, horizon)
    shipped, edge, reason = choose_shipped(metrics) if splits else ("flat", False, "Not enough history for a walk-forward")
    return WalkForwardResult(
        horizon=horizon,
        metrics=metrics,
        shipped=shipped,
        measured_edge=edge,
        reason=reason,
        test_start=splits[0]["test_month"] if splits else None,
        test_end=splits[-1]["test_month"] if splits else None,
        months=len(splits),
        splits=splits,
    )


def fit_final(panel: pd.DataFrame, calendar: pd.DatetimeIndex, horizon: int, model_name: str,
              sample_every: int | None = None):
    """Fits `model_name` on every sampled row whose label is known by the
    last calendar date. Returns (model, trained_through, n_rows)."""
    sample_every = SAMPLE_EVERY if sample_every is None else sample_every
    target, label_end = f"excess_{horizon}d", f"label_end_{horizon}d"
    calendar = pd.DatetimeIndex(sorted(calendar))
    sampled_dates = set(sample_dates(calendar, sample_every))
    rows = panel[panel["date"].isin(sampled_dates)].dropna(subset=[target, label_end])
    trained_through = pd.to_datetime(rows[label_end]).max() if not rows.empty else None
    model = MODEL_CLASSES[model_name]().fit(rows, horizon) if len(rows) else MODEL_CLASSES["flat"]().fit(
        pd.DataFrame({target: [0.0]}), horizon
    )
    return model, trained_through, int(len(rows))
