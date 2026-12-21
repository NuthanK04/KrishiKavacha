"""Load price history and build leakage-free features.

Every feature for day t uses only information available at the end of day t
(lags and trailing windows). The target is the modal price h days later.
Missing market days are NOT filled with invented prices: lags are taken over
reported observations, and the gap length is itself a feature.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text

FEATURES = [
    "lag_1", "lag_2", "lag_3", "lag_7", "roll_mean_7", "roll_std_7", "roll_mean_28",
    "roll_min_28", "roll_max_28", "pct_change_1", "days_since_prev", "dow", "month_sin",
    "month_cos", "doy_sin", "doy_cos",
]


def load_series(database_url: str, *, include_demo: bool = False,
                min_observations: int = 60) -> pd.DataFrame:
    """Daily average modal price per (market, commodity), official data only by default."""
    url = database_url.replace("postgresql+psycopg://", "postgresql+psycopg://")
    engine = create_engine(url)
    sql = text(
        """
        SELECT market_id, commodity_id, price_date, AVG(modal_price_per_kg)::float AS price
        FROM market_prices
        WHERE (:include_demo OR is_demo = false)
        GROUP BY market_id, commodity_id, price_date
        """
    )
    with engine.connect() as conn:
        frame = pd.read_sql(sql, conn, params={"include_demo": include_demo},
                            parse_dates=["price_date"])
    engine.dispose()
    counts = frame.groupby(["market_id", "commodity_id"]).price_date.transform("count")
    return frame[counts >= min_observations].sort_values(
        ["market_id", "commodity_id", "price_date"]).reset_index(drop=True)


def build_features(series: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Features at each reported day t, and the target = price at the first report >= t+h."""
    out = []
    for (market_id, commodity_id), g in series.groupby(["market_id", "commodity_id"], sort=False):
        g = g.sort_values("price_date").reset_index(drop=True)
        p = g["price"]
        df = pd.DataFrame({"market_id": market_id, "commodity_id": commodity_id,
                           "price_date": g["price_date"], "price": p})
        for lag in (1, 2, 3, 7):
            df[f"lag_{lag}"] = p.shift(lag)
        df["roll_mean_7"] = p.rolling(7).mean()
        df["roll_std_7"] = p.rolling(7).std()
        df["roll_mean_28"] = p.rolling(28).mean()
        df["roll_min_28"] = p.rolling(28).min()
        df["roll_max_28"] = p.rolling(28).max()
        df["pct_change_1"] = p.pct_change()
        df["days_since_prev"] = g["price_date"].diff().dt.days
        df["dow"] = g["price_date"].dt.dayofweek
        month = g["price_date"].dt.month
        doy = g["price_date"].dt.dayofyear
        df["month_sin"], df["month_cos"] = np.sin(2 * np.pi * month / 12), np.cos(2 * np.pi * month / 12)
        df["doy_sin"], df["doy_cos"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)

        # Target: first reported price on or after t + horizon (never interpolated).
        target_dates = g["price_date"] + pd.Timedelta(days=horizon)
        idx = np.searchsorted(g["price_date"].to_numpy(), target_dates.to_numpy())
        valid = idx < len(g)
        target = np.full(len(g), np.nan)
        target_date = pd.Series(pd.NaT, index=g.index, dtype="datetime64[ns]")
        target[valid] = p.to_numpy()[idx[valid]]
        target_date[valid] = g["price_date"].to_numpy()[idx[valid]]
        # Reject targets that land far beyond the horizon (long market closures).
        too_far = (target_date - g["price_date"]).dt.days > horizon + 3
        target[too_far.to_numpy()] = np.nan
        df["target"] = target
        df["target_date"] = target_date
        out.append(df)
    if not out:
        return pd.DataFrame(columns=["market_id", "commodity_id", "price_date", "price",
                                     *FEATURES, "target", "target_date"])
    return pd.concat(out, ignore_index=True)


def chronological_split(frame: pd.DataFrame, test_fraction: float = 0.2) -> tuple[
        pd.DataFrame, pd.DataFrame, pd.Timestamp]:
    """Split by time: every training row (and its target) precedes every test row."""
    dates = np.sort(frame["price_date"].unique())
    cutoff = pd.Timestamp(dates[int(len(dates) * (1 - test_fraction))])
    train = frame[frame["target_date"] < cutoff]
    test = frame[frame["price_date"] >= cutoff]
    return train, test, cutoff
