"""Control-tower snapshot: everything that needs attention today, ranked."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

from omnichain import config
from omnichain.services.clearance import clearance_plan
from omnichain.services.inventory import forecast_stockout_and_expiry
from omnichain.services.procurement import PENDING, list_drafts
from omnichain.services.transfers import suggest_transfers
from omnichain.services.shipments import (
    VERDICT_INSPECT,
    VERDICT_QUARANTINE,
    cold_chain_status,
    shipment_row,
    timing_status,
)

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}


def control_tower_snapshot(conn: sqlite3.Connection, include_forecast: bool = True) -> dict:
    from omnichain.cache import memo, state_key
    return memo("snapshot", (include_forecast,) + state_key(), lambda: _control_tower_snapshot(conn, include_forecast))


def _control_tower_snapshot(conn: sqlite3.Connection, include_forecast: bool = True) -> dict:
    today = config.today()
    alerts: list[dict] = []

    # Shipments: in transit, or delivered in the last 7 days (so recent cold-chain issues still show)
    recent = (today - timedelta(days=7)).isoformat()
    for (sid,) in conn.execute(
        "SELECT shipment_id FROM shipments WHERE status = 'IN_TRANSIT' OR actual_arrival >= ? ORDER BY shipment_id",
        (recent,),
    ):
        row = shipment_row(conn, sid)
        timing = timing_status(row, today)
        cold = cold_chain_status(conn, row)
        if cold["verdict"] == VERDICT_QUARANTINE:
            alerts.append({"severity": "CRITICAL", "type": "COLD_CHAIN_EXCURSION", "ref": sid,
                           "detail": f"{row['sku_id']} from {row['supplier_id']}: peak {cold['peak_c']} C vs max "
                                     f"{cold['allowed_range_c'][1]} C, {cold['minutes_outside_range']} min outside range. Quarantine."})
        elif cold["verdict"] == VERDICT_INSPECT:
            alerts.append({"severity": "MEDIUM", "type": "COLD_CHAIN_BLIP", "ref": sid,
                           "detail": f"{row['sku_id']}: {cold['minutes_outside_range']} min outside range "
                                     f"(peak {cold['peak_c']} C). QA inspection on receipt."})
        if timing.get("overdue"):
            alerts.append({"severity": "HIGH", "type": "SHIPMENT_OVERDUE", "ref": sid,
                           "detail": f"{row['qty_ordered']} x {row['sku_id']} from {row['supplier_id']} "
                                     f"expected {row['expected_arrival']}, {timing['overdue_days']} day(s) late."})

    # Stock position per SKU
    for sku in conn.execute(
        """SELECT s.sku_id, s.sku_name, s.safety_stock,
                  COALESCE(SUM(CASE WHEN b.expiry_date >= ? THEN b.quantity_on_hand END), 0) AS usable
           FROM skus s LEFT JOIN inventory_batches b USING (sku_id) GROUP BY s.sku_id ORDER BY s.sku_id""",
        (today.isoformat(),),
    ):
        if sku["usable"] < sku["safety_stock"]:
            alerts.append({"severity": "HIGH", "type": "BELOW_SAFETY_STOCK", "ref": sku["sku_id"],
                           "detail": f"{sku['sku_name']}: {sku['usable']} usable vs safety stock {sku['safety_stock']}."})

    for b in conn.execute(
        """SELECT b.batch_id, b.sku_id, b.bin_id, b.quantity_on_hand, b.expiry_date FROM inventory_batches b
           WHERE b.quantity_on_hand > 0 AND b.expiry_date <= ? ORDER BY b.expiry_date""",
        ((today + timedelta(days=config.NEAR_EXPIRY_DAYS)).isoformat(),),
    ):
        days = (date.fromisoformat(b["expiry_date"]) - today).days
        if days < 0:
            alerts.append({"severity": "HIGH", "type": "EXPIRED_STOCK", "ref": b["batch_id"],
                           "detail": f"{b['quantity_on_hand']} x {b['sku_id']} in {b['bin_id']} expired {b['expiry_date']}. Remove from sellable stock."})
        else:
            alerts.append({"severity": "MEDIUM", "type": "NEAR_EXPIRY", "ref": b["batch_id"],
                           "detail": f"{b['quantity_on_hand']} x {b['sku_id']} in {b['bin_id']} expires in {days} day(s)."})

    if include_forecast:
        for (sku_id,) in conn.execute("SELECT sku_id FROM skus ORDER BY sku_id"):
            f = forecast_stockout_and_expiry(conn, sku_id, copy=False)
            p, r = f["projection"], f["replenishment"]
            if r["urgency"] in ("CRITICAL", "HIGH") and p["days_until_stockout"] is not None and p["days_until_stockout"] <= 14:
                alerts.append({"severity": r["urgency"], "type": "PROJECTED_STOCKOUT", "ref": sku_id,
                               "detail": f"Stockout projected on {p['stockout_date']} ({p['days_until_stockout']} days); "
                                         f"best supplier lead time {r['recommended_supplier']['lead_time_days']} days. "
                                         f"Suggested order {r['suggested_order_qty']} units from {r['recommended_supplier']['supplier_id']}."})

    if include_forecast:
        for prod in clearance_plan(conn)["products"]:
            at_risk = prod["batches_at_risk"]
            if not at_risk:
                continue
            units = sum(b["units_at_risk"] for b in at_risk)
            value = sum(b["value_at_risk_inr"] for b in at_risk)
            recover = sum(b["recommended"]["extra_revenue_inr"] for b in at_risk if b["recommended"])
            soonest = min(b["days_left"] for b in at_risk)
            alerts.append({"severity": "HIGH" if soonest <= 2 else "MEDIUM", "type": "PROJECTED_WASTE", "ref": prod["sku_id"],
                           "detail": f"{units} units of {prod['sku_id']} (Rs {value:,} at cost) will expire unsold, checked hub by hub; "
                                     f"the clearance plan recovers Rs {recover:,}. See suggest_clearance_actions.",
                           "clearance": {"units": units, "value": value, "recover": recover, "soonest_days": soonest,
                                         "first": at_risk[0]}})

    if include_forecast:
        for t in suggest_transfers(conn)["suggestions"]:
            alerts.append({"severity": t["urgency"], "type": "TRANSFER_SUGGESTED", "ref": t["sku_id"],
                           "detail": f"{t['to_hub']} has {t['receiver_cover_days_now']} days of {t['sku_id']} left; "
                                     f"move {t['qty']} units from {t['from_hub']} (arrives {t['arrives']}).",
                           "transfer": t})

    alerts.sort(key=lambda a: (SEVERITY_ORDER[a["severity"]], a["type"], a["ref"]))
    pending_orders = {r[0]: r[1] for r in conn.execute(
        "SELECT hub_name, COUNT(*) FROM sales_orders WHERE status = 'PENDING' GROUP BY hub_name")}
    counts = {s: sum(a["severity"] == s for a in alerts) for s in SEVERITY_ORDER}
    return {
        "as_of": today.isoformat(),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": counts,
        "alerts": alerts,
        "pending_sales_orders_by_hub": pending_orders,
        "po_drafts_awaiting_approval": len(list_drafts(PENDING)),
    }
