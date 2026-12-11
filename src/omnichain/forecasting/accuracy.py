"""Forecast accuracy over time, so people learn when to trust the model.

Two sources:

* Backtest weeks (models/metrics.json, written by omnichain-train): for the
  last 12 weeks, what the model forecast from data it was not trained on vs
  what really sold, next to a 28-day moving average.
* Live tracking (data/forecast_log.jsonl): every day the dashboard saves the
  forecast for the next 7 days. Once those days have sales, this compares
  what was forecast a week ahead with what happened. It fills up over time.

Error is WAPE at the weekly level: |forecast - actual| summed over the week,
divided by units sold. Weekly is what an order quantity depends on.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

from omnichain import config
from omnichain.forecasting.train import METRICS_FILE

LIVE_DAYS_AHEAD = 7
KEEP_LOG_DAYS = 120


def log_file():
    return config.home_dir() / "data" / "forecast_log.jsonl"


def _wape(actual: float, pred: float) -> float | None:
    return round(100 * abs(pred - actual) / actual, 1) if actual else None


def trust_level(wape_pct: float | None) -> str:
    if wape_pct is None:
        return "unknown"
    return "high" if wape_pct < 15 else "medium" if wape_pct < 30 else "low"


def backtest_weeks() -> dict | None:
    f = config.models_dir() / METRICS_FILE
    if not f.exists():
        return None
    m = json.loads(f.read_text())
    rows = m.get("weekly")
    if not rows:
        return {"needs_retrain": True}
    weeks = sorted({r["week"] for r in rows})
    total = [{"week": w, **{k: round(sum(r[k] for r in rows if r["week"] == w), 1) for k in ("actual", "model", "moving_avg_28")}}
             for w in weeks]
    for t in total:
        t["model_err_pct"] = _wape(t["actual"], t["model"])
        t["avg_err_pct"] = _wape(t["actual"], t["moving_avg_28"])
    per_sku = {}
    for sku in sorted({r["sku_id"] for r in rows}):
        rs = [r for r in rows if r["sku_id"] == sku]
        a = sum(r["actual"] for r in rs)
        model = sum(abs(r["model"] - r["actual"]) for r in rs) / a * 100 if a else None
        avg = sum(abs(r["moving_avg_28"] - r["actual"]) for r in rs) / a * 100 if a else None
        recent = [r for r in rs if r["week"] in weeks[-4:]]
        ra = sum(r["actual"] for r in recent)
        recent_err = sum(abs(r["model"] - r["actual"]) for r in recent) / ra * 100 if ra else None
        per_sku[sku] = {"model_err_pct": round(model, 1) if model is not None else None,
                        "avg_err_pct": round(avg, 1) if avg is not None else None,
                        "recent_err_pct": round(recent_err, 1) if recent_err is not None else None,
                        "trust": trust_level(model),
                        "bias_pct": round(100 * (sum(r["model"] for r in rs) - a) / a, 1) if a else None,
                        "weeks": [{k: r[k] for k in ("week", "actual", "model", "moving_avg_28")} for r in rs]}
    a = sum(t["actual"] for t in total)
    return {"weeks": total, "per_sku": per_sku, "trained_through": m.get("trained_through"),
            "model_err_pct": round(sum(abs(t["model"] - t["actual"]) for t in total) / a * 100, 1) if a else None,
            "avg_err_pct": round(sum(abs(t["moving_avg_28"] - t["actual"]) for t in total) / a * 100, 1) if a else None}


def snapshot_forecasts(conn: sqlite3.Connection) -> int:
    """Save today's forecast for the next LIVE_DAYS_AHEAD days (once a day). Returns lines written."""
    from omnichain.forecasting.predict import forecast_demand
    from omnichain.safe_io import LOCK
    today = config.today()
    f = log_file()
    lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    if any(f'"made_on": "{today.isoformat()}"' in ln for ln in lines[-200:]):
        return 0
    new = []
    for (sku,) in conn.execute("SELECT sku_id FROM skus ORDER BY sku_id"):
        fc = forecast_demand(conn, sku, start=today, days=LIVE_DAYS_AHEAD)
        for d, u in fc.daily:
            new.append(json.dumps({"made_on": today.isoformat(), "sku_id": sku, "date": d.isoformat(), "units": round(u, 2),
                                   "method": fc.method}))
    cutoff = (today - timedelta(days=KEEP_LOG_DAYS)).isoformat()
    keep = [ln for ln in lines if json.loads(ln).get("made_on", "") >= cutoff]
    with LOCK:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("\n".join(keep + new) + "\n", encoding="utf-8")
    return len(new)


def live_tracking(conn: sqlite3.Connection) -> dict:
    """Forecasts saved by the dashboard compared with real sales, week by week."""
    f = log_file()
    if not f.exists():
        return {"started_on": None, "weeks": [], "per_sku": {}}
    entries = [json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not entries:
        return {"started_on": None, "weeks": [], "per_sku": {}}
    started = min(e["made_on"] for e in entries)
    today = config.today().isoformat()
    # For each sales day, the forecast made furthest ahead (up to 7 days before) = the one an order relied on
    best: dict[tuple[str, str], dict] = {}
    for e in entries:
        if e["date"] >= today:
            continue
        k = (e["sku_id"], e["date"])
        if k not in best or e["made_on"] < best[k]["made_on"]:
            best[k] = e
    if not best:
        return {"started_on": started, "weeks": [], "per_sku": {}}
    actual = {(r[0], r[1]): r[2] for r in conn.execute(
        "SELECT sku_id, sale_date, units FROM daily_sales WHERE sale_date >= ?", (started,))}
    by_week: dict[str, list] = defaultdict(lambda: [0.0, 0.0])
    by_sku: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for (sku, d), e in best.items():
        if (sku, d) not in actual:
            continue
        a = actual[(sku, d)]
        wk = (date.fromisoformat(d) - timedelta(days=date.fromisoformat(d).weekday())).isoformat()
        by_week[wk][0] += a
        by_week[wk][1] += e["units"]
        by_sku[sku][0] += a
        by_sku[sku][1] += e["units"]
    weeks = [{"week": w, "actual": round(v[0]), "forecast": round(v[1], 1), "err_pct": _wape(v[0], v[1])}
             for w, v in sorted(by_week.items())]
    per_sku = {s: {"actual": round(v[0]), "forecast": round(v[1], 1), "err_pct": _wape(v[0], v[1])} for s, v in by_sku.items()}
    return {"started_on": started, "weeks": weeks, "per_sku": per_sku}


def accuracy_report(conn: sqlite3.Connection) -> dict:
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    return {"backtest": backtest_weeks(), "live": live_tracking(conn), "names": names,
            "trust_rule": "high: weekly error under 15%; medium: 15-30%; low: over 30%"}
