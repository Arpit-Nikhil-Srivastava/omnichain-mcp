"""Small helpers shared by the day-to-day operations services."""

from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime

from omnichain import config
from omnichain.services import OmniChainError


def who(by: str | None) -> str:
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every action is recorded.")
    return by


def whole(value, what: str, lo: int = 1, hi: int = 1_000_000) -> int:
    if isinstance(value, bool):
        raise OmniChainError(f"{what} must be a whole number.")
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise OmniChainError(f"{what} must be a whole number.") from None
    if n != value and not (isinstance(value, str) and str(n) == value.strip()):
        raise OmniChainError(f"{what} must be a whole number.")
    if not lo <= n <= hi:
        raise OmniChainError(f"{what} must be between {lo:,} and {hi:,}.")
    return n


def next_id(conn: sqlite3.Connection, table: str, column: str, prefix: str, start: int = 1001) -> str:
    """PREFIX-<n>: one more than the highest number used so far."""
    pat = re.compile(rf"{re.escape(prefix)}-(\d+)$")
    nums = [int(m.group(1)) for (v,) in conn.execute(f"SELECT {column} FROM {table}") if v and (m := pat.match(v))]
    return f"{prefix}-{max(nums, default=start - 1) + 1}"


def unit_cost(conn: sqlite3.Connection, sku_id: str) -> float:
    row = conn.execute("SELECT MIN(unit_cost_inr) FROM supplier_catalogue WHERE sku_id = ?", (sku_id,)).fetchone()
    return float(row[0] or 0.0)


def unit_costs(conn: sqlite3.Connection) -> dict[str, float]:
    return {r[0]: float(r[1]) for r in conn.execute("SELECT sku_id, MIN(unit_cost_inr) FROM supplier_catalogue GROUP BY sku_id")}


def sell_price(cost: float) -> float:
    return round(cost * (1 + float(config.rule("GROSS_MARGIN_PCT")) / 100), 2)


def sku_row(conn: sqlite3.Connection, sku_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM skus WHERE sku_id = ?", ((sku_id or "").strip(),)).fetchone()
    if row is None:
        raise OmniChainError(f"Product '{sku_id}' not found.")
    return row


def hub_row(conn: sqlite3.Connection, hub: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM hubs WHERE hub_name = ?", ((hub or "").strip(),)).fetchone()
    if row is None:
        names = ", ".join(r[0] for r in conn.execute("SELECT hub_name FROM hubs ORDER BY 1"))
        raise OmniChainError(f"Hub '{hub}' not found. Hubs: {names}.")
    return row


def hub_batches(conn: sqlite3.Connection, sku_id: str, hub: str, usable_on: date | None = None) -> list[sqlite3.Row]:
    """Batches of a product in a hub with stock, oldest expiry first (FEFO). usable_on: skip expired ones."""
    sql = ("SELECT b.* FROM inventory_batches b JOIN warehouse_bins w USING (bin_id) "
           "WHERE b.sku_id = ? AND w.hub_name = ? AND b.quantity_on_hand > 0")
    args: list = [sku_id, hub]
    if usable_on:
        sql += " AND b.expiry_date >= ?"
        args.append(usable_on.isoformat())
    return conn.execute(sql + " ORDER BY b.expiry_date, b.batch_id", args).fetchall()


def take_fefo(conn: sqlite3.Connection, sku_id: str, hub: str, qty: int) -> tuple[int, list[dict]]:
    """Remove up to qty units from the hub's usable batches, first-expiring first. Returns (taken, picks)."""
    left, picks = qty, []
    for b in hub_batches(conn, sku_id, hub, usable_on=config.today()):
        if left <= 0:
            break
        take = min(left, b["quantity_on_hand"])
        conn.execute("UPDATE inventory_batches SET quantity_on_hand = quantity_on_hand - ? WHERE batch_id = ?",
                     (take, b["batch_id"]))
        picks.append({"batch_id": b["batch_id"], "bin_id": b["bin_id"], "qty": take, "expiry_date": b["expiry_date"]})
        left -= take
    return qty - left, picks


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def business_now() -> str:
    """Business date + wall-clock time (the business date can be frozen for demos and tests)."""
    return f"{config.today().isoformat()}T{datetime.now():%H:%M:%S}"
