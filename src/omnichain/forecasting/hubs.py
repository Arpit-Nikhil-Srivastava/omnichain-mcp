"""Per-hub demand: the network forecast split by each hub's *learned* share.

This is top-down forecasting, the usual way distributors forecast by location:
the model forecasts the whole network (more data, steadier signal), and each
hub gets the share of demand it has actually served recently. The share is
learned from the last 12 weeks (SHARE_WINDOW_DAYS) of hub_daily_sales, with recent weeks
weighted more, so a hub that is growing gets more stock before the plan table
is updated by anyone. Without hub sales (an older database), the plan table
(hub_demand_share) is used.

share_backtest() checks the idea honestly: for each of the last few 4-week
windows it learns shares only from the weeks before, then compares the hub
units it would have predicted (actual network units × share) with what each
hub really sold, against the fixed plan shares.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from omnichain import config

SHARE_WINDOW_DAYS = 84
HALF_LIFE_DAYS = 42


def _plan(conn: sqlite3.Connection, sku_id: str, hubs: list[str]) -> dict[str, float]:
    rows = {r[0]: r[1] for r in conn.execute("SELECT hub_name, share FROM hub_demand_share WHERE sku_id = ?", (sku_id,))}
    if not rows:
        rows = dict(config.DEFAULT_HUB_SHARE)
    total = sum(rows.get(h, 0) for h in hubs) or 1
    return {h: rows.get(h, 0) / total for h in hubs}


def has_hub_sales(conn: sqlite3.Connection) -> bool:
    try:
        return conn.execute("SELECT 1 FROM hub_daily_sales LIMIT 1").fetchone() is not None
    except sqlite3.OperationalError:
        return False


def _all_learned(conn: sqlite3.Connection, hubs: tuple[str, ...]) -> dict[str, dict[str, float]]:
    """Learned shares of every product in one query (for today, default window). Cached until the
    complete-day sales change (a live bill today doesn't change them)."""
    from omnichain.cache import memo
    from omnichain.forecasting.predict import sales_key
    as_of = config.today()

    def compute():
        start = (as_of - timedelta(days=SHARE_WINDOW_DAYS)).isoformat()
        totals: dict[str, dict[str, float]] = {}
        weight = {}
        for sku, hub, day, units in conn.execute(
                "SELECT sku_id, hub_name, sale_date, units FROM hub_daily_sales WHERE sale_date >= ? AND sale_date < ?",
                (start, as_of.isoformat())):
            if hub not in hubs:
                continue
            w = weight.get(day)
            if w is None:
                w = weight[day] = 0.5 ** ((as_of - date.fromisoformat(day)).days / HALF_LIFE_DAYS)
            t = totals.setdefault(sku, dict.fromkeys(hubs, 0.0))
            t[hub] += units * w
        out = {}
        for sku, t in totals.items():
            s = sum(t.values())
            if s > 0:
                out[sku] = {h: v / s for h, v in t.items()}
        return out
    return memo("hub_shares_all", (hubs, as_of.isoformat()) + sales_key(conn), compute, copy_result=False)


def learned_shares(conn: sqlite3.Connection, sku_id: str, hubs: list[str], as_of: date | None = None,
                   window: int = SHARE_WINDOW_DAYS) -> dict[str, float] | None:
    """Recency-weighted share of units each hub sold in the `window` days before `as_of`."""
    if not has_hub_sales(conn):
        return None
    if as_of is None and window == SHARE_WINDOW_DAYS:
        got = _all_learned(conn, tuple(hubs)).get(sku_id)
        return dict(got) if got else None
    as_of = as_of or config.today()
    start = (as_of - timedelta(days=window)).isoformat()
    totals = {h: 0.0 for h in hubs}
    for hub, day, units in conn.execute(
            "SELECT hub_name, sale_date, units FROM hub_daily_sales WHERE sku_id = ? AND sale_date >= ? AND sale_date < ?",
            (sku_id, start, as_of.isoformat())):
        if hub in totals:
            age = (as_of - date.fromisoformat(day)).days
            totals[hub] += units * 0.5 ** (age / HALF_LIFE_DAYS)
    s = sum(totals.values())
    return {h: v / s for h, v in totals.items()} if s > 0 else None


def hub_shares(conn: sqlite3.Connection, sku_id: str, hubs: list[str]) -> tuple[dict[str, float], str]:
    """(shares, source) with source 'learned' or 'plan'."""
    learned = learned_shares(conn, sku_id, hubs)
    return (learned, "learned") if learned else (_plan(conn, sku_id, hubs), "plan")


def share_backtest(conn: sqlite3.Connection, sku_id: str, hubs: list[str], windows: int = 3, days: int = 28) -> dict | None:
    """Hub-level error (WAPE %) of learned vs plan shares over the last `windows` 4-week periods."""
    if not has_hub_sales(conn):
        return None
    plan = _plan(conn, sku_id, hubs)
    today = config.today()
    err = {"learned": 0.0, "plan": 0.0}
    actual_total = 0.0
    for w in range(windows, 0, -1):
        start = today - timedelta(days=w * days)
        end = start + timedelta(days=days)
        learned = learned_shares(conn, sku_id, hubs, as_of=start)
        if not learned:
            continue
        rows = conn.execute(
            "SELECT hub_name, SUM(units) FROM hub_daily_sales WHERE sku_id = ? AND sale_date >= ? AND sale_date < ? GROUP BY hub_name",
            (sku_id, start.isoformat(), end.isoformat())).fetchall()
        by_hub = {h: u for h, u in rows}
        network = sum(by_hub.values())
        for h in hubs:
            actual = by_hub.get(h, 0)
            actual_total += actual
            err["learned"] += abs(network * learned[h] - actual)
            err["plan"] += abs(network * plan[h] - actual)
    if not actual_total:
        return None
    lw, pw = 100 * err["learned"] / actual_total, 100 * err["plan"] / actual_total
    return {"learned_wape_pct": round(lw, 1), "plan_wape_pct": round(pw, 1),
            "improvement_pct": round(100 * (pw - lw) / pw, 1) if pw else 0.0, "windows": windows}


def hub_history(conn: sqlite3.Connection, sku_id: str, hub: str, days: int = 56) -> list[dict]:
    start = (config.today() - timedelta(days=days)).isoformat()
    return [{"d": d, "u": u} for d, u in conn.execute(
        "SELECT sale_date, units FROM hub_daily_sales WHERE sku_id = ? AND hub_name = ? AND sale_date >= ? ORDER BY sale_date",
        (sku_id, hub, start))]
