"""Stock counting on a phone (cycle counts), with approval for big differences.

Instead of closing a warehouse once a year to count everything, a few bins
are counted every day. A count list is made for one hub:

    A products   every batch of the hub's A-class products (counted most often)
    aisle N      everything in one aisle (walk it end to end)
    random 20    20 random batches (catches surprises)

A person scans the bin's QR label (or taps it), counts what is on the shelf
and types the number. If it matches, done. If not, the difference is valued
at cost: small differences (up to COUNT_AUTO_ACCEPT_INR) correct the stock at
once; bigger ones wait for a manager, who can accept them or ask for a recount.

Count accuracy (lines that matched / lines counted) is the warehouse's report card.
"""

from __future__ import annotations

import random
import sqlite3

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import business_now, hub_row, next_id, unit_costs, whole, who

SCOPES = ("A", "aisle", "random", "all")
MAX_LINES = 120


def create_count(conn: sqlite3.Connection, hub: str, scope: str, by: str, aisle: int | None = None, n: int = 20) -> dict:
    by = who(by)
    hub_row(conn, hub)
    scope = (scope or "").strip()
    if scope not in SCOPES:
        raise OmniChainError(f"Choose what to count: {', '.join(SCOPES)}.")
    if conn.execute("SELECT 1 FROM stock_counts WHERE hub_name = ? AND status = 'OPEN'", (hub,)).fetchone():
        raise OmniChainError(f"{hub} already has an open count. Finish or close it first.")
    sql = ("SELECT b.batch_id, b.bin_id, b.sku_id, b.quantity_on_hand, w.aisle FROM inventory_batches b "
           "JOIN warehouse_bins w USING (bin_id) WHERE w.hub_name = ? AND b.quantity_on_hand > 0")
    rows = conn.execute(sql + " ORDER BY w.aisle, w.rack, b.batch_id", (hub,)).fetchall()
    if scope == "A":
        from omnichain.services.classes import product_classes
        a = {r["sku_id"] for r in product_classes(conn)["products"] if r["abc"] == "A"}
        rows = [r for r in rows if r["sku_id"] in a]
        label = "A products"
    elif scope == "aisle":
        aisle = whole(aisle, "Aisle", 1, 99)
        rows = [r for r in rows if r["aisle"] == aisle]
        label = f"aisle {aisle}"
    elif scope == "random":
        n = whole(n, "Number of batches", 1, MAX_LINES)
        rows = sorted(random.Random().sample(list(rows), min(n, len(rows))), key=lambda r: (r["aisle"], r["bin_id"]))
        label = f"{len(rows)} random batches"
    else:
        label = "everything"
    if not rows:
        raise OmniChainError("Nothing to count there.")
    rows = rows[:MAX_LINES]
    cid = next_id(conn, "stock_counts", "count_id", "CNT", 101)
    conn.execute("INSERT INTO stock_counts VALUES (?,?,?,?,?,?,?,?)",
                 (cid, hub, label, "OPEN", business_now(), by, None, None))
    conn.executemany("INSERT INTO stock_count_lines (count_id, batch_id, bin_id, sku_id, system_qty) VALUES (?,?,?,?,?)",
                     [(cid, r["batch_id"], r["bin_id"], r["sku_id"], r["quantity_on_hand"]) for r in rows])
    conn.commit()
    log_event(by, "count_started", f"Started stock count {cid} in {hub}: {label}, {len(rows)} batches", cid)
    return get_count(conn, cid)


def get_count(conn: sqlite3.Connection, count_id: str) -> dict:
    c = conn.execute("SELECT * FROM stock_counts WHERE count_id = ?", (count_id,)).fetchone()
    if c is None:
        raise OmniChainError(f"Count {count_id} not found.")
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    costs = unit_costs(conn)
    lines = []
    for r in conn.execute("SELECT l.*, b.expiry_date FROM stock_count_lines l LEFT JOIN inventory_batches b USING (batch_id) "
                          "WHERE l.count_id = ? ORDER BY l.bin_id, l.batch_id", (count_id,)):
        diff = None if r["counted_qty"] is None else r["counted_qty"] - r["system_qty"]
        lines.append({**dict(r), "sku_name": names.get(r["sku_id"]), "diff": diff,
                      "diff_value_inr": None if diff is None else round(diff * costs.get(r["sku_id"], 0))})
    counted = [ln for ln in lines if ln["status"] != "TODO"]
    matched = [ln for ln in counted if ln["status"] == "MATCH"]
    return {**dict(c), "lines": lines, "total": len(lines), "counted": len(counted),
            "needs_approval": [ln for ln in lines if ln["status"] == "NEEDS_APPROVAL"],
            "accuracy_pct": round(100 * len(matched) / len(counted), 1) if counted else None,
            "adjusted_value_inr": sum(ln["diff_value_inr"] or 0 for ln in lines if ln["status"] == "ADJUSTED"),
            "bins": sorted({ln["bin_id"] for ln in lines}),
            "auto_accept_inr": config.rule("COUNT_AUTO_ACCEPT_INR")}


def _apply(conn: sqlite3.Connection, count_id: str, batch_id: str, counted: int) -> None:
    conn.execute("UPDATE inventory_batches SET quantity_on_hand = ? WHERE batch_id = ?", (counted, batch_id))


def record_count(conn: sqlite3.Connection, count_id: str, batch_id: str, counted, by: str) -> dict:
    by = who(by)
    c = conn.execute("SELECT * FROM stock_counts WHERE count_id = ?", (count_id,)).fetchone()
    if c is None or c["status"] != "OPEN":
        raise OmniChainError(f"Count {count_id} is not open.")
    ln = conn.execute("SELECT * FROM stock_count_lines WHERE count_id = ? AND batch_id = ?", (count_id, batch_id)).fetchone()
    if ln is None:
        raise OmniChainError(f"{batch_id} is not on count {count_id}.")
    counted = whole(counted, "Counted units", 0, 1_000_000)
    b = conn.execute("SELECT quantity_on_hand, sku_id FROM inventory_batches WHERE batch_id = ?", (batch_id,)).fetchone()
    system = b["quantity_on_hand"] if b else 0          # compare with the books now (picks may have happened)
    diff = counted - system
    value = abs(diff) * unit_costs(conn).get(ln["sku_id"], 0)
    if diff == 0:
        status = "MATCH"
    elif value <= config.rule("COUNT_AUTO_ACCEPT_INR"):
        status = "ADJUSTED"
        _apply(conn, count_id, batch_id, counted)
    else:
        status = "NEEDS_APPROVAL"
    conn.execute("UPDATE stock_count_lines SET counted_qty = ?, counted_by = ?, system_qty = ?, status = ? "
                 "WHERE count_id = ? AND batch_id = ?", (counted, by, system, status, count_id, batch_id))
    conn.commit()
    if diff:
        log_event(by, "count_difference", f"Count {count_id}: {batch_id} has {counted}, books said {system} "
                  f"({diff:+d}, Rs {value:,.0f})" + (": corrected" if status == "ADJUSTED" else ": needs a manager"), count_id)
    return {"batch_id": batch_id, "status": status, "diff": diff, "diff_value_inr": round(value)}


def decide_line(conn: sqlite3.Connection, count_id: str, batch_id: str, accept: bool, by: str) -> dict:
    by = who(by)
    ln = conn.execute("SELECT * FROM stock_count_lines WHERE count_id = ? AND batch_id = ?", (count_id, batch_id)).fetchone()
    if ln is None or ln["status"] != "NEEDS_APPROVAL":
        raise OmniChainError("That line isn't waiting for approval.")
    if (ln["counted_by"] or "").lower() == by.lower():
        raise OmniChainError("A different person must approve a difference you counted.")
    if accept:
        _apply(conn, count_id, batch_id, ln["counted_qty"])
        status = "ADJUSTED"
    else:
        status = "TODO"            # recount
        conn.execute("UPDATE stock_count_lines SET counted_qty = NULL, counted_by = NULL WHERE count_id = ? AND batch_id = ?",
                     (count_id, batch_id))
    conn.execute("UPDATE stock_count_lines SET status = ? WHERE count_id = ? AND batch_id = ?", (status, count_id, batch_id))
    conn.commit()
    log_event(by, "count_approved" if accept else "count_recount",
              f"Count {count_id}: {'accepted' if accept else 'asked to recount'} {batch_id} "
              f"({ln['counted_qty'] - ln['system_qty']:+d} units)", count_id)
    return {"batch_id": batch_id, "status": status}


def close_count(conn: sqlite3.Connection, count_id: str, by: str) -> dict:
    by = who(by)
    c = get_count(conn, count_id)
    if c["status"] != "OPEN":
        raise OmniChainError(f"{count_id} is already closed.")
    if c["needs_approval"]:
        raise OmniChainError(f"{len(c['needs_approval'])} difference(s) still need a manager's decision.")
    conn.execute("UPDATE stock_counts SET status = 'CLOSED', closed_at = ?, closed_by = ? WHERE count_id = ?",
                 (business_now(), by, count_id))
    conn.commit()
    log_event(by, "count_closed", f"Closed count {count_id} ({c['hub_name']}): {c['counted']} of {c['total']} counted, "
              f"accuracy {c['accuracy_pct']}%" if c["accuracy_pct"] is not None else f"Closed count {count_id}", count_id)
    return get_count(conn, count_id)


def list_counts(conn: sqlite3.Connection) -> dict:
    out = []
    for c in conn.execute("SELECT * FROM stock_counts ORDER BY created_at DESC LIMIT 30"):
        stats = conn.execute("""SELECT COUNT(*), SUM(status != 'TODO'), SUM(status = 'MATCH'), SUM(status = 'NEEDS_APPROVAL')
                                FROM stock_count_lines WHERE count_id = ?""", (c["count_id"],)).fetchone()
        total, counted, matched, waiting = (x or 0 for x in stats)
        out.append({**dict(c), "total": total, "counted": counted, "waiting": waiting,
                    "accuracy_pct": round(100 * matched / counted, 1) if counted else None})
    closed = [c for c in out if c["counted"]]
    lines = sum(c["counted"] for c in closed)
    acc = (sum((c["accuracy_pct"] or 0) * c["counted"] for c in closed) / lines) if lines else None
    return {"counts": out, "overall_accuracy_pct": round(acc, 1) if acc is not None else None,
            "auto_accept_inr": config.rule("COUNT_AUTO_ACCEPT_INR"), "scopes": list(SCOPES)}
