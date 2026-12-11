"""Customer returns: goods coming back from a customer.

    RESELL     the goods are fine: they go back on a shelf in the hub as a new batch
               (expiry: the date on the pack, or the latest expiry of that product
               in the hub), and are sold first-expiring-first like any other stock
    WRITE_OFF  damaged, expired or the wrong temperature: recorded as a write-off
               (they never re-enter stock)

The customer gets a credit note at the selling price. Returns by reason show
where quality or delivery goes wrong (for example many "damaged in transit").
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import business_now, hub_row, next_id, sell_price, sku_row, unit_cost, whole, who

REASONS = ("DAMAGED", "EXPIRED", "WRONG_ITEM", "NOT_NEEDED", "QUALITY", "TEMPERATURE")


def record_return(conn: sqlite3.Connection, customer: str, hub: str, sku_id: str, qty, reason: str, condition: str,
                  by: str, order_id: str | None = None, expiry: str | None = None) -> dict:
    from omnichain.services.receiving import _free_bin, _next_batch_id
    by = who(by)
    customer = (customer or "").strip()
    if len(customer) < 2:
        raise OmniChainError("Enter the customer's name.")
    hub_row(conn, hub)
    sku = sku_row(conn, sku_id)
    qty = whole(qty, "Units", 1, 100_000)
    reason = (reason or "").strip().upper()
    if reason not in REASONS:
        raise OmniChainError(f"Reason must be one of: {', '.join(r.lower().replace('_', ' ') for r in REASONS)}.")
    condition = (condition or "").strip().upper()
    if condition not in ("RESELL", "WRITE_OFF"):
        raise OmniChainError("Choose whether the goods can be sold again or must be written off.")
    if order_id:
        o = conn.execute("SELECT * FROM sales_orders WHERE order_id = ?", (order_id,)).fetchone()
        if o is None:
            raise OmniChainError(f"Order {order_id} not found.")
        sent = conn.execute("SELECT COALESCE(SUM(quantity), 0) FROM sales_order_lines WHERE order_id = ? AND sku_id = ?",
                            (order_id, sku["sku_id"])).fetchone()[0]
        back = conn.execute("SELECT COALESCE(SUM(qty), 0) FROM customer_returns WHERE order_id = ? AND sku_id = ?",
                            (order_id, sku["sku_id"])).fetchone()[0]
        if qty > sent - back:
            raise OmniChainError(f"{order_id} had {sent} units of this product ({back} already returned).")
    today = config.today()
    batch_id = None
    if condition == "RESELL":
        if expiry:
            try:
                exp = date.fromisoformat(expiry)
            except ValueError:
                raise OmniChainError("Expiry must be a date like 2027-03-01.") from None
        else:
            row = conn.execute("""SELECT MAX(b.expiry_date) FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                                  WHERE b.sku_id = ? AND w.hub_name = ?""", (sku["sku_id"], hub)).fetchone()
            exp = date.fromisoformat(row[0]) if row and row[0] else today + timedelta(days=max(1, sku["shelf_life_days"] // 2))
        if exp <= today + timedelta(days=1):
            raise OmniChainError("Goods expiring today or tomorrow can't go back on the shelf; write them off.")
        bin_id = _free_bin(conn, hub, sku["storage"] == "COLD")
        batch_id = _next_batch_id(conn)
        conn.execute("INSERT INTO inventory_batches VALUES (?,?,?,?,?,?)",
                     (batch_id, sku["sku_id"], bin_id, qty, today.isoformat(), exp.isoformat()))
    credit = round(qty * sell_price(unit_cost(conn, sku["sku_id"])))
    rid = next_id(conn, "customer_returns", "return_id", "RET", 101)
    conn.execute("INSERT INTO customer_returns VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                 (rid, order_id or None, customer[:80], hub, sku["sku_id"], qty, reason, condition, batch_id, credit,
                  business_now(), by))
    if condition == "WRITE_OFF":
        conn.execute("INSERT INTO writeoffs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (next_id(conn, "writeoffs", "writeoff_id", "WO", 1001), rid, sku["sku_id"], hub, qty, "RETURNED",
                      round(qty * unit_cost(conn, sku["sku_id"])), "DONE", today.isoformat(), by, by,
                      f"customer return {rid}: {reason.lower()}", "return"))
    conn.commit()
    log_event(by, "return_recorded", f"Return {rid} from {customer}: {qty} x {sku['sku_name']} at {hub}, "
              f"{reason.lower().replace('_', ' ')}; " + (f"back on the shelf as {batch_id}" if batch_id else "written off")
              + f"; credit Rs {credit:,}", rid)
    return {"return_id": rid, "batch_id": batch_id, "credit_inr": credit, "condition": condition}


def list_returns(conn: sqlite3.Connection, days: int = 90) -> dict:
    since = (config.today() - timedelta(days=days)).isoformat()
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    rows = [dict(r) | {"sku_name": names.get(r["sku_id"])} for r in conn.execute(
        "SELECT * FROM customer_returns WHERE created_at >= ? ORDER BY created_at DESC", (since,))]
    by_reason: dict[str, int] = {}
    for r in rows:
        by_reason[r["reason"]] = by_reason.get(r["reason"], 0) + r["qty"]
    return {"items": rows, "credit_inr": sum(r["credit_inr"] for r in rows), "units": sum(r["qty"] for r in rows),
            "resold_units": sum(r["qty"] for r in rows if r["condition"] == "RESELL"),
            "by_reason": dict(sorted(by_reason.items(), key=lambda kv: -kv[1])), "reasons": list(REASONS), "days": days}
