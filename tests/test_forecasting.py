import numpy as np
import pandas as pd

from omnichain import config
from omnichain.forecasting.features import build_features, complete_grid, extend_future
from omnichain.forecasting.predict import forecast_demand


def _toy(days=120):
    dates = pd.date_range("2026-01-01", periods=days, freq="D")
    return pd.DataFrame({"sku_id": "A", "sale_date": dates, "units": np.arange(days, dtype=float)})


def test_lags_point_back_exactly():
    feat = build_features(complete_grid(_toy()), {"A": 0})
    row = feat.iloc[100]
    assert row["lag_28"] == 72 and row["lag_35"] == 65
    assert row["roll_mean_28"] == np.mean(np.arange(45, 73))   # days t-55 .. t-28


def test_future_rows_do_not_leak_into_features():
    grid = complete_grid(_toy())
    a = build_features(extend_future(grid), {"A": 0})
    b_grid = extend_future(grid)
    b_grid.loc[b_grid["units"].isna(), "units"] = 9999          # pretend we knew the future
    b = build_features(b_grid, {"A": 0})
    cols = ["lag_28", "lag_35", "roll_mean_28", "roll_mean_7"]
    fut = a["units"].isna()
    pd.testing.assert_frame_equal(a.loc[fut, cols], b.loc[fut, cols])


def test_missing_days_become_zero():
    df = _toy(60).drop(index=[10, 11])
    assert complete_grid(df)["units"].iloc[10] == 0


def test_model_beats_moving_average_in_backtest(seeded_home):
    _, metrics = seeded_home
    assert metrics["overall"]["model"]["wape"] < metrics["overall"]["moving_avg_28"]["wape"]
    assert metrics["overall"]["model"]["wape"] < metrics["overall"]["seasonal_naive"]["wape"]


def test_forecast_shape_and_non_negative(conn, today):
    fc = forecast_demand(conn, "SKU-SNACK-07", start=today)
    assert fc.method == "ml_model"
    assert len(fc.daily) == config.FORECAST_HORIZON_DAYS
    assert fc.daily[0][0] == today
    assert all(u >= 0 for _, u in fc.daily)


def test_falls_back_without_model(conn, today, isolated_env):
    (isolated_env / "models" / "demand_model.joblib").unlink()
    fc = forecast_demand(conn, "SKU-SNACK-07", start=today)
    assert fc.method == "moving_average_28d"
    assert "omnichain-train" in fc.note
