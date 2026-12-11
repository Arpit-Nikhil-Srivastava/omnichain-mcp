"""Feature engineering for the daily demand model.

Design: "direct" forecasting with every lag at least HORIZON (28) days old.
To predict any of the next 28 days we only need sales we already have, so
there is no recursive feeding of predictions back in and no error snowball.

    calendar   day of week, weekend flag, day-of-year as sin/cos
    festivals  in shopping window + days until next Diwali / Holi / Navratri
    lags       units 28, 35, 42 and 364 days earlier (same weekday)
    level      rolling mean / std of the 28 days ending 28 days earlier
    sku        integer code so one global model learns all products
"""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from omnichain import calendar_india, config

H = config.FORECAST_HORIZON_DAYS

FEATURE_COLUMNS = [
    "sku_code",
    "dow",
    "is_weekend",
    "doy_sin",
    "doy_cos",
    *[f"win_{f}" for f in calendar_india.FESTIVALS],
    *[f"days_to_{f}" for f in calendar_india.FESTIVALS],
    "lag_28",
    "lag_35",
    "lag_42",
    "lag_364",
    "roll_mean_28",
    "roll_mean_7",
    "roll_std_28",
    "ratio_7_28",
]


def complete_grid(sales: pd.DataFrame) -> pd.DataFrame:
    """One row per SKU per day; days with no recorded sales become 0."""
    sales = sales.copy()
    sales["sale_date"] = pd.to_datetime(sales["sale_date"])
    frames = []
    for sku, g in sales.groupby("sku_id"):
        idx = pd.date_range(g["sale_date"].min(), g["sale_date"].max(), freq="D")
        g = g.set_index("sale_date").reindex(idx)
        g["sku_id"] = sku
        g["units"] = g["units"].fillna(0)
        frames.append(g.rename_axis("sale_date").reset_index())
    return pd.concat(frames, ignore_index=True)


def extend_future(grid: pd.DataFrame, days: int = H) -> pd.DataFrame:
    """Append `days` future rows per SKU with units = NaN, to be predicted."""
    future = []
    for sku, g in grid.groupby("sku_id"):
        last = g["sale_date"].max()
        dates = pd.date_range(last + timedelta(days=1), periods=days, freq="D")
        future.append(pd.DataFrame({"sale_date": dates, "sku_id": sku, "units": np.nan}))
    return pd.concat([grid, *future], ignore_index=True)


def _festival_columns(dates: pd.Series) -> dict[str, list]:
    uniq = {d: d.date() for d in dates.unique()}
    cols: dict[str, list] = {}
    for f in calendar_india.FESTIVALS:
        win = {k: int(calendar_india.in_window(f, v)) for k, v in uniq.items()}
        dist = {k: min(calendar_india.days_until(f, v), 60) for k, v in uniq.items()}
        cols[f"win_{f}"] = dates.map(win).tolist()
        cols[f"days_to_{f}"] = dates.map(dist).tolist()
    return cols


def build_features(df: pd.DataFrame, sku_codes: dict[str, int]) -> pd.DataFrame:
    """Add model features. `df` must be a complete daily grid (optionally with future rows)."""
    df = df.sort_values(["sku_id", "sale_date"]).reset_index(drop=True).copy()
    d = df["sale_date"]
    df["sku_code"] = df["sku_id"].map(sku_codes).fillna(-1).astype(int)
    df["dow"] = d.dt.day_of_week
    df["is_weekend"] = (df["dow"] >= 5).astype(int)
    doy = d.dt.day_of_year
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    for name, values in _festival_columns(d).items():
        df[name] = values

    g = df.groupby("sku_id")["units"]
    for lag in (28, 35, 42, 364):
        df[f"lag_{lag}"] = g.shift(lag)
    shifted = g.shift(H)
    by_sku = shifted.groupby(df["sku_id"])
    df["roll_mean_28"] = by_sku.transform(lambda s: s.rolling(28, min_periods=14).mean())
    df["roll_mean_7"] = by_sku.transform(lambda s: s.rolling(7, min_periods=4).mean())
    df["roll_std_28"] = by_sku.transform(lambda s: s.rolling(28, min_periods=14).std())
    df["ratio_7_28"] = df["roll_mean_7"] / df["roll_mean_28"].replace(0, np.nan)
    return df


def sku_code_map(sku_ids) -> dict[str, int]:
    return {sku: i for i, sku in enumerate(sorted(set(sku_ids)))}


def last_full_date(grid: pd.DataFrame) -> date:
    return grid.loc[grid["units"].notna(), "sale_date"].max().date()
