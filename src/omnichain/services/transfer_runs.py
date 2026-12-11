"""Running a hub-to-hub transfer end to end: send, track, receive.

    send     the freshest batches leave the sending hub (it keeps its oldest stock
             and sells it first, FEFO); a transfer record is IN_TRANSIT
    track    in-transit stock counts as arriving stock: in the stock projection
             (network), in the receiving hub's cover (transfer suggestions) and in
             order promising at that hub
    receive  at the receiving hub the units become new batches with their
             ORIGINAL expiry dates, in a bin of the right kind; anything missing on
             arrival is written off as lost in transit
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import hub_row, next_id, sku_row, unit_cost, whole, who


def send_transfer(conn: sqlite3.Connection, sku_id: str, from_hub: str, to_hub: str, qty, by: str) -> dict:
    from omnichain.services.transfers import _pick_batches
    by = who(by)
    sku = sku_row(conn, sku_id)
    hub_row(conn, from_hub)
    hub_row(conn, to_hub)
    if from_hub == to_hub:
        raise OmniChainError("Choose two different hubs.")
    qty = whole(qty, "Units", 1, 100_000)
    today = config.today()
    batches = [{"batch_id": r["batch_id"], "bin_id": r["bin_id"], "qty": r["quantity_on_hand"], "expiry_date": r["expiry_date"],
                "received_date": r["received_date"]}
               for r in conn.execute("""SELECT b.* FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                                        WHERE b.sku_id = ? AND w.hub_name = ? AND b.quantity_on_hand > 0""",
                                     (sku["sku_id"], from_hub))]
    picks = _pick_batches(batches, qty, today)
    sent = sum(p["qty"] for p in picks)
    if sent < qty:
        raise OmniChainError(f"{from_hub} has only {sent} units of {sku['sku_name']} that will still be good after the "
                             f"{config.rule('HUB_TRANSFER_DAYS')}-day trip.")
    received_on = {b["batch_id"]: b["received_date"] for b in batches}
    tid = next_id(conn, "hub_transfers", "transfer_id", "TRF", 101)
    arrives = today + timedelta(days=int(config.rule("HUB_TRANSFER_DAYS")))
    for p in picks:
        cur = conn.execute("UPDATE inventory_batches SET quantity_on_hand = quantity_on_hand - ? "
                           "WHERE batch_id = ? AND quantity_on_hand >= ?", (p["qty"], p["batch_id"], p["qty"]))
        if cur.rowcount != 1:
            conn.rollback()
            raise OmniChainError(f"Stock in {p['batch_id']} changed; refresh and try again.")
    conn.execute("INSERT INTO hub_transfers VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                 (tid, sku["sku_id"], from_hub, to_hub, sent, "IN_TRANSIT", today.isoformat(), by, arrives.isoformat(),
                  None, None, None))
    conn.executemany("INSERT INTO hub_transfer_lines VALUES (?,?,?,?,?,?)",
                     [(tid, p["batch_id"], p["qty"], received_on[p["batch_id"]], p["expiry_date"], None) for p in picks])
    conn.commit()
    log_event(by, "transfer_sent", f"Sent {sent} x {sku['sku_name']} from {from_hub} to {to_hub} ({tid}, "
              f"{', '.join(p['batch_id'] for p in picks)}); arrives {arrives:%d %b}"
              + ("; needs a refrigerated truck" if sku["storage"] == "COLD" else ""), tid)
    return {"transfer_id": tid, "qty": sent, "batches": picks, "arrives": arrives.isoformat(),
            "refrigerated": sku["storage"] == "COLD"}


def receive_transfer(conn: sqlite3.Connection, transfer_id: str, received_qty, by: str, bin_id: str | None = None) -> dict:
    from omnichain.services.receiving import _check_bin, _free_bin, _next_batch_id
    by = who(by)
    t = conn.execute("SELECT * FROM hub_transfers WHERE transfer_id = ?", (transfer_id,)).fetchone()
    if t is None:
        raise OmniChainError(f"Transfer {transfer_id} not found.")
    if t["status"] != "IN_TRANSIT":
        raise OmniChainError(f"{transfer_id} was already received on {t['received_on']}.")
    received = whole(received_qty, "Units received", 0, t["qty"])
    sku = sku_row(conn, t["sku_id"])
    cold = sku["storage"] == "COLD"
    target = _check_bin(conn, bin_id, t["to_hub"], cold) if bin_id else _free_bin(conn, t["to_hub"], cold)
    today = config.today()
    left, new = received, []
    lines = conn.execute("SELECT * FROM hub_transfer_lines WHERE transfer_id = ? ORDER BY expiry_date", (transfer_id,)).fetchall()
    for ln in lines:
        take = min(left, ln["qty"])
        if take <= 0:
            break
        bid = _next_batch_id(conn)
        exp = ln["expiry_date"] if ln["expiry_date"] > today.isoformat() else (today + timedelta(days=1)).isoformat()
        conn.execute("INSERT INTO inventory_batches VALUES (?,?,?,?,?,?)",
                     (bid, t["sku_id"], target, take, min(ln["received_date"], today.isoformat()), exp))
        conn.execute("UPDATE hub_transfer_lines SET new_batch_id = ? WHERE transfer_id = ? AND batch_id = ?",
                     (bid, transfer_id, ln["batch_id"]))
        new.append({"batch_id": bid, "qty": take, "expiry_date": exp, "bin_id": target})
        left -= take
    missing = t["qty"] - received
    if missing:
        conn.execute("INSERT INTO writeoffs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (next_id(conn, "writeoffs", "writeoff_id", "WO", 1001), transfer_id, t["sku_id"], t["to_hub"], missing,
                      "LOST", round(missing * unit_cost(conn, t["sku_id"])), "DONE", today.isoformat(), by, by,
                      f"missing on arrival of {transfer_id}", "transfer"))
    conn.execute("UPDATE hub_transfers SET status = 'RECEIVED', received_on = ?, received_by = ?, received_qty = ? "
                 "WHERE transfer_id = ?", (today.isoformat(), by, received, transfer_id))
    conn.commit()
    log_event(by, "transfer_received", f"Received {transfer_id} at {t['to_hub']}: {received} of {t['qty']} x {sku['sku_name']}"
              + (f" ({missing} missing, written off)" if missing else "") + f"; put in {target}", transfer_id)
    return {"transfer_id": transfer_id, "received": received, "missing": missing, "batches": new}


def in_transit(conn: sqlite3.Connection, sku_id: str | None = None, to_hub: str | None = None) -> list[dict]:
    """Transfers on the road. Each line keeps its original expiry date."""
    out = []
    for t in conn.execute("SELECT * FROM hub_transfers WHERE status = 'IN_TRANSIT' AND (? IS NULL OR sku_id = ?) "
                          "AND (? IS NULL OR to_hub = ?) ORDER BY expected_arrival", (sku_id, sku_id, to_hub, to_hub)):
        lines = [dict(r) for r in conn.execute("SELECT * FROM hub_transfer_lines WHERE transfer_id = ?", (t["transfer_id"],))]
        out.append({**dict(t), "lines": lines})
    return out


def list_transfers(conn: sqlite3.Connection, days: int = 60) -> dict:
    since = (config.today() - timedelta(days=days)).isoformat()
    names = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT sku_id, sku_name, storage FROM skus")}
    rows = []
    for t in conn.execute("SELECT * FROM hub_transfers WHERE sent_on >= ? OR status = 'IN_TRANSIT' "
                          "ORDER BY status DESC, sent_on DESC", (since,)):
        late = t["status"] == "IN_TRANSIT" and t["expected_arrival"] < config.today().isoformat()
        rows.append({**dict(t), "sku_name": names.get(t["sku_id"], ("?",))[0],
                     "cold": names.get(t["sku_id"], ("", ""))[1] == "COLD", "late": late})
    return {"transfers": rows, "in_transit": sum(1 for r in rows if r["status"] == "IN_TRANSIT")}


def arriving_lots(conn: sqlite3.Connection, sku_id: str) -> list[tuple[str, str, int, date, date]]:
    """(transfer_id, to_hub, qty, arrives, expiry) per in-transit line, for the stock projection."""
    today = config.today()
    out = []
    try:
        rows = conn.execute("""SELECT t.transfer_id, t.to_hub, t.expected_arrival, l.qty, l.expiry_date
                               FROM hub_transfers t JOIN hub_transfer_lines l USING (transfer_id)
                               WHERE t.status = 'IN_TRANSIT' AND t.sku_id = ?""", (sku_id,)).fetchall()
    except sqlite3.OperationalError:
        return []
    for tid, hub, arr, qty, exp in rows:
        out.append((tid, hub, int(qty), max(date.fromisoformat(arr), today), date.fromisoformat(exp)))
    return out
