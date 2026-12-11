"""Unusual sales: days that don't fit a product's normal pattern.

For every product, each of the last 14 complete days is compared with the 28
days before it, same weekday pattern removed:

    normal   = median of those 28 days (scaled by that weekday's usual share)
    spread   = 1.4826 x median absolute deviation (a robust standard deviation
               that one big day can't inflate), at least sqrt(normal + 1)
    z        = (actual - normal) / spread

A day with z above UNUSUAL_SALES_Z (Settings, default 4) is a spike; three or
more days in a row with nothing sold where the product normally sells at least
3 a day is "sales stopped". Days inside a festival window are labelled as such
(expected, not alarming).

Why it matters: a one-off bulk order or a data-entry mistake teaches the
forecast the wrong thing, and sales that stop often mean an empty shelf,
a delisting or a billing system that stopped sending data. A person can mark a
spike as a one-off: the forecast then uses the normal value for that day
(the sales record itself is never changed).
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import numpy as np

from omnichain import calendar_india, config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import who

LOOK_DAYS = 14
BASE_DAYS = 28
STOP_DAYS = 3


def adjustments(conn: sqlite3.Connection) -> dict[tuple[str, str], float]:
    try:
        return {(r[0], r[1]): float(r[2]) for r in conn.execute("SELECT sku_id, sale_date, used_units FROM sales_adjustments")}
    except sqlite3.OperationalError:
        return {}


def unusual_sales(conn: sqlite3.Connection) -> dict:
    from omnichain.cache import memo, state_key
    return memo("unusual", state_key(), lambda: _unusual_sales(conn))


def _unusual_sales(conn: sqlite3.Connection) -> dict:
    today = config.today()
    z_cut = float(config.rule("UNUSUAL_SALES_Z"))
    start = today - timedelta(days=LOOK_DAYS + BASE_DAYS + 7)
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    series: dict[str, dict[str, int]] = {}
    for sku, d, u in conn.execute("SELECT sku_id, sale_date, units FROM daily_sales WHERE sale_date >= ? AND sale_date < ?",
                                  (start.isoformat(), today.isoformat())):
        series.setdefault(sku, {})[d] = u
    adj = adjustments(conn)
    days = [start + timedelta(days=i) for i in range((today - start).days)]
    found = []
    for sku, s in series.items():
        if len(s) < BASE_DAYS:          # too new to judge
            continue
        y = np.array([s.get(d.isoformat(), 0) for d in days], dtype=float)
        dow = np.array([d.weekday() for d in days])
        prof = np.array([np.median(y[dow == k]) for k in range(7)])   # median: a spike can't inflate its own weekday
        prof = prof / prof.mean() if prof.mean() > 0 else np.ones(7)
        prof = np.where(prof <= 0, 1.0, prof)
        zero_run = 0
        for i in range(len(days) - LOOK_DAYS, len(days)):
            d = days[i]
            base = y[i - BASE_DAYS:i] / prof[dow[i - BASE_DAYS:i]]
            med = float(np.median(base))
            mad = float(np.median(np.abs(base - med))) * 1.4826
            normal = med * prof[dow[i]]
            spread = max(mad * prof[dow[i]], (normal + 1) ** 0.5)
            z = (y[i] - normal) / spread
            zero_run = zero_run + 1 if y[i] == 0 and normal >= 2.5 else 0
            fest = next((f for f in calendar_india.FESTIVALS if calendar_india.in_window(f, d)), None)
            key = (sku, d.isoformat())
            if z >= z_cut:
                found.append({"sku_id": sku, "sku_name": names.get(sku, sku), "date": d.isoformat(), "kind": "spike",
                              "units": int(y[i]), "normal": round(normal, 1), "z": round(float(z), 1),
                              "times_normal": round(y[i] / normal, 1) if normal > 0 else None, "festival": fest,
                              "one_off": key in adj, "reason_key": "spike_fest" if fest else "spike",
                              "why": ("Festival shopping" if fest else "One big order, a local event, or a typing mistake?")})
            if zero_run == STOP_DAYS:
                found.append({"sku_id": sku, "sku_name": names.get(sku, sku), "date": d.isoformat(), "kind": "stopped",
                              "units": 0, "normal": round(normal, 1), "z": None, "times_normal": 0, "festival": None,
                              "days": STOP_DAYS, "one_off": False, "reason_key": "stopped",
                              "why": "Empty shelf, product delisted, or the billing system stopped sending sales?"})
    # sales that stopped: is there stock? (an empty shelf explains it)
    stock = {r[0]: r[1] for r in conn.execute(
        "SELECT sku_id, SUM(quantity_on_hand) FROM inventory_batches WHERE expiry_date >= ? GROUP BY sku_id", (today.isoformat(),))}
    for f in found:
        f["stock_now"] = int(stock.get(f["sku_id"], 0))
        if f["kind"] == "stopped":
            f["reason_key"] = "stopped_empty" if f["stock_now"] == 0 else "stopped_stock"
            f["why"] = ("No stock left: these are lost sales." if f["stock_now"] == 0 else
                        f"{f['stock_now']} units are in stock, so it isn't an empty shelf: check the listing and the billing feed.")
    found.sort(key=lambda f: (f["kind"] != "stopped", f["festival"] is not None, -(f["z"] or 99), f["date"]))
    return {"as_of": today.isoformat(), "days_checked": LOOK_DAYS, "sensitivity_z": z_cut, "items": found,
            "look_days": LOOK_DAYS, "base_days": BASE_DAYS, "stop_days": STOP_DAYS,
            "spikes": sum(1 for f in found if f["kind"] == "spike"), "stopped": sum(1 for f in found if f["kind"] == "stopped"),
            "method": (f"Each of the last {LOOK_DAYS} days vs the {BASE_DAYS} days before it (weekday pattern removed), "
                       f"using the median and a robust spread; flagged when {z_cut:g}+ spreads above normal, or "
                       f"{STOP_DAYS}+ days with no sales for a product that normally sells 2.5+ a day.")}


def mark_one_off(conn: sqlite3.Connection, sku_id: str, day: str, by: str, undo: bool = False) -> dict:
    """Tell the forecast to treat a spike as a one-off (use the normal value for that day). The sales record stays."""
    by = who(by)
    try:
        date.fromisoformat(day)
    except ValueError:
        raise OmniChainError("Date must look like 2026-12-08.") from None
    if undo:
        conn.execute("DELETE FROM sales_adjustments WHERE sku_id = ? AND sale_date = ?", (sku_id, day))
        conn.commit()
        log_event(by, "one_off_undone", f"Sales of {sku_id} on {day} count normally for the forecast again", sku_id)
        return {"sku_id": sku_id, "date": day, "one_off": False}
    item = next((f for f in _unusual_sales(conn)["items"] if f["sku_id"] == sku_id and f["date"] == day and f["kind"] == "spike"), None)
    if item is None:
        raise OmniChainError("That day isn't flagged as a spike.")
    conn.execute("INSERT OR REPLACE INTO sales_adjustments VALUES (?,?,?,?,?,?,?)",
                 (sku_id, day, item["units"], item["normal"], "one-off", by, config.today().isoformat()))
    conn.commit()
    log_event(by, "one_off_marked", f"Marked {item['units']} units of {item['sku_name']} on {day} as a one-off "
              f"(normal about {item['normal']:g}); the forecast ignores the spike", sku_id)
    return {"sku_id": sku_id, "date": day, "one_off": True, "used_units": item["normal"]}
