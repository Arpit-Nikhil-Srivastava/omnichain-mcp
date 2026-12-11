"""Stockout and expiry projection with FEFO (First-Expired, First-Out).

Day-by-day simulation over the next SIM_DAYS days:
  1. inbound shipments land on their expected date (overdue ones: tomorrow);
     shipments whose logger says QUARANTINE are NOT counted as stock;
     approved purchase orders count as stock arriving on their delivery date
  2. forecast demand (x demand_multiplier) is served from the batch that
     expires first
  3. whatever is left in a batch after its expiry date is written off as waste
The first day demand cannot be fully served is the projected stockout.
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from omnichain import config
from omnichain.forecasting.predict import forecast_demand
from omnichain.services import OmniChainError
from omnichain.services.procurement import open_purchase_orders
from omnichain.services.shipments import VERDICT_QUARANTINE, cold_chain_status, shipment_row
from omnichain.services.suppliers import compare_suppliers

SIM_DAYS = 60


@dataclass
class Lot:
    lot_id: str
    location: str
    qty: float
    expiry: date
    arrives: date
    source: str                 # "on_hand" or "inbound"
    sold: float = 0.0
    wasted: float = 0.0


def _lots(conn: sqlite3.Connection, sku: sqlite3.Row, today: date, include_inbound: bool) -> tuple[list[Lot], list[dict], list[dict]]:
    lots, expired, excluded = [], [], []
    for b in conn.execute(
        """SELECT b.*, w.hub_name FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
           WHERE b.sku_id = ? AND b.quantity_on_hand > 0 ORDER BY b.expiry_date""",
        (sku["sku_id"],),
    ):
        exp = date.fromisoformat(b["expiry_date"])
        if exp < today:
            expired.append({"batch_id": b["batch_id"], "bin_id": b["bin_id"], "qty": b["quantity_on_hand"],
                            "expired_on": b["expiry_date"]})
            continue
        lots.append(Lot(b["batch_id"], f"{b['hub_name']} / {b['bin_id']}", b["quantity_on_hand"], exp, today, "on_hand"))

    if include_inbound:
        for s in conn.execute(
            "SELECT shipment_id FROM shipments WHERE sku_id = ? AND status = 'IN_TRANSIT' ORDER BY expected_arrival",
            (sku["sku_id"],),
        ):
            row = shipment_row(conn, s[0])
            verdict = cold_chain_status(conn, row)["verdict"]
            if verdict == VERDICT_QUARANTINE:
                excluded.append({"shipment_id": row["shipment_id"], "qty": row["qty_ordered"],
                                 "reason": "cold-chain excursion: will be quarantined"})
                continue
            arrives = max(date.fromisoformat(row["expected_arrival"]), today + timedelta(days=1))
            lots.append(Lot(row["shipment_id"], f"inbound to {row['destination_hub']}", row["qty_ordered"],
                            arrives + timedelta(days=sku["shelf_life_days"]), arrives, "inbound"))
        from omnichain.services.transfer_runs import arriving_lots
        for tid, hub, qty, arrives, exp in arriving_lots(conn, sku["sku_id"]):  # stock on a truck between hubs
            lots.append(Lot(tid, f"transfer to {hub}", qty, exp, max(arrives, today + timedelta(days=1)), "transfer"))
        for po in open_purchase_orders(sku["sku_id"]):  # approved but not yet shipped
            arrives = max(date.fromisoformat(po["expected_delivery"]), today + timedelta(days=1))
            lots.append(Lot(po["po_number"], f"on order from {po['supplier_name']}", po["quantity"],
                            arrives + timedelta(days=sku["shelf_life_days"]), arrives, "on_order"))
    return lots, expired, excluded


def _simulate(lots: list[Lot], demand: list[float], today: date) -> dict:
    stockout_day = None
    lost = 0.0
    opening: list[float] = []   # usable stock at the start of each day, before that day's demand
    for i, need in enumerate(demand):
        day = today + timedelta(days=i)
        opening.append(sum(l.qty - l.sold - l.wasted for l in lots if l.arrives <= day and l.expiry >= day))
        for lot in sorted((l for l in lots if l.arrives <= day and l.expiry >= day), key=lambda l: l.expiry):
            if need <= 0:
                break
            available = lot.qty - lot.sold - lot.wasted
            take = min(available, need)
            lot.sold += take
            need -= take
        if need > 1e-9:
            lost += need
            if stockout_day is None:
                stockout_day = i
        for lot in lots:
            if lot.expiry == day and lot.arrives <= day:
                lot.wasted += lot.qty - lot.sold - lot.wasted
    return {"stockout_day": stockout_day, "lost_units": lost, "opening_stock": opening}


def _state_key() -> tuple:
    """Changes whenever anything a forecast depends on changes (see omnichain.cache)."""
    from omnichain.cache import state_key
    return state_key()


def forecast_stockout_and_expiry(conn: sqlite3.Connection, sku_id: str, demand_multiplier: float = 1.0,
                                 include_inbound: bool = True, copy: bool = True) -> dict:
    """Cached wrapper: identical questions on unchanged data are answered instantly.
    copy=False returns the cached object itself: only for callers that never change it (it's faster
    when 200 products are read on every refresh)."""
    from omnichain.cache import memo, sku_state_key
    return memo("stock", (float(demand_multiplier), include_inbound) + sku_state_key(conn, sku_id),
                lambda: _forecast_stockout_and_expiry(conn, sku_id, demand_multiplier, include_inbound), copy_result=copy)


def _forecast_stockout_and_expiry(conn: sqlite3.Connection, sku_id: str, demand_multiplier: float = 1.0,
                                  include_inbound: bool = True) -> dict:
    if not 0 < demand_multiplier <= 5:
        raise OmniChainError("demand_multiplier must be between 0 and 5 (1.0 = forecast as is).")
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (sku_id,)).fetchone()
    if sku is None:
        ids = [r[0] for r in conn.execute("SELECT sku_id FROM skus ORDER BY 1")]
        raise OmniChainError(f"SKU '{sku_id}' not found. Known SKUs: {', '.join(ids)}")

    today = config.today()
    fc = forecast_demand(conn, sku_id, start=today)
    demand = [fc.units_on(today + timedelta(days=i)) * demand_multiplier for i in range(SIM_DAYS)]

    lots, expired, excluded = _lots(conn, sku, today, include_inbound)
    on_hand_usable = sum(l.qty for l in lots if l.source == "on_hand")
    sim = _simulate(lots, demand, today)

    # Reorder logic against the best-ranked supplier
    ranking = compare_suppliers(conn, sku_id)
    best = ranking["options"][0]
    lead = best["lead_time_days"]
    arrival = today + timedelta(days=lead)
    stock_at_arrival = sim["opening_stock"][lead]
    cover_days = lead + config.REVIEW_PERIOD_DAYS
    need_until_next_review = sum(demand[lead:cover_days])
    order_up_to = need_until_next_review + sku["safety_stock"]
    raw_qty = max(0.0, order_up_to - stock_at_arrival)
    sellable_before_expiry = sum(demand[lead:lead + sku["shelf_life_days"]])
    capped = raw_qty > sellable_before_expiry
    qty = min(raw_qty, sellable_before_expiry)
    qty = 0 if qty <= 0 else max(best["moq_units"], math.ceil(qty))

    stockout_day = sim["stockout_day"]
    reorder_needed = stock_at_arrival < sku["safety_stock"] or (stockout_day is not None and stockout_day <= cover_days)
    if stockout_day is not None and stockout_day < lead:
        urgency = "CRITICAL"   # even an order placed today arrives after the stockout
    elif reorder_needed:
        urgency = "HIGH"
    else:
        urgency = "OK"

    cost = best["unit_cost_inr"]
    buffer = recommended_buffer(sku_id, lead + config.REVIEW_PERIOD_DAYS, sku["safety_stock"], conn=conn,
                                supplier_id=best["supplier_id"], daily=sum(demand[:28]) / 28)
    batches = [{
        "lot": l.lot_id,
        "source": l.source,
        "location": l.location,
        "qty": int(l.qty),
        "available_from": l.arrives.isoformat(),
        "expiry_date": l.expiry.isoformat(),
        "days_to_expiry": (l.expiry - today).days,
        "projected_sold": round(l.sold, 1),
        "projected_waste_units": round(l.wasted, 1),
        "projected_waste_value_inr": round(l.wasted * cost),
        "spoilage_risk": l.wasted >= 1,
    } for l in sorted(lots, key=lambda l: l.expiry)]

    return {
        "sku_id": sku_id,
        "sku_name": sku["sku_name"],
        "as_of": today.isoformat(),
        "demand_forecast": {
            "method": fc.method,
            "note": fc.note,
            "demand_multiplier": demand_multiplier,
            "avg_daily_next_7d": round(sum(demand[:7]) / 7, 1),
            "avg_daily_next_28d": round(sum(demand[:28]) / 28, 1),
            "next_7_days": [round(u, 1) for u in demand[:7]],
        },
        "stock": {
            "on_hand_usable": int(on_hand_usable),
            "safety_stock": sku["safety_stock"],
            "below_safety_stock_now": on_hand_usable < sku["safety_stock"],
            "inbound_counted": [{"shipment": l.lot_id, "qty": int(l.qty), "arrives": l.arrives.isoformat()}
                                for l in lots if l.source == "inbound"],
            "on_order": [{"po_number": l.lot_id, "qty": int(l.qty), "arrives": l.arrives.isoformat()}
                         for l in lots if l.source == "on_order"],
            "between_hubs": [{"transfer_id": l.lot_id, "qty": int(l.qty), "arrives": l.arrives.isoformat(), "to": l.location}
                             for l in lots if l.source == "transfer"],
            "inbound_excluded": excluded,
            "expired_still_on_hand": expired,
        },
        "projection": {
            "days_until_stockout": stockout_day,
            "stockout_date": (today + timedelta(days=stockout_day)).isoformat() if stockout_day is not None else None,
            "simulated_days": SIM_DAYS,
            "lost_sales_units_if_no_reorder": round(sim["lost_units"], 1),
            "total_projected_waste_units": round(sum(l.wasted for l in lots), 1),
        },
        "fefo_sequence": batches,
        "replenishment": {
            "urgency": urgency,
            "reorder_needed": reorder_needed,
            "recommended_supplier": {k: best[k] for k in ("supplier_id", "name", "lead_time_days", "unit_cost_inr", "moq_units", "score")},
            "if_ordered_today_arrives": arrival.isoformat(),
            "projected_stock_at_arrival": round(stock_at_arrival, 1),
            "suggested_order_qty": qty,
            "suggested_order_value_inr": round(qty * cost),
            "capped_by_shelf_life": capped,
            "recommended_buffer": buffer,
            "logic": (f"order-up-to = demand for {config.REVIEW_PERIOD_DAYS} days after arrival + safety stock "
                      f"- stock left on arrival; rounded up to MOQ; capped at what can sell before expiry"),
        },
    }


def recommended_buffer(sku_id: str, days: int, current: int, conn: sqlite3.Connection | None = None,
                       supplier_id: str | None = None, daily: float | None = None) -> dict | None:
    """Data-driven safety stock: how far off the forecast was over `days`-day spans in the backtest
    (weeks the model never saw), times the z-score of the target in-stock rate (Settings).
    days = supplier lead time + days between ordering rounds: the span an order must cover.

    With conn given, two refinements (both can be switched off on Settings):
      * class targets: A products get a higher in-stock target, C products a lower one (ABC-XYZ)
      * late trucks: the spread of the supplier's real delivery times adds  daily x spread  units of
        uncertainty, combined with the forecast's:  sd = sqrt(sd_forecast^2 + (daily x sd_lead)^2)"""
    from statistics import NormalDist

    from omnichain.forecasting.predict import load_bundle
    bundle = load_bundle()
    u = ((bundle or {}).get("uncertainty") or {}).get(sku_id)
    if not u or not u.get("error_sd_by_days"):
        return None
    pts = sorted((int(k), v) for k, v in u["error_sd_by_days"].items())
    if days <= pts[0][0]:
        sd = pts[0][1] * (days / pts[0][0]) ** 0.5
    elif days >= pts[-1][0]:
        sd = pts[-1][1] * (days / pts[-1][0]) ** 0.5
    else:
        for (d0, s0), (d1, s1) in zip(pts, pts[1:]):
            if d0 <= days <= d1:
                sd = s0 + (s1 - s0) * (days - d0) / (d1 - d0)
                break
    level = float(config.rule("SERVICE_LEVEL_PCT"))
    cls, lead_sd = None, 0.0
    if conn is not None:
        from omnichain.services.classes import class_of, class_service_level
        c = class_of(conn, sku_id)
        if c:
            cls = c["cls"]
            level = class_service_level(c["abc"])
        if supplier_id and daily and config.rule("PLAN_WITH_REAL_LEAD_TIMES"):
            from omnichain.services.leadtimes import for_line
            lt = for_line(conn, supplier_id, sku_id)
            if lt:
                lead_sd = float(lt["spread_days"])
    forecast_sd = sd
    sd = (forecast_sd ** 2 + ((daily or 0) * lead_sd) ** 2) ** 0.5
    z = NormalDist().inv_cdf(level / 100)
    units = max(0, math.ceil(z * sd))
    parts = [f"The forecast's error over {days} days (supplier lead time + days between orders) has a spread "
             f"of about {forecast_sd:.0f} units in the backtest"]
    if lead_sd:
        parts.append(f"the supplier's trucks vary by about {lead_sd:.1f} days ({(daily or 0) * lead_sd:.0f} units of sales)")
    target = f"{level:g}% of order cycles" + (f" (class {cls})" if cls else "")
    return {"units": units, "current": current, "service_level_pct": level, "covers_days": days,
            "forecast_error_sd": round(forecast_sd, 1), "lead_time_sd_days": round(lead_sd, 2),
            "total_sd": round(sd, 1), "product_class": cls,
            "explain": "; ".join(parts) + f"; keeping {units} covers {target}."}
