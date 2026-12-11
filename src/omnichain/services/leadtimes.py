"""Real delivery times, learned from each supplier's past deliveries.

A supplier's catalogue says "3 days". The shipments table says how long trucks
really took: actual arrival minus dispatch date. For each supplier (and each
supplier + product with enough deliveries) this module reports:

    promised_days   what the catalogue says (average over its products)
    average_days    what deliveries really took (last 180 days)
    p90_days        9 deliveries in 10 arrived within this many days
    spread_days     standard deviation: how unpredictable it is
    late_pct        share of deliveries that took longer than promised

Used by:
  * the suppliers page and the AI tool get_supplier_delivery_times
  * the weekly purchase plan (expected arrival = "usually" date, not the promise)
  * buffer advice (inventory.recommended_buffer): when PLAN_WITH_REAL_LEAD_TIMES is
    on, the buffer also covers late trucks:  sd = sqrt(sd_forecast^2 + (daily x sd_lead)^2)
"""

from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta
from statistics import mean, pstdev

from omnichain import config

WINDOW_DAYS = 180
MIN_DELIVERIES = 3


def _q(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return float("nan")
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _stats(actual: list[int], promised: list[int]) -> dict:
    late = sum(a > p for a, p in zip(actual, promised))
    return {
        "deliveries": len(actual),
        "promised_days": round(mean(promised), 1),
        "average_days": round(mean(actual), 1),
        "p90_days": round(_q(actual, 0.9), 1),
        "spread_days": round(pstdev(actual), 2) if len(actual) > 1 else 0.0,
        "late_pct": round(100 * late / len(actual), 1),
        "extra_days": round(mean(actual) - mean(promised), 1),
    }


def delivery_times(conn: sqlite3.Connection) -> dict:
    from omnichain.cache import data_key, memo
    return memo("leadtimes", data_key(), lambda: _delivery_times(conn))


def _delivery_times(conn: sqlite3.Connection) -> dict:
    since = (config.today() - timedelta(days=WINDOW_DAYS)).isoformat()
    names = {r[0]: r[1] for r in conn.execute("SELECT supplier_id, name FROM suppliers")}
    rows = conn.execute(
        """SELECT s.supplier_id, s.sku_id, s.dispatched_on, s.expected_arrival, s.actual_arrival, c.lead_time_days
           FROM shipments s LEFT JOIN supplier_catalogue c USING (supplier_id, sku_id)
           WHERE s.status = 'DELIVERED' AND s.dispatched_on >= ?""", (since,)).fetchall()
    by_sup: dict[str, tuple[list, list]] = {}
    by_line: dict[tuple, tuple[list, list]] = {}
    for sup, sku, sent, expected, actual, lead in rows:
        took = (date.fromisoformat(actual) - date.fromisoformat(sent)).days
        promised = lead or (date.fromisoformat(expected) - date.fromisoformat(sent)).days
        for key, store in ((sup, by_sup), ((sup, sku), by_line)):
            a, p = store.setdefault(key, ([], []))
            a.append(took)
            p.append(promised)
    suppliers = []
    for sup, (a, p) in sorted(by_sup.items()):
        st = _stats(a, p)
        st.update(supplier_id=sup, name=names.get(sup, sup),
                  verdict_key=("reliable" if st["late_pct"] <= 10 else "often" if st["late_pct"] >= 25 else "sometimes"),
                  verdict=("reliable" if st["late_pct"] <= 10 else "often late" if st["late_pct"] >= 25 else "sometimes late"))
        suppliers.append(st)
    lines = {f"{s}|{k}": _stats(a, p) for (s, k), (a, p) in by_line.items() if len(a) >= MIN_DELIVERIES}
    return {"window_days": WINDOW_DAYS, "suppliers": suppliers, "lines": lines,
            "explain": (f"Learned from deliveries in the last {WINDOW_DAYS} days: dispatch to arrival. "
                        "p90 = 9 in 10 trucks arrived within this many days.")}


def for_line(conn: sqlite3.Connection, supplier_id: str, sku_id: str) -> dict | None:
    """Learned delivery time for one supplier + product (falls back to the supplier's overall record)."""
    from omnichain.cache import data_key, memo
    d = memo("leadtimes_shared", data_key(), lambda: _delivery_times(conn), copy_result=False)  # read-only use
    line = d["lines"].get(f"{supplier_id}|{sku_id}")
    if line:
        return {**line, "basis": "this product"}
    sup = next((s for s in d["suppliers"] if s["supplier_id"] == supplier_id), None)
    if sup and sup["deliveries"] >= MIN_DELIVERIES:
        return {**{k: sup[k] for k in ("deliveries", "promised_days", "average_days", "p90_days", "spread_days",
                                       "late_pct", "extra_days")}, "basis": "all products of this supplier"}
    return None
