import numpy as np
import pandas as pd

from app.predictive.forecast import walk_forward
from app.predictive.forecast.features import build_panel
from app.predictive.forecast.models import MODEL_CLASSES, FlatBaseline, MomentumBaseline
from app.predictive.forecast.walk_forward import choose_shipped, run_walk_forward


def _universe(n_symbols=12, n_days=1400, seed=0):
    rng = np.random.default_rng(seed)
    calendar = pd.bdate_range("2019-01-01", periods=n_days)
    spy = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n_days))), index=calendar)
    closes = {
        f"S{i:02d}": pd.Series(50 * np.exp(np.cumsum(rng.normal(0.0003, 0.018, n_days))), index=calendar)
        for i in range(n_symbols)
    }
    return calendar, build_panel(closes, spy)


def test_walk_forward_never_trains_on_the_test_month_or_overlapping_labels(monkeypatch):
    calendar, panel = _universe()
    seen = []

    class SpyModel(FlatBaseline):
        name = "flat"

        def fit(self, rows, horizon):
            self._train_last_label = rows[f"label_end_{horizon}d"].max()
            return super().fit(rows, horizon)

        def predict(self, rows):
            seen.append((self._train_last_label, rows["date"].min(), rows["date"].max()))
            return super().predict(rows)

    monkeypatch.setitem(MODEL_CLASSES, "flat", SpyModel)
    result = run_walk_forward(panel, calendar, 21, models=("flat",))

    assert result.months > 0 and len(seen) == result.months
    month_starts = pd.Series(calendar, index=calendar).groupby(calendar.to_period("M")).min()
    for train_last_label, test_first, test_last in seen:
        month_start = month_starts[test_first.to_period("M")]
        assert train_last_label <= month_start  # purged: every training label known before the test month
        assert test_first >= month_start and test_last.to_period("M") == test_first.to_period("M")
    for split in result.splits:
        assert split["train_last_label"] <= split["test_first_date"]


def test_random_walk_data_ships_no_edge():
    calendar, panel = _universe(seed=3)
    result = run_walk_forward(panel, calendar, 21, models=("flat", "momentum", "ridge"))
    assert result.metrics["flat"]["sign_hit_rate"] == 0.5
    # The flat baseline's class hit rate is just the share of flat outcomes.
    assert result.metrics["flat"]["hit_rate"] == result.metrics["flat"]["flat_share"]
    for name in ("momentum", "ridge"):
        assert abs(result.metrics[name]["sign_hit_rate"] - 0.5) < 0.1


def test_choose_shipped_rules():
    base = {"flat": {"mae": 0.05, "sign_hit_rate": 0.5}}
    # Primary beats both baselines by more than 2 points with MAE no worse than flat.
    shipped, edge, _ = choose_shipped({**base, "momentum": {"sign_hit_rate": 0.52},
                                       "ridge": {"sign_hit_rate": 0.56, "mae": 0.049},
                                       "hgb": {"sign_hit_rate": 0.53, "mae": 0.05}})
    assert (shipped, edge) == ("ridge", True)
    # Within 2 points of momentum: momentum (Baseline B) ships.
    shipped, edge, reason = choose_shipped({**base, "momentum": {"sign_hit_rate": 0.55},
                                            "ridge": {"sign_hit_rate": 0.565, "mae": 0.049}})
    assert (shipped, edge) == ("momentum", True) and "Baseline B" in reason
    # Better hit rate but worse MAE than flat: not shipped.
    shipped, _, _ = choose_shipped({**base, "momentum": {"sign_hit_rate": 0.51},
                                    "ridge": {"sign_hit_rate": 0.60, "mae": 0.06}})
    assert shipped == "flat"
    # Nothing beats a coin flip: flat ships with no measured edge.
    shipped, edge, _ = choose_shipped({**base, "momentum": {"sign_hit_rate": 0.505},
                                       "ridge": {"sign_hit_rate": 0.51, "mae": 0.05}})
    assert (shipped, edge) == ("flat", False)


def test_momentum_baseline_direction_is_the_momentum_sign():
    rows = pd.DataFrame({"mom_12_1": [0.2, -0.1, 0.05, -0.3], "excess_21d": [0.03, -0.02, 0.0, -0.05]})
    model = MomentumBaseline().fit(rows, 21)
    preds = model.predict(rows)
    from app.predictive.forecast.models import direction, predicted_class

    assert list(direction("momentum", preds, rows)) == [1, -1, 1, -1]
    assert list(predicted_class("momentum", preds, rows)) == ["up", "down", "up", "down"]
    assert preds["expected_excess"].iloc[0] == preds["expected_excess"].iloc[2]  # same bucket


def test_costs_are_charged_per_side():
    frame = pd.DataFrame({"rank_score": list(range(10)), "actual": [0.0] * 9 + [0.01]})
    long_short, long_only = walk_forward._portfolio_returns(frame)
    assert long_short == 0.01 - 4 * 0.001
    assert long_only == 0.01 - 2 * 0.001
