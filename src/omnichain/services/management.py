"""The owner's and director's view: money and service, month by month.

Values use the best supplier's unit cost for stock and the Settings margin for sales
(selling price = cost x (1 + margin)), because the demo has no invoice prices. With
your own data, import prices and sales and these become your real numbers.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, timedelta

from omnichain import config


def _months(today: date, n: int) -> list[str]:
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


def management_view(conn: sqlite3.Connection) -> dict:
    from omnichain.cache import memo, state_key
    return memo("management", state_key(), lambda: _management_view(conn))


def _management_view(conn: sqlite3.Connection) -> dict:
    from omnichain.forecasting.accuracy import backtest_weeks
    from omnichain.services.clearance import clearance_plan
    from omnichain.services.inventory import forecast_stockout_and_expiry
    from omnichain.services.procurement import APPROVED, list_drafts
    from omnichain.services.suppliers import supplier_trend

    today = config.today()
    margin = float(config.rule("GROSS_MARGIN_PCT")) / 100
    cost = {r[0]: r[1] for r in conn.execute("SELECT sku_id, MIN(unit_cost_inr) FROM supplier_catalogue GROUP BY sku_id")}
    skus = {r["sku_id"]: dict(r) for r in conn.execute("SELECT * FROM skus ORDER BY sku_id")}

    # Sales value by month (estimated from units x price)
    months = _months(today, 13)
    rev = defaultdict(float)
    for sku, d, u in conn.execute("SELECT sku_id, sale_date, units FROM daily_sales WHERE sale_date >= ?", (months[0] + "-01",)):
        rev[d[:7]] += u * cost.get(sku, 0) * (1 + margin)
    revenue = [{"month": m, "value": round(rev.get(m, 0)), "partial": m == months[-1]} for m in months]
    d30 = (today - timedelta(days=30)).isoformat()
    d60 = (today - timedelta(days=60)).isoformat()
    last30 = sum(u * cost.get(s, 0) * (1 + margin) for s, u in conn.execute(
        "SELECT sku_id, SUM(units) FROM daily_sales WHERE sale_date >= ? GROUP BY sku_id", (d30,)))
    prev30 = sum(u * cost.get(s, 0) * (1 + margin) for s, u in conn.execute(
        "SELECT sku_id, SUM(units) FROM daily_sales WHERE sale_date >= ? AND sale_date < ? GROUP BY sku_id", (d60, d30)))
    ly0, ly1 = (today - timedelta(days=395)).isoformat(), (today - timedelta(days=365)).isoformat()
    last_year = sum(u * cost.get(s, 0) * (1 + margin) for s, u in conn.execute(
        "SELECT sku_id, SUM(units) FROM daily_sales WHERE sale_date >= ? AND sale_date < ? GROUP BY sku_id", (ly0, ly1)))

    # Spend with suppliers by month (from deliveries ordered) + approved purchase orders
    spend = defaultdict(float)
    for sup, sku, qty, d in conn.execute(
            "SELECT s.supplier_id, s.sku_id, s.qty_ordered, s.dispatched_on FROM shipments s WHERE s.dispatched_on >= ?",
            (months[-7] + "-01",)):
        c = conn.execute("SELECT unit_cost_inr FROM supplier_catalogue WHERE supplier_id = ? AND sku_id = ?", (sup, sku)).fetchone()
        spend[d[:7]] += qty * (c[0] if c else cost.get(sku, 0))
    approved = [p for p in list_drafts(APPROVED, details=True)]
    for p in approved:
        spend[(p.get("approval", {}).get("decided_at") or today.isoformat())[:7]] += p["total_value_inr"]

    # Stock: value, cover, buffers, expiry risk, run-out risk
    products, stock_value, buffer_now, buffer_suggested, at_risk = [], 0.0, 0.0, 0.0, 0
    for sku_id, s in skus.items():
        f = forecast_stockout_and_expiry(conn, sku_id, copy=False)
        on_hand = f["stock"]["on_hand_usable"]
        c = cost.get(sku_id, 0)
        daily = f["demand_forecast"]["avg_daily_next_28d"]
        rb = f["replenishment"].get("recommended_buffer")
        val = on_hand * c
        stock_value += val
        buffer_now += s["safety_stock"] * c
        buffer_suggested += (rb["units"] if rb else s["safety_stock"]) * c
        risky = f["projection"]["days_until_stockout"] is not None and f["projection"]["days_until_stockout"] <= 14
        at_risk += risky
        sold30 = conn.execute("SELECT COALESCE(SUM(units),0) FROM daily_sales WHERE sku_id = ? AND sale_date >= ?", (sku_id, d30)).fetchone()[0]
        sold_prev = conn.execute("SELECT COALESCE(SUM(units),0) FROM daily_sales WHERE sku_id = ? AND sale_date >= ? AND sale_date < ?",
                                 (sku_id, d60, d30)).fetchone()[0]
        products.append({"sku_id": sku_id, "sku_name": s["sku_name"], "stock_units": on_hand, "stock_value": round(val),
                         "cover_days": round(on_hand / daily, 1) if daily else None, "sales_30d_value": round(sold30 * c * (1 + margin)),
                         "sales_change_pct": round((sold30 - sold_prev) / sold_prev * 100, 1) if sold_prev else None,
                         "runs_out": f["projection"]["stockout_date"], "buffer": s["safety_stock"],
                         "suggested_buffer": rb["units"] if rb else None})
    daily_cogs = sum(p["sales_30d_value"] for p in products) / (1 + margin) / 30 if products else 0
    clear = clearance_plan(conn)["totals"]

    # Service: on time & in full across all suppliers, by month
    otif_m = defaultdict(lambda: [0, 0])
    for (sid,) in conn.execute("SELECT supplier_id FROM suppliers"):
        for m in supplier_trend(conn, sid)["months"]:
            if m["otif_pct"] is not None:
                otif_m[m["month"]][0] += m["otif_pct"] * m["delivered"] / 100
                otif_m[m["month"]][1] += m["delivered"]
    otif = [{"month": m, "otif_pct": round(v[0] / v[1] * 100, 1) if v[1] else None, "deliveries": v[1]}
            for m, v in sorted(otif_m.items())]
    full = [o for o in otif if o["month"] != today.strftime("%Y-%m") and o["otif_pct"] is not None]
    acc = backtest_weeks() or {}
    return {
        "as_of": today.isoformat(), "margin_pct": margin * 100,
        "kpis": {
            "sales_30d": round(last30), "sales_prev_30d": round(prev30),
            "sales_change_pct": round((last30 - prev30) / prev30 * 100, 1) if prev30 else None,
            "sales_vs_last_year_pct": round((last30 - last_year) / last_year * 100, 1) if last_year else None,
            "stock_value": round(stock_value), "stock_days": round(stock_value / daily_cogs, 1) if daily_cogs else None,
            "expiry_value_at_risk": clear["value_at_risk_inr"], "expiry_recoverable": clear["recoverable_inr"],
            "products_running_out_14d": at_risk, "products": len(products),
            "otif_last_full_month": full[-1]["otif_pct"] if full else None,
            "otif_month_before": full[-2]["otif_pct"] if len(full) > 1 else None,
            "forecast_weekly_error_pct": acc.get("model_err_pct"), "baseline_weekly_error_pct": acc.get("avg_err_pct"),
            "buffer_value_now": round(buffer_now), "buffer_value_suggested": round(buffer_suggested),
        },
        "revenue_by_month": revenue,
        "spend_by_month": [{"month": m, "value": round(spend.get(m, 0))} for m in months[-7:]],
        "otif_by_month": otif,
        "products": sorted(products, key=lambda p: -p["stock_value"]),
        "note": "Sales value = units sold x best supplier cost x (1 + margin on Settings). Import your own prices and sales for real figures.",
    }
