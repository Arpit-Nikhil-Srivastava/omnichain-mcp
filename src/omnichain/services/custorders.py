"""Customer orders, end to end: take the order, reserve stock, pick, dispatch.

    PENDING  taken; its units count as promised in order promising (stock is reserved)
    PICKED   picked on the Warehouse picking page (units leave their batches, FEFO)
    SHIPPED  dispatched on a vehicle, with a delivery note

Taking an order checks every line with order promising (promise.py): stock at
the hub that is still good on the date, minus what is already promised to
other customers and what regular customers will buy until then. A line that
can't be promised in time is refused, unless the person chooses to take the
order anyway (a back-order), which is recorded.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import hub_row, next_id, sell_price, unit_costs, whole, who

STATUSES = ("PENDING", "PICKED", "SHIPPED")
MAX_LINES = 50


def list_customers(conn: sqlite3.Connection, hub: str | None = None) -> list[dict]:
    rows = conn.execute("SELECT * FROM customers WHERE (? IS NULL OR hub_name = ?) ORDER BY name", (hub, hub)).fetchall()
    return [dict(r) for r in rows]


def _info(conn: sqlite3.Connection) -> dict[str, dict]:
    return {r["order_id"]: dict(r) for r in conn.execute("SELECT * FROM order_info")}


def list_orders(conn: sqlite3.Connection, status: str | None = None, hub: str | None = None, days: int = 30) -> dict:
    """Orders of the last `days` days with their lines, value and whether stock covers them now."""
    since = (config.today() - timedelta(days=days)).isoformat()
    orders = [dict(r) for r in conn.execute(
        "SELECT * FROM sales_orders WHERE created_on >= ? AND (? IS NULL OR status = ?) AND (? IS NULL OR hub_name = ?) "
        "ORDER BY created_on DESC, order_id DESC", (since, status, status, hub, hub))]
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    costs = unit_costs(conn)
    info = _info(conn)
    lines: dict[str, list] = {}
    for r in conn.execute("SELECT * FROM sales_order_lines ORDER BY order_id, line_no"):
        lines.setdefault(r["order_id"], []).append(dict(r))
    # Stock check for open orders: usable stock in the hub, given to open orders by need-by date then age
    today = config.today().isoformat()
    free: dict[tuple, int] = {}
    for sku, hub_name, q in conn.execute(
            """SELECT b.sku_id, w.hub_name, SUM(b.quantity_on_hand) FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
               WHERE b.quantity_on_hand > 0 AND b.expiry_date >= ? GROUP BY b.sku_id, w.hub_name""", (today,)):
        free[(sku, hub_name)] = int(q)
    pending = sorted((o for o in orders if o["status"] == "PENDING"),
                     key=lambda o: ((info.get(o["order_id"]) or {}).get("need_by") or "9999", o["created_on"], o["order_id"]))
    ready: dict[str, list] = {}
    for o in pending:
        short = []
        for ln in lines.get(o["order_id"], []):
            k = (ln["sku_id"], o["hub_name"])
            have = free.get(k, 0)
            if have < ln["quantity"]:
                short.append({"sku_id": ln["sku_id"], "sku_name": names.get(ln["sku_id"]), "short_by": ln["quantity"] - have})
            free[k] = max(0, have - ln["quantity"])
        ready[o["order_id"]] = short
    out = []
    for o in orders:
        ls = [{**ln, "sku_name": names.get(ln["sku_id"], ln["sku_id"]),
               "price_inr": sell_price(costs.get(ln["sku_id"], 0.0)),
               "value_inr": round(ln["quantity"] * sell_price(costs.get(ln["sku_id"], 0.0)))} for ln in lines.get(o["order_id"], [])]
        i = info.get(o["order_id"]) or {}
        out.append({**o, "lines": ls, "value_inr": sum(ln["value_inr"] for ln in ls), "units": sum(ln["quantity"] for ln in ls),
                    "need_by": i.get("need_by"), "created_by": i.get("created_by"), "created_at": i.get("created_at"),
                    "picked_at": i.get("picked_at"), "picked_by": i.get("picked_by"), "dispatched_at": i.get("dispatched_at"),
                    "dispatched_by": i.get("dispatched_by"), "vehicle": i.get("vehicle"), "note": i.get("note"),
                    "source": i.get("source"),
                    "short_now": ready.get(o["order_id"], []) if o["status"] == "PENDING" else [],
                    "late": bool(o["status"] != "SHIPPED" and i.get("need_by") and i["need_by"] < today)})
    counts = {s: sum(1 for o in out if o["status"] == s) for s in STATUSES}
    return {"orders": out, "counts": counts, "days": days,
            "open_value_inr": sum(o["value_inr"] for o in out if o["status"] != "SHIPPED"),
            "late": sum(1 for o in out if o["late"])}


def _customer(conn: sqlite3.Connection, name: str, hub: str, by: str) -> str:
    name = (name or "").strip()
    if len(name) < 2:
        raise OmniChainError("Enter the customer's name.")
    row = conn.execute("SELECT name FROM customers WHERE lower(name) = lower(?)", (name,)).fetchone()
    if row:
        return row[0]
    h = hub_row(conn, hub)
    conn.execute("INSERT INTO customers VALUES (?,?,?,?,?,?)",
                 (next_id(conn, "customers", "customer_id", "CUS", 101), name[:80], hub, h["city"], None, "Retail"))
    return name[:80]


def create_order(conn: sqlite3.Connection, customer: str, hub: str, lines: list[dict], need_by: str, by: str,
                 note: str = "", allow_backorder: bool = False, source: str = "dashboard") -> dict:
    from omnichain.services.promise import promise_order
    by = who(by)
    hub_row(conn, hub)
    if not isinstance(lines, list) or not lines:
        raise OmniChainError("Add at least one product.")
    if len(lines) > MAX_LINES:
        raise OmniChainError(f"An order can have at most {MAX_LINES} lines.")
    merged: dict[str, int] = {}
    for ln in lines:
        sku = str((ln or {}).get("sku_id") or "").strip()
        if not conn.execute("SELECT 1 FROM skus WHERE sku_id = ?", (sku,)).fetchone():
            raise OmniChainError(f"Product '{sku}' not found.")
        merged[sku] = merged.get(sku, 0) + whole(ln.get("qty"), "Quantity", 1, 100_000)
    try:
        by_date = date.fromisoformat(str(need_by))
    except ValueError:
        raise OmniChainError("Need-by must be a date like 2026-12-18.") from None
    checks = []
    for sku, qty in merged.items():
        p = promise_order(conn, sku, qty, hub, by_date)
        checks.append({"sku_id": sku, "sku_name": p["sku_name"], "qty": qty, "status": p["status"],
                       "earliest": (p["earliest_full_date"] or {}).get("date"),
                       "ok": p["status"] in ("YES", "YES_WITH_TRANSFER")})
    bad = [c for c in checks if not c["ok"]]
    if bad and not allow_backorder:
        detail = "; ".join(f"{c['sku_name']}: {c['qty']} units" + (f" (earliest {c['earliest']})" if c["earliest"] else "")
                           for c in bad)
        raise OmniChainError(f"Can't promise everything by {by_date:%d %b}: {detail}. Change the date or quantity, "
                             "or take it as a back-order.")
    cust = _customer(conn, customer, hub, by)
    order_id = next_id(conn, "sales_orders", "order_id", "ORD", 1001)
    conn.execute("INSERT INTO sales_orders VALUES (?,?,?,?,?)", (order_id, hub, cust, config.today().isoformat(), "PENDING"))
    conn.executemany("INSERT INTO sales_order_lines VALUES (?,?,?,?)",
                     [(order_id, i, sku, q) for i, (sku, q) in enumerate(merged.items(), 1)])
    from omnichain.services.common import business_now
    conn.execute("INSERT INTO order_info (order_id, need_by, created_by, created_at, note, source) VALUES (?,?,?,?,?,?)",
                 (order_id, by_date.isoformat(), by, business_now(), (note or "").strip()[:300] or None, source))
    conn.commit()
    units = sum(merged.values())
    log_event(by, "order_created", f"Took order {order_id} from {cust} at {hub}: {len(merged)} product(s), {units} units, "
              f"needed by {by_date:%d %b}" + (f". Back-order: {', '.join(c['sku_name'] for c in bad)}" if bad else ""), order_id)
    return {"order_id": order_id, "customer": cust, "checks": checks, "backorder": bool(bad)}


def set_picked_info(conn: sqlite3.Connection, order_ids: list[str], by: str) -> None:
    from omnichain.services.common import business_now
    for o in order_ids:
        conn.execute("INSERT INTO order_info (order_id, picked_at, picked_by) VALUES (?,?,?) "
                     "ON CONFLICT(order_id) DO UPDATE SET picked_at = excluded.picked_at, picked_by = excluded.picked_by",
                     (o, business_now(), by))


def dispatch_order(conn: sqlite3.Connection, order_id: str, by: str, vehicle: str = "") -> dict:
    by = who(by)
    o = conn.execute("SELECT * FROM sales_orders WHERE order_id = ?", (order_id,)).fetchone()
    if o is None:
        raise OmniChainError(f"Order {order_id} not found.")
    if o["status"] != "PICKED":
        raise OmniChainError(f"{order_id} is {o['status'].lower()}: only picked orders can be dispatched."
                             + (" Pick it first on Warehouse picking." if o["status"] == "PENDING" else ""))
    from omnichain.services.common import business_now
    vehicle = (vehicle or "").strip().upper()[:20]
    conn.execute("UPDATE sales_orders SET status = 'SHIPPED' WHERE order_id = ?", (order_id,))
    conn.execute("INSERT INTO order_info (order_id, dispatched_at, dispatched_by, vehicle) VALUES (?,?,?,?) "
                 "ON CONFLICT(order_id) DO UPDATE SET dispatched_at = excluded.dispatched_at, "
                 "dispatched_by = excluded.dispatched_by, vehicle = excluded.vehicle", (order_id, business_now(), by, vehicle or None))
    conn.commit()
    log_event(by, "order_dispatched", f"Dispatched {order_id} to {o['customer']}" + (f" on {vehicle}" if vehicle else ""), order_id)
    return {"order_id": order_id, "status": "SHIPPED"}


def cancel_order(conn: sqlite3.Connection, order_id: str, by: str, reason: str) -> dict:
    by = who(by)
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise OmniChainError("Write why the order is cancelled.")
    o = conn.execute("SELECT * FROM sales_orders WHERE order_id = ?", (order_id,)).fetchone()
    if o is None:
        raise OmniChainError(f"Order {order_id} not found.")
    if o["status"] != "PENDING":
        raise OmniChainError(f"{order_id} is already {o['status'].lower()}; record a customer return instead.")
    lines = conn.execute("SELECT sku_id, quantity FROM sales_order_lines WHERE order_id = ?", (order_id,)).fetchall()
    conn.execute("DELETE FROM order_info WHERE order_id = ?", (order_id,))
    conn.execute("DELETE FROM sales_order_lines WHERE order_id = ?", (order_id,))
    conn.execute("DELETE FROM sales_orders WHERE order_id = ?", (order_id,))
    conn.commit()
    log_event(by, "order_cancelled", f"Cancelled {order_id} for {o['customer']} ({', '.join(f'{q} x {s}' for s, q in lines)}). "
              f"Reason: {reason}", order_id)
    return {"order_id": order_id, "cancelled": True}
