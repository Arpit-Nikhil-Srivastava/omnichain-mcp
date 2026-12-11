"""Order promising: "Can we deliver 200 units to Gurugram by Friday?"

For the hub and date asked, it counts what can be given to this customer
without starving everyone else (available-to-promise):

    stock in that hub that is still good on the day (2+ days of shelf life left)
  + clean trucks arriving there before the day (quarantined loads don't count)
  - units already promised to open customer orders at that hub
  - what the hub's regular customers will buy until then (per-hub forecast)
  - that hub's part of the safety stock
Because regular customers keep buying, stock free on an early date can be gone
by a later one: then it says the order could ship earlier from stock.

If that isn't enough it tries, in order: a transfer of spare stock from the
other hub (only stock above the donor's own needs, and only if the truck can
arrive in time), then a new purchase order from the best supplier (if its lead
time fits). It also gives the earliest date the full quantity could be
delivered. Nothing is changed unless a person presses "Promise and save",
which creates the customer order (create_promised_order).
"""

from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.forecasting.hubs import hub_shares
from omnichain.forecasting.predict import forecast_demand
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.procurement import open_purchase_orders
from omnichain.services.shipments import VERDICT_QUARANTINE, cold_chain_status, shipment_row
from omnichain.services.suppliers import compare_suppliers

MIN_SHELF_DAYS_ON_DELIVERY = 2
MAX_HORIZON_DAYS = 45


AFTER_CHECK_DAYS = 0   # >0: the units must also stay free for this many days after delivery (stricter)


def _hub_data(conn: sqlite3.Connection, sku_id: str, hub: str) -> dict:
    """Everything about one hub that doesn't change with the date asked (read once)."""
    batches = [(r[0], date.fromisoformat(r[1])) for r in conn.execute(
        """SELECT b.quantity_on_hand, b.expiry_date FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
           WHERE b.sku_id = ? AND w.hub_name = ? AND b.quantity_on_hand > 0""", (sku_id, hub))]
    inbound = []
    for (sid,) in conn.execute("SELECT shipment_id FROM shipments WHERE sku_id = ? AND destination_hub = ? AND status = 'IN_TRANSIT'",
                               (sku_id, hub)):
        row = shipment_row(conn, sid)
        inbound.append((row["qty_ordered"], date.fromisoformat(row["expected_arrival"]),
                        cold_chain_status(conn, row)["verdict"] == VERDICT_QUARANTINE))
    from omnichain.services.transfer_runs import arriving_lots
    inbound += [(q, arr, False) for _, to, q, arr, _e in arriving_lots(conn, sku_id) if to == hub]
    committed = conn.execute(
        """SELECT COALESCE(SUM(l.quantity), 0) FROM sales_order_lines l JOIN sales_orders o USING (order_id)
           WHERE l.sku_id = ? AND o.hub_name = ? AND o.status = 'PENDING'""", (sku_id, hub)).fetchone()[0]
    return {"batches": batches, "inbound": inbound, "committed": int(committed)}


def _free(data: dict, sku, share: float, daily: list[float], day: date) -> dict:
    """Projected units free to promise at the hub on `day`."""
    today = config.today()
    days = max((day - today).days, 0)
    good = day + timedelta(days=MIN_SHELF_DAYS_ON_DELIVERY)
    on_hand = sum(q for q, exp in data["batches"] if exp >= good)
    inbound = sum(q for q, arr, bad in data["inbound"] if not bad and arr < day)
    quarantined = sum(q for q, arr, bad in data["inbound"] if bad and arr < day)
    demand = sum(daily[:days]) * share
    safety = sku["safety_stock"] * share
    free = on_hand + inbound - data["committed"] - demand - safety
    return {"on_hand": int(on_hand), "inbound": int(inbound), "quarantined_inbound": int(quarantined),
            "committed": data["committed"], "regular_demand": round(demand), "safety_share": round(safety),
            "free": math.floor(free), "daily": (daily[days] if days < len(daily) else daily[-1]) * share}


def _atp(data, sku, share, daily, day: date) -> tuple[int, dict]:
    """Free on the day (and, with AFTER_CHECK_DAYS, never less than that in the days after)."""
    pos = _free(data, sku, share, daily, day)
    worst = min(_free(data, sku, share, daily, day + timedelta(days=k))["free"] for k in range(0, AFTER_CHECK_DAYS + 1))
    return max(0, worst), pos


def _plan_for(sku, hub, qty, by: date, hubs, shares, daily, best, data) -> dict:
    """What can be done for `qty` by `by`, using hub stock, then a transfer, then a new PO."""
    today = config.today()
    atp, here = _atp(data[hub], sku, shares[hub], daily, by)
    from_stock = min(qty, atp)
    left = qty - from_stock
    transfer, donor = 0, None
    transfer_days = config.rule("HUB_TRANSFER_DAYS")
    if left > 0 and today + timedelta(days=transfer_days) <= by:
        for other in hubs:
            if other == hub:
                continue
            spare, pos = _atp(data[other], sku, shares[other], daily, by)
            spare = max(0, math.floor(spare - pos["daily"] * config.rule("DONOR_KEEP_COVER_DAYS")))
            if spare > 0:
                transfer, donor = min(left, spare), other
                break
    left -= transfer
    po_qty = 0
    po_arrives = today + timedelta(days=best["lead_time_days"])
    if left > 0 and po_arrives <= by:
        po_qty = max(left, best["moq_units"])
        left = 0
    return {"from_stock": from_stock, "transfer": transfer, "transfer_from": donor, "new_order": po_qty,
            "new_order_arrives": po_arrives.isoformat() if po_qty else None, "short": left, "hub_position": here,
            "free_at_hub": atp}


def promise_order(conn: sqlite3.Connection, sku_id: str, quantity: int, hub: str, need_by: str | date) -> dict:
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (sku_id,)).fetchone()
    if sku is None:
        raise OmniChainError(f"SKU '{sku_id}' not found.")
    hubs = [r[0] for r in conn.execute("SELECT hub_name FROM hubs ORDER BY hub_name")]
    if hub not in hubs:
        raise OmniChainError(f"Hub '{hub}' not found. Choose one of: {', '.join(hubs)}.")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
        raise OmniChainError("Quantity must be a whole number above 0.")
    if quantity > 100000:
        raise OmniChainError("That quantity is too large to check (100,000 units at most).")
    today = config.today()
    try:
        by = need_by if isinstance(need_by, date) else date.fromisoformat(str(need_by))
    except ValueError:
        raise OmniChainError("need_by must be a date like 2026-12-18.") from None
    if by < today:
        raise OmniChainError("The date has already passed.")
    if (by - today).days > MAX_HORIZON_DAYS:
        raise OmniChainError(f"Pick a date within {MAX_HORIZON_DAYS} days; forecasts further out are not reliable.")

    shares, share_source = hub_shares(conn, sku_id, hubs)
    fc = forecast_demand(conn, sku_id, start=today, days=MAX_HORIZON_DAYS + AFTER_CHECK_DAYS + 1)
    daily = [u for _, u in fc.daily]
    cmp = compare_suppliers(conn, sku_id)
    best = next(o for o in cmp["options"] if o["supplier_id"] == cmp["recommended_supplier_id"])

    data = {h: _hub_data(conn, sku_id, h) for h in hubs}
    plan = _plan_for(sku, hub, quantity, by, hubs, shares, daily, best, data)
    if plan["short"] == 0 and plan["transfer"] == 0 and plan["new_order"] == 0:
        status = "YES"
    elif plan["short"] == 0 and plan["new_order"] == 0:
        status = "YES_WITH_TRANSFER"
    elif plan["short"] == 0:
        status = "YES_IF_ORDERED_TODAY"
    elif plan["from_stock"] + plan["transfer"] > 0:
        status = "PARTIAL"
    else:
        status = "NO"

    earliest = None
    for d in range(0, MAX_HORIZON_DAYS + 1):
        day = today + timedelta(days=d)
        p = _plan_for(sku, hub, quantity, day, hubs, shares, daily, best, data)
        if p["short"] == 0 and p["new_order"] == 0:  # without waiting on a new order
            earliest = {"date": day.isoformat(), "how": "stock" if p["transfer"] == 0 else "transfer"}
            break
        if p["short"] == 0 and earliest is None:
            earliest = {"date": day.isoformat(), "how": "new_order"}
            break

    hp = plan["hub_position"]
    po_on_order = sum(p["quantity"] for p in open_purchase_orders(sku_id) if p["expected_delivery"] < by.isoformat())
    lines = [
        f"{hub} has {hp['on_hand']} units that will still be good on {by:%d %b}"
        + (f", plus {hp['inbound']} arriving by truck before then" if hp["inbound"] else "") + ".",
    ]
    if hp["quarantined_inbound"]:
        lines.append(f"{hp['quarantined_inbound']} units on a truck that got too warm are not counted.")
    if hp["committed"]:
        lines.append(f"{hp['committed']} units are already promised to open orders at this hub.")
    lines.append(f"Regular customers will buy about {hp['regular_demand']} units there until then, "
                 f"and {hp['safety_share']} units are kept as the hub's buffer. Free to promise: "
                 f"{plan['free_at_hub']} units.")
    if plan["transfer"]:
        lines.append(f"{plan['transfer']} units can come from {plan['transfer_from']} (its spare stock; the truck takes "
                     f"{config.rule('HUB_TRANSFER_DAYS')} days).")
    if plan["new_order"]:
        lines.append(f"A new order of {plan['new_order']} from {best['name']} placed today arrives {plan['new_order_arrives']}.")
    ship_early = (earliest and earliest["how"] != "new_order" and earliest["date"] < by.isoformat()
                  and status not in ("YES", "YES_WITH_TRANSFER"))
    if ship_early:
        lines.append(f"Shipping earlier works: on {earliest['date']} the full quantity is free "
                     f"({'from stock' if earliest['how'] == 'stock' else 'with a transfer'}); waiting longer, regular sales use it up.")
    if po_on_order:
        lines.append(f"{po_on_order} units on approved purchase orders are not assigned to a hub yet, so they are not counted.")

    out = {
        "sku_id": sku_id, "sku_name": sku["sku_name"], "hub": hub, "quantity": quantity, "need_by": by.isoformat(),
        "status": status, "can_promise_by_date": plan["from_stock"] + plan["transfer"] + (plan["new_order"] and min(plan["new_order"], quantity - plan["from_stock"] - plan["transfer"])),
        "plan": {k: plan[k] for k in ("from_stock", "transfer", "transfer_from", "new_order", "new_order_arrives", "short")},
        "earliest_full_date": earliest, "ship_early": bool(ship_early),
        "hub_position": {k: hp[k] for k in ("on_hand", "inbound", "quarantined_inbound", "committed", "regular_demand", "safety_share")},
        "free_to_promise_at_hub": plan["free_at_hub"],
        "demand_share": round(shares[hub], 2), "share_source": share_source,
        "best_supplier": {k: best[k] for k in ("supplier_id", "name", "lead_time_days", "moq_units", "unit_cost_inr")},
        "explanation": lines,
        "how_it_works": ("Available to promise = good stock at the hub + clean trucks arriving before the date - open customer "
                         "orders - forecast sales to regular customers until then - the hub's buffer, Shortfalls are covered by a "
                         "transfer of spare stock from the other hub, then by a new order if the supplier's lead time fits."),
    }
    return out


def create_promised_order(conn: sqlite3.Connection, sku_id: str, quantity: int, hub: str, need_by: str,
                          customer: str, by: str) -> dict:
    """Save a promise as a customer order (status PENDING) so the stock is reserved for it."""
    by = (by or "").strip()
    customer = (customer or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every promise is recorded.")
    if len(customer) < 2:
        raise OmniChainError("Enter the customer's name.")
    check = promise_order(conn, sku_id, quantity, hub, need_by)
    if check["status"] not in ("YES", "YES_WITH_TRANSFER"):
        raise OmniChainError("This can't be promised from stock or a transfer by that date. "
                             "Promise the earliest date shown, or order more first.")
    n = conn.execute("SELECT COUNT(*) FROM sales_orders").fetchone()[0]
    order_id = f"ORD-{1001 + n}"
    while conn.execute("SELECT 1 FROM sales_orders WHERE order_id = ?", (order_id,)).fetchone():
        n += 1
        order_id = f"ORD-{1001 + n}"
    conn.execute("INSERT INTO sales_orders VALUES (?,?,?,?,?)", (order_id, hub, customer[:80], config.today().isoformat(), "PENDING"))
    conn.execute("INSERT INTO sales_order_lines VALUES (?,?,?,?)", (order_id, 1, sku_id, quantity))
    from omnichain.services.common import business_now
    conn.execute("INSERT OR REPLACE INTO order_info (order_id, need_by, created_by, created_at, source) VALUES (?,?,?,?,?)",
                 (order_id, str(need_by), by, business_now(), "promise"))
    conn.commit()
    note = f" ({check['plan']['transfer']} by transfer from {check['plan']['transfer_from']})" if check["plan"]["transfer"] else ""
    log_event(by, "order_promised", f"Promised {quantity} x {check['sku_name']} to {customer} from {hub} by {need_by}{note}: {order_id}",
              order_id)
    return {"order_id": order_id, "promise": check}
