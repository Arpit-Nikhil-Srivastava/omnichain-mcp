"""Receiving an inbound shipment at a hub (done by a person on the dashboard).

    record_arrival(conn, "SHP-505", qty_received=118, outcome="ACCEPT", by="Ravi")

* The shipment becomes DELIVERED today with the quantity actually counted.
* ACCEPT puts the stock into a free bin of the right kind (cold room for chilled
  goods) as a new batch, expiring after the product's shelf life, so it is used
  FEFO from now on.
* QUARANTINE keeps it out of sellable stock.
* Accepting a lot whose temperature log says QUARANTINE needs a written note
  (for example a QA release), so a person can overrule the rule but not by accident.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.shipments import VERDICT_QUARANTINE, cold_chain_status, shipment_row

OUTCOMES = ("ACCEPT", "QUARANTINE")


def _free_bin(conn: sqlite3.Connection, hub: str, cold: bool) -> str:
    """An empty bin of the right kind; in a full hub, the bin of that kind holding the fewest batches."""
    row = conn.execute(
        """SELECT w.bin_id FROM warehouse_bins w
           WHERE w.hub_name = ? AND w.is_cold_storage = ?
             AND NOT EXISTS (SELECT 1 FROM inventory_batches b WHERE b.bin_id = w.bin_id AND b.quantity_on_hand > 0)
           ORDER BY w.aisle, w.rack LIMIT 1""", (hub, int(cold))).fetchone()
    if row is None:
        row = conn.execute(
            """SELECT w.bin_id FROM warehouse_bins w LEFT JOIN inventory_batches b
                 ON b.bin_id = w.bin_id AND b.quantity_on_hand > 0
               WHERE w.hub_name = ? AND w.is_cold_storage = ?
               GROUP BY w.bin_id ORDER BY COUNT(b.batch_id), w.aisle, w.rack LIMIT 1""", (hub, int(cold))).fetchone()
    if row is None:
        raise OmniChainError(f"No {'cold-room' if cold else 'ambient'} bin exists in {hub}.")
    return row[0]


def _has_empty_bin(conn: sqlite3.Connection, hub: str, cold: bool) -> bool:
    return conn.execute(
        """SELECT 1 FROM warehouse_bins w WHERE w.hub_name = ? AND w.is_cold_storage = ?
             AND NOT EXISTS (SELECT 1 FROM inventory_batches b WHERE b.bin_id = w.bin_id AND b.quantity_on_hand > 0)
           LIMIT 1""", (hub, int(cold))).fetchone() is not None


def _next_batch_id(conn: sqlite3.Connection) -> str:
    nums = [int(m.group(1)) for (b,) in conn.execute("SELECT batch_id FROM inventory_batches")
            if (m := re.match(r"BAT-(\d+)$", b))]
    return f"BAT-{max(nums, default=100) + 1}"


def _check_bin(conn: sqlite3.Connection, bin_id: str, hub: str, cold: bool) -> str:
    """A bin a person scanned: must be in this hub, of the right kind, and empty."""
    w = conn.execute("SELECT * FROM warehouse_bins WHERE bin_id = ?", (bin_id,)).fetchone()
    if w is None:
        raise OmniChainError(f"Bin {bin_id} doesn't exist.")
    if w["hub_name"] != hub:
        raise OmniChainError(f"Bin {bin_id} is in {w['hub_name']}, but this truck is for {hub}.")
    if bool(w["is_cold_storage"]) != cold:
        raise OmniChainError(f"Bin {bin_id} is {'a cold-room' if w['is_cold_storage'] else 'an ambient'} bin; this product needs "
                             f"{'a cold-room' if cold else 'an ambient'} bin.")
    if conn.execute("SELECT 1 FROM inventory_batches WHERE bin_id = ? AND quantity_on_hand > 0", (bin_id,)).fetchone() \
            and _has_empty_bin(conn, hub, cold):
        raise OmniChainError(f"Bin {bin_id} already holds stock. Use an empty bin (suggested: "
                             f"{_free_bin(conn, hub, cold)}).")
    return bin_id


def receive_preview(conn: sqlite3.Connection, shipment_id: str) -> dict:
    """What a person needs on the phone before counting a truck: product, quantity, temperature verdict, a free bin."""
    row = shipment_row(conn, shipment_id)
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (row["sku_id"],)).fetchone()
    sup = conn.execute("SELECT name FROM suppliers WHERE supplier_id = ?", (row["supplier_id"],)).fetchone()
    cold = cold_chain_status(conn, row)
    out = {"shipment_id": shipment_id, "status": row["status"], "sku_id": row["sku_id"], "sku_name": sku["sku_name"],
           "storage": sku["storage"], "supplier": sup["name"] if sup else row["supplier_id"], "hub": row["destination_hub"],
           "qty_ordered": row["qty_ordered"], "expected_arrival": row["expected_arrival"],
           "received_on": row["actual_arrival"], "qty_received": row["qty_received"],
           "cold_chain": {k: cold.get(k) for k in ("verdict", "peak_c", "minutes_outside_range")}}
    if row["status"] == "IN_TRANSIT":
        try:
            out["suggested_bin"] = _free_bin(conn, row["destination_hub"], sku["storage"] == "COLD")
        except OmniChainError as exc:
            out["suggested_bin"], out["bin_problem"] = None, str(exc)
    return out


def record_arrival(conn: sqlite3.Connection, shipment_id: str, qty_received: int, outcome: str, by: str,
                   note: str = "", bin_id: str | None = None) -> dict:
    by, note = (by or "").strip(), (note or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every receipt is recorded.")
    if outcome not in OUTCOMES:
        raise OmniChainError("Choose whether to accept the stock or keep it in quarantine.")
    row = shipment_row(conn, shipment_id)
    if row["status"] != "IN_TRANSIT":
        raise OmniChainError(f"{shipment_id} was already received on {row['actual_arrival']}.")
    if isinstance(qty_received, bool) or not isinstance(qty_received, int) or not 0 <= qty_received <= row["qty_ordered"]:
        raise OmniChainError(f"Units received must be a whole number from 0 to {row['qty_ordered']}.")
    verdict = cold_chain_status(conn, row)["verdict"]
    if outcome == "ACCEPT" and verdict == VERDICT_QUARANTINE and len(note) < 10:
        raise OmniChainError("The temperature log says this lot is spoiled. To accept it anyway, write the QA "
                             "release reason in the note.")
    today = config.today()
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (row["sku_id"],)).fetchone()
    batch = None
    if outcome == "ACCEPT" and qty_received > 0:
        cold = sku["storage"] == "COLD"
        bin_id = _check_bin(conn, bin_id, row["destination_hub"], cold) if bin_id else _free_bin(conn, row["destination_hub"], cold)
        batch = {"batch_id": _next_batch_id(conn), "bin_id": bin_id, "qty": qty_received,
                 "expiry_date": (today + timedelta(days=sku["shelf_life_days"])).isoformat()}
        conn.execute("INSERT INTO inventory_batches VALUES (?,?,?,?,?,?)",
                     (batch["batch_id"], row["sku_id"], bin_id, qty_received, today.isoformat(), batch["expiry_date"]))
    conn.execute("UPDATE shipments SET status = 'DELIVERED', actual_arrival = ?, qty_received = ? WHERE shipment_id = ?",
                 (today.isoformat(), qty_received, shipment_id))
    conn.commit()
    short = row["qty_ordered"] - qty_received
    summary = (f"Received {shipment_id}: {qty_received} of {row['qty_ordered']} x {sku['sku_name']} at {row['destination_hub']}"
               + (f" ({short} short)" if short else "")
               + (f"; put in {batch['bin_id']} as {batch['batch_id']}" if batch else "; kept in quarantine" if outcome == "QUARANTINE" else "")
               + (f". Note: {note}" if note else ""))
    log_event(by, "received", summary, shipment_id)
    return {"shipment_id": shipment_id, "outcome": outcome, "qty_received": qty_received, "short_by": short,
            "batch": batch, "summary": summary}


def resolve_code(conn: sqlite3.Connection, code: str) -> dict:
    """Turn a scanned or typed code into what it points at. Labels carry OMNI:<KIND>:<ID>; bare IDs work too."""
    raw = (code or "").strip()
    if raw.upper().startswith("OMNI:"):
        parts = raw.split(":", 2)
        raw = parts[2] if len(parts) == 3 else ""
    raw = raw.strip().upper()
    if not raw:
        raise OmniChainError("That code is empty.")
    if conn.execute("SELECT 1 FROM shipments WHERE shipment_id = ?", (raw,)).fetchone():
        return {"kind": "shipment", "id": raw}
    if conn.execute("SELECT 1 FROM warehouse_bins WHERE bin_id = ?", (raw,)).fetchone():
        return {"kind": "bin", "id": raw}
    if conn.execute("SELECT 1 FROM inventory_batches WHERE batch_id = ?", (raw,)).fetchone():
        return {"kind": "batch", "id": raw}
    raise OmniChainError(f"No shipment, bin or batch has the code {raw}.")
