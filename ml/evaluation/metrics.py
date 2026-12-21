from __future__ import annotations

import numpy as np


def mae(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean(np.abs(y - p)))


def rmse(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y - p) ** 2)))


def mape(y: np.ndarray, p: np.ndarray) -> float | None:
    """Mean absolute percentage error; undefined when actual prices can be zero."""
    mask = y > 0
    if not mask.any():
        return None
    return float(np.mean(np.abs((y[mask] - p[mask]) / y[mask])) * 100)


def evaluate(y: np.ndarray, p: np.ndarray) -> dict[str, float | None]:
    return {"mae": round(mae(y, p), 4), "rmse": round(rmse(y, p), 4),
            "mape": None if (m := mape(y, p)) is None else round(m, 2), "n": int(len(y))}
