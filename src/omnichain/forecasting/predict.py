"""Daily demand forecast used by the inventory tools.

If the trained model exists it is used; otherwise a 28-day moving average is
used and the response says so, so the server still works before training.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from omnichain import config
from omnichain.forecasting.features import H, build_features, complete_grid, extend_future
from omnichain.forecasting.train import MODEL_FILE


@dataclass
class DemandForecast:
    sku_id: str
    method: str                                  # "ml_model" or "moving_average_28d"
    daily: list[tuple[date, float]] = field(default_factory=list)
    note: str = ""
    low: list[float] = field(default_factory=list)    # 10th percentile per day (empty without a model)
    high: list[float] = field(default_factory=list)   # 90th percentile per day
    like: dict | None = None                          # new product: the similar product it borrows from

    def units_on(self, d: date) -> float:
        """Forecast for a date; beyond the horizon, repeat the last week's average."""
        lookup = dict(self.daily)
        if d in lookup:
            return lookup[d]
        tail = [u for _, u in self.daily[-7:]] or [0.0]
        return float(np.mean(tail))

    def average(self) -> float:
        return float(np.mean([u for _, u in self.daily])) if self.daily else 0.0


@lru_cache(maxsize=4)
def _load_bundle(path: str, mtime: float) -> dict:  # mtime in the key reloads after retraining
    return joblib.load(path)


def load_bundle() -> dict | None:
    file = config.models_dir() / MODEL_FILE
    if not file.exists():
        return None
    return _load_bundle(str(file), file.stat().st_mtime)


def _all_history(conn: sqlite3.Connection, days: int = 400) -> pd.DataFrame:
    """The last `days` days of sales of every product, before today (today's live sales are still coming in)."""
    rows = conn.execute(
        """SELECT sku_id, sale_date, units FROM (
               SELECT sku_id, sale_date, units, ROW_NUMBER() OVER (PARTITION BY sku_id ORDER BY sale_date DESC) AS rn
               FROM daily_sales WHERE sale_date < ?) WHERE rn <= ?""", (config.today().isoformat(), days)).fetchall()
    from omnichain.forecasting.train import apply_adjustments
    return apply_adjustments(conn, pd.DataFrame([tuple(r) for r in rows], columns=["sku_id", "sale_date", "units"]))


def sales_key(conn: sqlite3.Connection) -> tuple:
    """Fingerprint of the sales a forecast is built from (complete days only). Live sales of today don't change it."""
    from omnichain.cache import data_key, memo
    today = config.today().isoformat()

    def compute() -> tuple:
        key = tuple(conn.execute("SELECT COUNT(*), TOTAL(units), MAX(sale_date) FROM daily_sales WHERE sale_date < ?",
                                 (today,)).fetchone())
        for table in ("new_products", "sales_adjustments"):
            if _has_table(conn, table):
                key += tuple(tuple(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2"))
        return key
    return memo("sales_key", data_key(), compute, copy_result=False)


def _has_table(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone() is not None


def _model_key() -> tuple:
    file = config.models_dir() / MODEL_FILE
    try:
        st = file.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return (0, 0)


def forecast_all(conn: sqlite3.Connection) -> dict:
    """The model's next-28-day forecast for EVERY product, made in one pass (one feature build, one
    prediction) and cached until the sales history or the model change. With 200 products this is a
    few seconds once, instead of 200 separate predictions after every change."""
    from omnichain.cache import memo
    key = sales_key(conn) + _model_key() + (config.today().isoformat(),)
    return memo("forecast_all", key, lambda: _forecast_all(conn), copy_result=False)


NEW_PRODUCT_DAYS = 56          # under 8 weeks of sales: borrow the pattern of a similar product
LEARN_SCALE_AFTER_DAYS = 14    # with 2+ weeks of sales, the ratio to that product is learned from them


def _forecast_all(conn: sqlite3.Connection) -> dict:
    hist = _all_history(conn)
    out: dict[str, dict] = {}
    if hist.empty:
        return out
    grid = complete_grid(hist)
    bundle = load_bundle()
    for sku, g in grid.groupby("sku_id"):
        last = g["sale_date"].max()
        recent = g[g["sale_date"] > last - timedelta(days=28)]["units"]
        out[sku] = {"method": "moving_average_28d", "last_actual": last.date(), "ma": float(recent.mean()),
                    "days_of_history": int(len(g)), "pred": {}, "band": {},
                    "note": ("Model not trained yet (run omnichain-train)" if bundle is None else "SKU unknown to the model")
                    + "; using the 28-day moving average."}
    if bundle is not None:
        known = grid[grid["sku_id"].isin(bundle["sku_codes"])]
        if not known.empty:
            feat = build_features(extend_future(known, H), bundle["sku_codes"])
            future = feat[feat["units"].isna()]
            X = future[bundle["feature_columns"]]
            preds = np.clip(bundle["model"].predict(X), 0, None)
            lo = hi = None
            if bundle.get("quantiles"):
                Xn = X.to_numpy(dtype=float)
                lo = np.clip(bundle["quantiles"]["p10"].predict(Xn), 0, None)
                hi = np.clip(bundle["quantiles"]["p90"].predict(Xn), 0, None)
            for i, (sku, d) in enumerate(zip(future["sku_id"], future["sale_date"])):
                o = out[sku]
                o["method"], o["note"] = "ml_model", ""
                o["pred"][d.date()] = float(preds[i])
                if lo is not None:
                    o["band"][d.date()] = (float(min(lo[i], preds[i])), float(max(hi[i], preds[i])))
    _borrow_for_new_products(conn, out)
    return out


def _borrow_for_new_products(conn: sqlite3.Connection, out: dict) -> None:
    """Cold start: a new product's forecast = a similar product's forecast x a scale. The scale is what a
    person set, until two weeks of real sales exist; then it is learned from them (sales of the new
    product / sales of the similar one over the same days)."""
    if not _has_table(conn, "new_products"):
        return
    for sku, like, scale, launched in conn.execute("SELECT sku_id, like_sku_id, scale, launched_on FROM new_products"):
        base = out.get(like)
        mine = out.get(sku)
        if base is None:
            continue
        if mine is not None and mine["days_of_history"] >= NEW_PRODUCT_DAYS and mine["method"] == "ml_model":
            continue          # enough history now: its own forecast is better
        learned = None
        if mine is not None and mine["days_of_history"] >= LEARN_SCALE_AFTER_DAYS:
            since = (config.today() - timedelta(days=LEARN_SCALE_AFTER_DAYS)).isoformat()
            a = conn.execute("SELECT TOTAL(units) FROM daily_sales WHERE sku_id = ? AND sale_date >= ? AND sale_date < ?",
                             (sku, since, config.today().isoformat())).fetchone()[0]
            b = conn.execute("SELECT TOTAL(units) FROM daily_sales WHERE sku_id = ? AND sale_date >= ? AND sale_date < ?",
                             (like, since, config.today().isoformat())).fetchone()[0]
            if b > 0:
                learned = min(max(a / b, 0.05), 5.0)
        k = learned if learned is not None else float(scale)
        name = conn.execute("SELECT sku_name FROM skus WHERE sku_id = ?", (like,)).fetchone()
        like_name = name[0] if name else like
        out[sku] = {
            "method": "like_product", "last_actual": (mine or base)["last_actual"], "ma": base["ma"] * k,
            "days_of_history": mine["days_of_history"] if mine else 0,
            "pred": {d: u * k for d, u in base["pred"].items()},
            "band": {d: (a * k, b * k) for d, (a, b) in base["band"].items()},
            "like": {"sku_id": like, "sku_name": like_name, "scale": round(k, 3),
                     "scale_source": "learned" if learned is not None else "set", "launched_on": launched},
            "note": (f"New product: forecast borrowed from {like_name} x {k:.2f} "
                     + ("(learned from its first two weeks of sales)." if learned is not None else "(set by a person).")),
        }


def forecast_demand(conn: sqlite3.Connection, sku_id: str, start: date | None = None,
                    days: int = H, model_dir: Path | None = None) -> DemandForecast:
    """Forecast daily units for `days` days from `start` (default: today). Cached until data or model change."""
    start = start or config.today()
    base = forecast_all(conn).get(sku_id)
    if base is None:
        return DemandForecast(sku_id, "none", [(start + timedelta(days=i), 0.0) for i in range(days)],
                              note="No sales history for this SKU; demand assumed zero.")
    if base["method"] == "moving_average_28d":
        return DemandForecast(sku_id, "moving_average_28d", [(start + timedelta(days=i), base["ma"]) for i in range(days)],
                              note=base["note"])
    by_date, band = base["pred"], base["band"]
    daily = [(start + timedelta(days=i), by_date.get(start + timedelta(days=i))) for i in range(days)]
    if any(u is None for _, u in daily):
        # Requested window runs past what the model can see from the last sales date.
        known = list(by_date.values()) or [base["ma"]]
        fill = float(np.mean(known[-7:]))
        daily = [(d, u if u is not None else fill) for d, u in daily]
    note = base["note"]
    if (start - base["last_actual"]).days > 1:
        note = (note + " " if note else "") + (f"Sales data ends {base['last_actual']}; forecast may be stale. "
                                               "Re-seed or load newer sales.")
    low = [band[d][0] if d in band else u for d, u in daily] if band else []
    high = [band[d][1] if d in band else u for d, u in daily] if band else []
    fc = DemandForecast(sku_id, base["method"], daily, note, low, high)
    fc.like = base.get("like")
    return fc
