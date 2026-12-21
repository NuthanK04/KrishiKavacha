"""Pipeline tests on SYNTHETIC series (seasonal pattern + noise), no database needed."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.metrics import evaluate, mape  # noqa: E402
from preprocessing.features import FEATURES, build_features, chronological_split  # noqa: E402
from training.train import forecast, run  # noqa: E402


def synthetic(days: int = 400, gaps: bool = True) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    dates = pd.date_range("2025-01-01", periods=days, freq="D")
    rows = []
    for market in (1, 2):
        level = 20 + 5 * np.sin(np.arange(days) * 2 * np.pi / 90) + market
        price = level + rng.normal(0, 0.6, days)
        keep = (dates.dayofweek != 6) if gaps else np.ones(days, bool)  # Sundays unreported
        rows.append(pd.DataFrame({"market_id": market, "commodity_id": 1,
                                  "price_date": dates[keep], "price": price[keep]}))
    return pd.concat(rows, ignore_index=True)


def test_features_use_only_the_past() -> None:
    s = synthetic()
    f = build_features(s, horizon=7)
    g = f[f.market_id == 1].reset_index(drop=True)
    assert g.loc[10, "lag_1"] == g.loc[9, "price"]
    assert g.loc[10, "roll_mean_7"] == pytest.approx(g.loc[4:10, "price"].mean())
    assert (g["target_date"].dropna() >= g.loc[g["target_date"].notna(), "price_date"]
            + pd.Timedelta(days=7)).all()


def test_missing_days_are_not_filled() -> None:
    f = build_features(synthetic(), horizon=1)
    assert not (f["price_date"].dt.dayofweek == 6).any()
    assert set(f["days_since_prev"].dropna().unique()) <= {1.0, 2.0}


def test_chronological_split_has_no_leakage() -> None:
    f = build_features(synthetic(), horizon=7).dropna(subset=FEATURES + ["target"])
    train, test, cutoff = chronological_split(f)
    assert train["target_date"].max() < cutoff <= test["price_date"].min()


def test_metrics() -> None:
    y, p = np.array([10.0, 20.0]), np.array([12.0, 18.0])
    assert evaluate(y, p) == {"mae": 2.0, "rmse": 2.0, "mape": 15.0, "n": 2}
    assert mape(np.array([0.0]), np.array([1.0])) is None


def test_models_compared_and_forecast_produced() -> None:
    result = run(synthetic(), horizon=7)
    assert result["status"] == "ok"
    assert {"naive", "moving_average_7", "random_forest", "lightgbm", "xgboost"} <= set(result["metrics"])
    assert result["best_model"] in result["metrics"]
    out = forecast(result, horizon=7)
    assert len(out) == 2
    assert (out["lower"] <= out["predicted"]).all() and (out["predicted"] <= out["upper"]).all()
    assert (out["forecast_date"] > out["price_date"]).all()


def test_insufficient_data() -> None:
    assert run(synthetic(days=20), horizon=7)["status"] == "insufficient_data"
