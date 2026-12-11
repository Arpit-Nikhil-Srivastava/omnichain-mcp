"""Write-offs: stock taken out of the books because it is damaged, expired, spoiled or lost.

Small write-offs (worth up to WRITEOFF_APPROVAL_INR) are done at once. Bigger
ones wait for a manager, so nobody can quietly remove expensive stock. Every
write-off is valued at cost and logged; the monthly total by reason is the
"shrinkage" a manager watches.
"""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import next_id, unit_cost, unit_costs, whole, who

REASONS = ("DAMAGED", "EXPIRED", "TEMPERATURE", "LOST", "QUALITY", "RETURNED")


def _batch(conn: sqlite3.Connection, batch_id: str) -> sqlite3.Row:
    b = conn.execute("""SELECT b.*, w.hub_name, s.sku_name FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                        JOIN skus s USING (sku_id) WHERE b.batch_id = ?""", ((batch_id or "").strip(),)).fetchone()
    if b is None:
        raise OmniChainError(f"Batch '{batch_id}' not found.")
    return b


def request_writeoff(conn: sqlite3.Connection, batch_id: str, qty, reason: str, by: str, note: str = "",
                     can_approve: bool = False, source: str = "dashboard") -> dict:
    """can_approve: the person is a manager (or sign-in is off), so a big write-off needs no second person."""
    by = who(by)
    reason = (reason or "").strip().upper()
    if reason not in REASONS:
        raise OmniChainError(f"Reason must be one of: {', '.join(r.lower() for r in REASONS)}.")
    b = _batch(conn, batch_id)
    qty = whole(qty, "Units", 1, max(1, b["quantity_on_hand"]))
    if b["quantity_on_hand"] <= 0:
        raise OmniChainError(f"{batch_id} is empty.")
    value = round(qty * unit_cost(conn, b["sku_id"]))
    limit = config.rule("WRITEOFF_APPROVAL_INR")
    needs_ok = value > limit and not can_approve
    wid = next_id(conn, "writeoffs", "writeoff_id", "WO", 1001)
    conn.execute("INSERT INTO writeoffs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (wid, b["batch_id"], b["sku_id"], b["hub_name"], qty, reason, value, "PENDING" if needs_ok else "DONE",
                  config.today().isoformat(), by, None if needs_ok else by, (note or "").strip()[:300] or None, source))
    if not needs_ok:
        conn.execute("UPDATE inventory_batches SET quantity_on_hand = quantity_on_hand - ? WHERE batch_id = ?", (qty, b["batch_id"]))
    conn.commit()
    log_event(by, "writeoff_requested" if needs_ok else "written_off",
              f"{'Asked to write off' if needs_ok else 'Wrote off'} {qty} x {b['sku_name']} from {b['batch_id']} "
              f"({b['hub_name']}), Rs {value:,}: {reason.lower()}" + (f". {note.strip()}" if note and note.strip() else ""), wid)
    return {"writeoff_id": wid, "status": "PENDING" if needs_ok else "DONE", "value_inr": value,
            "needs_manager": needs_ok, "limit_inr": limit}


def decide_writeoff(conn: sqlite3.Connection, writeoff_id: str, approve: bool, by: str, note: str = "") -> dict:
    by = who(by)
    w = conn.execute("SELECT * FROM writeoffs WHERE writeoff_id = ?", (writeoff_id,)).fetchone()
    if w is None:
        raise OmniChainError(f"Write-off {writeoff_id} not found.")
    if w["status"] != "PENDING":
        raise OmniChainError(f"{writeoff_id} was already {w['status'].lower()}.")
    if w["created_by"].strip().lower() == by.lower():
        raise OmniChainError("A different person must approve a write-off you asked for.")
    if approve:
        cur = conn.execute("UPDATE inventory_batches SET quantity_on_hand = quantity_on_hand - ? "
                           "WHERE batch_id = ? AND quantity_on_hand >= ?", (w["qty"], w["batch_id"], w["qty"]))
        if cur.rowcount != 1:
            conn.rollback()
            raise OmniChainError(f"{w['batch_id']} no longer holds {w['qty']} units; reject this and ask again.")
    conn.execute("UPDATE writeoffs SET status = ?, decided_by = ?, note = COALESCE(note || ' | ', '') || ? WHERE writeoff_id = ?",
                 ("DONE" if approve else "REJECTED", by, (note or "").strip() or ("approved" if approve else "rejected"),
                  writeoff_id))
    conn.commit()
    log_event(by, "writeoff_approved" if approve else "writeoff_rejected",
              f"{'Approved' if approve else 'Rejected'} write-off {writeoff_id}: {w['qty']} units, Rs {w['value_inr']:,.0f}", writeoff_id)
    return {"writeoff_id": writeoff_id, "status": "DONE" if approve else "REJECTED"}


def write_off_expired(conn: sqlite3.Connection, by: str, hub: str | None = None, can_approve: bool = True) -> dict:
    """One click: write off every batch that is past its expiry date (in one hub or all)."""
    by = who(by)
    rows = conn.execute("""SELECT b.batch_id, b.quantity_on_hand FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                           WHERE b.quantity_on_hand > 0 AND b.expiry_date < ? AND (? IS NULL OR w.hub_name = ?)""",
                        (config.today().isoformat(), hub, hub)).fetchall()
    done = [request_writeoff(conn, r[0], r[1], "EXPIRED", by, "expired stock cleared", can_approve=can_approve)
            for r in rows]
    return {"written_off": len(done), "value_inr": sum(d["value_inr"] for d in done), "items": done}


def list_writeoffs(conn: sqlite3.Connection, days: int = 90) -> dict:
    since = (config.today() - timedelta(days=days)).isoformat()
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    rows = [dict(r) | {"sku_name": names.get(r["sku_id"])} for r in conn.execute(
        "SELECT * FROM writeoffs WHERE created_on >= ? ORDER BY created_on DESC, writeoff_id DESC", (since,))]
    month = config.today().strftime("%Y-%m")
    done_month = [r for r in rows if r["status"] == "DONE" and r["created_on"].startswith(month)]
    by_reason: dict[str, float] = {}
    for r in done_month:
        by_reason[r["reason"]] = by_reason.get(r["reason"], 0) + r["value_inr"]
    costs = unit_costs(conn)
    sold = conn.execute("SELECT sku_id, SUM(units) FROM daily_sales WHERE sale_date >= ? GROUP BY sku_id",
                        (f"{month}-01",)).fetchall()
    cogs = sum(u * costs.get(s, 0) for s, u in sold)
    expired_now = conn.execute("""SELECT b.batch_id, b.sku_id, b.quantity_on_hand, b.expiry_date, w.hub_name
                                  FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                                  WHERE b.quantity_on_hand > 0 AND b.expiry_date < ? ORDER BY b.expiry_date""",
                               (config.today().isoformat(),)).fetchall()
    return {"items": rows, "pending": [r for r in rows if r["status"] == "PENDING"],
            "month": month, "month_value_inr": round(sum(by_reason.values())),
            "month_by_reason": {k: round(v) for k, v in sorted(by_reason.items(), key=lambda kv: -kv[1])},
            "shrinkage_pct": round(100 * sum(by_reason.values()) / cogs, 2) if cogs else None,
            "expired_on_shelf": [dict(r) | {"sku_name": names.get(r["sku_id"]),
                                            "value_inr": round(r["quantity_on_hand"] * costs.get(r["sku_id"], 0))}
                                 for r in expired_now],
            "approval_limit_inr": config.rule("WRITEOFF_APPROVAL_INR"), "reasons": list(REASONS)}
