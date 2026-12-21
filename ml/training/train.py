"""Train, compare and (optionally) publish price forecasts.

    python -m training.train --horizon 7                # evaluate only, prints a report
    python -m training.train --horizon 7 --write        # also store forecasts in price_forecasts
    python -m training.train --include-demo             # development: use demo data (never --write)

Models compared on a chronological hold-out (last 20% of dates):
naive (last observed price), 7-observation moving average, Random Forest,
LightGBM and XGBoost. The best model by MAE is refit on all data and used to
forecast `horizon` days after each series' latest observation. An uncertainty
band comes from the hold-out residual quantiles (10th to 90th percentile).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.metrics import evaluate  # noqa: E402
from preprocessing.features import FEATURES, build_features, chronological_split, load_series  # noqa: E402


def _models() -> dict[str, object]:
    from sklearn.ensemble import RandomForestRegressor

    models: dict[str, object] = {
        "random_forest": RandomForestRegressor(n_estimators=300, min_samples_leaf=3,
                                               n_jobs=-1, random_state=42),
    }
    try:
        from lightgbm import LGBMRegressor

        models["lightgbm"] = LGBMRegressor(n_estimators=400, learning_rate=0.03, num_leaves=31,
                                           min_child_samples=10, subsample=0.9,
                                           colsample_bytree=0.9, random_state=42, verbose=-1)
    except ImportError:
        pass
    try:
        from xgboost import XGBRegressor

        models["xgboost"] = XGBRegressor(n_estimators=400, learning_rate=0.03, max_depth=5,
                                         subsample=0.9, colsample_bytree=0.9, random_state=42)
    except ImportError:
        pass
    return models


def _xy(frame: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    X = frame[FEATURES + ["market_id", "commodity_id"]].astype(float)
    return X, frame["target"].to_numpy()


def run(series: pd.DataFrame, horizon: int) -> dict:
    frame = build_features(series, horizon).dropna(subset=FEATURES + ["target"])
    if frame.empty or frame["price_date"].nunique() < 30:
        return {"status": "insufficient_data", "rows": int(len(frame))}
    train, test, cutoff = chronological_split(frame)
    assert train["target_date"].max() < test["price_date"].min()  # no leakage  # noqa: S101
    y_test = test["target"].to_numpy()

    results: dict[str, dict] = {
        "naive": evaluate(y_test, test["price"].to_numpy()),
        "moving_average_7": evaluate(y_test, test["roll_mean_7"].to_numpy()),
    }
    residuals: dict[str, np.ndarray] = {
        "naive": y_test - test["price"].to_numpy(),
        "moving_average_7": y_test - test["roll_mean_7"].to_numpy(),
    }
    fitted: dict[str, object] = {}
    X_train, y_train = _xy(train)
    X_test, _ = _xy(test)
    for name, model in _models().items():
        model.fit(X_train, y_train)  # type: ignore[attr-defined]
        pred = model.predict(X_test)  # type: ignore[attr-defined]
        results[name] = evaluate(y_test, pred)
        residuals[name] = y_test - pred
        fitted[name] = model

    best = min(results, key=lambda k: results[k]["mae"])
    return {
        "status": "ok", "horizon_days": horizon, "cutoff": str(cutoff.date()),
        "train_rows": int(len(train)), "test_rows": int(len(test)),
        "series": int(frame.groupby(["market_id", "commodity_id"]).ngroups),
        "metrics": results, "best_model": best,
        "beats_naive": results[best]["mae"] < results["naive"]["mae"],
        "_frame": frame, "_residuals": residuals[best],
    }


def forecast(result: dict, horizon: int) -> pd.DataFrame:
    """Refit the best model on all rows and forecast from each series' latest observation."""
    frame: pd.DataFrame = result["_frame"]
    best = result["best_model"]
    latest_all = build_features_latest(frame)
    lo, hi = np.quantile(result["_residuals"], [0.1, 0.9])
    if best == "naive":
        pred = latest_all["price"].to_numpy()
    elif best == "moving_average_7":
        pred = latest_all["roll_mean_7"].to_numpy()
    else:
        model = _models()[best]
        X, y = _xy(frame)
        model.fit(X, y)  # type: ignore[attr-defined]
        pred = model.predict(latest_all[FEATURES + ["market_id", "commodity_id"]].astype(float))  # type: ignore[attr-defined]
    out = latest_all[["market_id", "commodity_id", "price_date"]].copy()
    out["forecast_date"] = out["price_date"] + pd.Timedelta(days=horizon)
    out["predicted"] = np.maximum(pred, 0)
    out["lower"] = np.maximum(pred + lo, 0)
    out["upper"] = np.maximum(pred + hi, 0)
    return out


def build_features_latest(frame: pd.DataFrame) -> pd.DataFrame:
    """Feature rows for the most recent observation of each series (target not needed)."""
    return frame.sort_values("price_date").groupby(["market_id", "commodity_id"]).tail(1)


def write_forecasts(database_url: str, rows: pd.DataFrame, result: dict, horizon: int) -> int:
    from sqlalchemy import create_engine, text

    version = f"{result['best_model']}-h{horizon}-{datetime.now(UTC):%Y%m%d}"
    metrics = json.dumps({k: v for k, v in result["metrics"].items()})
    engine = create_engine(database_url)
    stmt = text(
        """
        INSERT INTO price_forecasts (market_id, commodity_id, predicted_price, lower_bound,
            upper_bound, forecast_date, horizon_days, model_version, metrics, generated_at)
        VALUES (:m, :c, :p, :lo, :hi, :d, :h, :v, CAST(:metrics AS JSON), now())
        ON CONFLICT (market_id, commodity_id, forecast_date, model_version) DO UPDATE SET
            predicted_price = EXCLUDED.predicted_price, lower_bound = EXCLUDED.lower_bound,
            upper_bound = EXCLUDED.upper_bound, metrics = EXCLUDED.metrics,
            generated_at = EXCLUDED.generated_at
        """
    )
    with engine.begin() as conn:
        for r in rows.itertuples():
            conn.execute(stmt, {"m": int(r.market_id), "c": int(r.commodity_id),
                                "p": round(float(r.predicted), 4), "lo": round(float(r.lower), 4),
                                "hi": round(float(r.upper), 4), "d": r.forecast_date.date(),
                                "h": horizon, "v": version, "metrics": metrics})
    engine.dispose()
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL"))
    parser.add_argument("--horizon", type=int, default=7)
    parser.add_argument("--min-observations", type=int, default=60)
    parser.add_argument("--include-demo", action="store_true")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--report", type=Path, default=ROOT / "evaluation" / "latest_report.json")
    args = parser.parse_args()
    if not args.database_url:
        sys.exit("Set DATABASE_URL or pass --database-url")
    if args.write and args.include_demo:
        sys.exit("Refusing to publish forecasts trained on demonstration data.")

    series = load_series(args.database_url, include_demo=args.include_demo,
                         min_observations=args.min_observations)
    result = run(series, args.horizon)
    public = {k: v for k, v in result.items() if not k.startswith("_")}
    public["trained_on_demo_data"] = args.include_demo
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(public, indent=2))
    print(json.dumps(public, indent=2))
    if result["status"] != "ok":
        return
    if args.write:
        if not result["beats_naive"]:
            print("Best model does not beat the naive baseline; forecasts not published.")
            return
        n = write_forecasts(args.database_url, forecast(result, args.horizon), result,
                            args.horizon)
        print(f"Published {n} forecasts.")


if __name__ == "__main__":
    main()
