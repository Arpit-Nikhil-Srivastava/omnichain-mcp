"""Keep the model fresh without anyone remembering to retrain it.

The dashboard calls maybe_retrain() once a minute. It retrains (in the background,
one run at a time) when the model is missing or when there are at least
RETRAIN_AFTER_DAYS of sales newer than the model has seen. People can also press
"Retrain now" on the Forecast accuracy page.
"""

from __future__ import annotations

import threading
import time
from datetime import date

from omnichain import config
from omnichain.services.activity import log_event

RETRAIN_AFTER_DAYS = 7
STATE = {"running": False, "started": None, "finished": None, "last_result": None, "last_error": None}
_LOCK = threading.Lock()


def _latest_sale() -> date | None:
    from omnichain.db import connect
    with connect() as conn:
        r = conn.execute("SELECT MAX(sale_date) FROM daily_sales").fetchone()[0]
    return date.fromisoformat(r) if r else None


def needs_retrain() -> str | None:
    from omnichain.forecasting.predict import load_bundle
    bundle = load_bundle()
    latest = _latest_sale()
    if latest is None:
        return None
    if bundle is None:
        return "no model yet"
    seen = date.fromisoformat(str(bundle["trained_through"]))
    if (latest - seen).days >= RETRAIN_AFTER_DAYS:
        return f"{(latest - seen).days} days of new sales since the model was trained"
    return None


def retrain(by: str = "System", reason: str = "asked", quick: bool = False) -> bool:
    """Start a training run in the background. Returns False if one is already running."""
    with _LOCK:
        if STATE["running"]:
            return False
        STATE.update(running=True, started=time.time(), last_error=None)

    def run():
        from omnichain.forecasting.train import train
        try:
            m = train(quick=quick)
            STATE["last_result"] = {"model": m.get("model_description"), "wape_pct": round(m["overall"]["model"]["wape"] * 100, 1),
                                    "improvement_pct": m["wape_improvement_vs_moving_avg_pct"], "seconds": m["train_seconds"],
                                    "trained_through": m["trained_through"]}
            log_event(by, "model_retrained",
                      f"Forecast model retrained ({reason}): {m.get('model_description')}, "
                      f"{m['wape_improvement_vs_moving_avg_pct']}% more accurate than a 28-day average, {m['train_seconds']}s", "model")
        except Exception as exc:  # report, never crash the dashboard
            STATE["last_error"] = str(exc)
            log_event(by, "model_retrain_failed", f"Retraining failed: {exc}", "model", ok=False)
        finally:
            STATE.update(running=False, finished=time.time())
    threading.Thread(target=run, daemon=True).start()
    return True


def maybe_retrain() -> None:
    why = needs_retrain()
    if why and not STATE["running"]:
        retrain("System", why)


def status() -> dict:
    s = dict(STATE)
    if s["running"] and s["started"]:
        s["running_for_s"] = round(time.time() - s["started"])
    s["needs"] = needs_retrain()
    s["auto_after_days"] = RETRAIN_AFTER_DAYS
    s["today"] = config.today().isoformat()
    return s
