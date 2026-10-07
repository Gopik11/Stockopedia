"""Baselines and primary models, all with one interface:

    model.fit(train_rows, horizon) -> model
    model.predict(rows) -> DataFrame[expected_excess, p_up, p_flat, p_down,
                                      interval_low, interval_high, rank_score]

`rows` are panel rows (see features.build_panel). Intervals are the 10th-90th
percentile of training residuals around the point estimate. Fits run single
threaded so training never takes over the shared VPS.
"""

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from app.predictive.forecast.features import NUMERIC_FEATURES, flat_band

CLASSES = ("up", "flat", "down")
OUTPUT_COLUMNS = ["expected_excess", "p_up", "p_flat", "p_down", "interval_low", "interval_high", "rank_score"]
MODEL_LABELS = {
    "flat": "Baseline A: always flat",
    "momentum": "Baseline B: sign of 12-1 momentum",
    "ridge": "Ridge regression (cross-sectional)",
    "hgb": "Gradient boosting classifier (cross-sectional)",
}
BASELINES = ("flat", "momentum")
PRIMARY = ("ridge", "hgb")
HGB_MAX_ITER = 100


def _target(rows: pd.DataFrame, horizon: int) -> pd.Series:
    return rows[f"excess_{horizon}d"].astype(float)


def _classes(excess: pd.Series, horizon: int) -> np.ndarray:
    band = flat_band(horizon)
    return np.where(excess > band, "up", np.where(excess < -band, "down", "flat"))


def _quantiles(values: np.ndarray) -> tuple[float, float]:
    if len(values) == 0:
        return 0.0, 0.0
    low, high = np.quantile(values, [0.10, 0.90])
    return float(low), float(high)


class _Design:
    """Numeric features plus one-hot sector, with the sector list frozen at fit."""

    def fit(self, rows: pd.DataFrame) -> "_Design":
        self.sectors = sorted(rows["sector"].dropna().unique().tolist()) if "sector" in rows else []
        return self

    def transform(self, rows: pd.DataFrame) -> np.ndarray:
        numeric = rows[NUMERIC_FEATURES].to_numpy(dtype=float)
        if not self.sectors:
            return numeric
        sector = rows["sector"].to_numpy() if "sector" in rows else np.array(["Unknown"] * len(rows))
        onehot = np.column_stack([(sector == name).astype(float) for name in self.sectors])
        return np.hstack([numeric, onehot])


class FlatBaseline:
    name = "flat"

    def fit(self, rows: pd.DataFrame, horizon: int) -> "FlatBaseline":
        self.horizon = horizon
        self.low, self.high = _quantiles(_target(rows, horizon).to_numpy())
        return self

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        n = len(rows)
        third = 1.0 / 3.0
        return pd.DataFrame(
            {
                "expected_excess": np.zeros(n),
                "p_up": np.full(n, third),
                "p_flat": np.full(n, third),
                "p_down": np.full(n, third),
                "interval_low": np.full(n, self.low),
                "interval_high": np.full(n, self.high),
                "rank_score": np.full(n, np.nan),
            },
            index=rows.index,
        )


class MomentumBaseline:
    """Direction = sign of 12-1 momentum. Expected excess, class mix and
    interval are the training averages of that sign bucket."""

    name = "momentum"

    def fit(self, rows: pd.DataFrame, horizon: int) -> "MomentumBaseline":
        self.horizon = horizon
        excess = _target(rows, horizon)
        classes = _classes(excess, horizon)
        positive = (rows["mom_12_1"] > 0).to_numpy()
        self.buckets = {}
        for key, mask in (("pos", positive), ("neg", ~positive)):
            bucket = excess.to_numpy()[mask]
            labels = classes[mask]
            if len(bucket) == 0:
                bucket, labels = excess.to_numpy(), classes
            probs = {c: float(np.mean(labels == c)) if len(labels) else 1 / 3 for c in CLASSES}
            mean = float(np.mean(bucket)) if len(bucket) else 0.0
            low, high = _quantiles(bucket - mean)
            self.buckets[key] = {"mean": mean, "probs": probs, "low": mean + low, "high": mean + high}
        return self

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        keys = np.where(rows["mom_12_1"].to_numpy() > 0, "pos", "neg")
        out = pd.DataFrame(index=rows.index)
        out["expected_excess"] = [self.buckets[k]["mean"] for k in keys]
        for c in CLASSES:
            out[f"p_{c}"] = [self.buckets[k]["probs"][c] for k in keys]
        out["interval_low"] = [self.buckets[k]["low"] for k in keys]
        out["interval_high"] = [self.buckets[k]["high"] for k in keys]
        out["rank_score"] = rows["mom_12_1"].to_numpy()
        return out[OUTPUT_COLUMNS]


class RidgeModel:
    """Expected excess from a standardized ridge regression; class
    probabilities from a normal approximation of its training residuals."""

    name = "ridge"

    def fit(self, rows: pd.DataFrame, horizon: int) -> "RidgeModel":
        self.horizon = horizon
        self.design = _Design().fit(rows)
        y = _target(rows, horizon).to_numpy()
        X = self.design.transform(rows)
        with threadpool_limits(1):
            self.model = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(X, y)
            residuals = y - self.model.predict(X)
        self.sigma = float(np.std(residuals)) or 1e-6
        self.low, self.high = _quantiles(residuals)
        return self

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        with threadpool_limits(1):
            pred = self.model.predict(self.design.transform(rows))
        band = flat_band(self.horizon)
        p_up = 1.0 - norm.cdf((band - pred) / self.sigma)
        p_down = norm.cdf((-band - pred) / self.sigma)
        return pd.DataFrame(
            {
                "expected_excess": pred,
                "p_up": p_up,
                "p_flat": np.clip(1.0 - p_up - p_down, 0.0, 1.0),
                "p_down": p_down,
                "interval_low": pred + self.low,
                "interval_high": pred + self.high,
                "rank_score": pred,
            },
            index=rows.index,
        )


class HGBModel:
    """3-class gradient boosting (up / flat / down). Expected excess is the
    probability-weighted mean training excess of each class."""

    name = "hgb"

    def fit(self, rows: pd.DataFrame, horizon: int) -> "HGBModel":
        self.horizon = horizon
        self.design = _Design().fit(rows)
        excess = _target(rows, horizon).to_numpy()
        labels = _classes(pd.Series(excess), horizon)
        X = self.design.transform(rows)
        self.class_means = {c: float(np.mean(excess[labels == c])) if np.any(labels == c) else 0.0 for c in CLASSES}
        with threadpool_limits(1):
            self.model = HistGradientBoostingClassifier(
                max_iter=HGB_MAX_ITER, learning_rate=0.05, max_leaf_nodes=15, l2_regularization=1.0, random_state=0
            ).fit(X, labels)
            expected = self._expected(self.model.predict_proba(X))
        self.low, self.high = _quantiles(excess - expected)
        return self

    def _probs(self, raw: np.ndarray) -> dict[str, np.ndarray]:
        classes = list(self.model.classes_)
        return {c: raw[:, classes.index(c)] if c in classes else np.zeros(len(raw)) for c in CLASSES}

    def _expected(self, raw: np.ndarray) -> np.ndarray:
        probs = self._probs(raw)
        return sum(probs[c] * self.class_means[c] for c in CLASSES)

    def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
        with threadpool_limits(1):
            raw = self.model.predict_proba(self.design.transform(rows))
        probs = self._probs(raw)
        expected = self._expected(raw)
        return pd.DataFrame(
            {
                "expected_excess": expected,
                "p_up": probs["up"],
                "p_flat": probs["flat"],
                "p_down": probs["down"],
                "interval_low": expected + self.low,
                "interval_high": expected + self.high,
                "rank_score": probs["up"] - probs["down"],
            },
            index=rows.index,
        )


MODEL_CLASSES = {"flat": FlatBaseline, "momentum": MomentumBaseline, "ridge": RidgeModel, "hgb": HGBModel}


def direction(model_name: str, predictions: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """+1 / -1 / 0 predicted direction of excess return. The flat baseline
    has no direction (0) — its sign hit rate is 50% by construction. The
    momentum baseline's direction is the momentum sign itself."""
    if model_name == "flat":
        return np.zeros(len(predictions), dtype=int)
    if model_name == "momentum":
        return np.where(rows["mom_12_1"].to_numpy() > 0, 1, -1)
    if model_name == "hgb":
        return np.where(predictions["p_up"] >= predictions["p_down"], 1, -1)
    return np.where(predictions["expected_excess"] >= 0, 1, -1)


def predicted_class(model_name: str, predictions: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    """The flat baseline always calls "flat" and the momentum baseline calls
    up/down by the momentum sign; the models call their most likely class."""
    if model_name == "flat":
        return np.full(len(predictions), "flat")
    if model_name == "momentum":
        return np.where(rows["mom_12_1"].to_numpy() > 0, "up", "down")
    probs = predictions[["p_up", "p_flat", "p_down"]].to_numpy()
    return np.array(CLASSES)[np.argmax(probs, axis=1)]

