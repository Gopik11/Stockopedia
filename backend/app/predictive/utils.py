import numpy as np

from app.core.exceptions import ValidationAppError


def returns_from_prices(prices: list[float]) -> np.ndarray:
    array = np.asarray(prices, dtype=float)
    if len(array) < 2:
        raise ValidationAppError("At least two prices are required to compute returns")
    return array[1:] / array[:-1] - 1.0
