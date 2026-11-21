"""Advanced regime detection prototype.

Uses a simple Gaussian Mixture Model on rolling features (return, volatility, drawdown)
to identify soft clusters that can be interpreted as regimes.

This is exploratory and not yet wired into production graphs.
Requires scikit-learn (already likely present via other ML modules).
"""

from typing import Any

import numpy as np
from sklearn.mixture import GaussianMixture

from app.core.exceptions import ValidationAppError


def gaussian_mixture_regime(prices: list[float], n_components: int = 3, window: int = 20) -> dict[str, Any]:
    """Fit a GMM on rolling return / volatility / drawdown features."""
    prices_arr = np.asarray(prices, dtype=float)
    if len(prices_arr) < window + 10:
        raise ValidationAppError(f"Need at least {window + 10} prices for GMM regime prototype")

    returns = prices_arr[1:] / prices_arr[:-1] - 1.0
    features = []
    for i in range(window, len(returns)):
        window_ret = returns[i - window : i]
        vol = float(np.std(window_ret, ddof=1))
        cum_ret = float(prices_arr[i] / prices_arr[i - window] - 1)
        running_max = np.maximum.accumulate(prices_arr[i - window : i + 1])
        dd = float(np.min((prices_arr[i - window : i + 1] - running_max) / running_max))
        features.append([cum_ret, vol, dd])

    X = np.asarray(features)
    gmm = GaussianMixture(n_components=n_components, covariance_type="full", random_state=42)
    labels = gmm.fit_predict(X)

    # Map cluster means to rough labels
    means = gmm.means_
    cluster_labels = []
    for mean in means:
        cum, vol, dd = mean
        if vol > np.median([m[1] for m in means]) and dd < -0.05:
            cluster_labels.append("stress")
        elif cum > 0 and vol < np.median([m[1] for m in means]):
            cluster_labels.append("calm-up")
        else:
            cluster_labels.append("mixed")

    current_cluster = int(labels[-1])
    return {
        "current_cluster": current_cluster,
        "current_label": cluster_labels[current_cluster],
        "cluster_labels": cluster_labels,
        "responsibilities": gmm.predict_proba(X[-1:]).tolist()[0],
        "n_components": n_components,
        "note": "Prototype GMM on return/vol/drawdown features. Descriptive only.",
    }
