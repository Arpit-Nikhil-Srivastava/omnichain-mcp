"""SQLite schema and connection helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from omnichain import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS hubs (
    hub_name        TEXT PRIMARY KEY,
    city            TEXT NOT NULL,
    lat             REAL NOT NULL,
    lon             REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id     TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    origin_city     TEXT NOT NULL,
    lat             REAL NOT NULL,
    lon             REAL NOT NULL
);

-- Product master. Temperature range is NULL for ambient products.
CREATE TABLE IF NOT EXISTS skus (
    sku_id          TEXT PRIMARY KEY,
    sku_name        TEXT NOT NULL,
    category        TEXT NOT NULL,
    storage         TEXT NOT NULL CHECK (storage IN ('COLD', 'AMBIENT')),
    min_temp_c      REAL,
    max_temp_c      REAL,
    shelf_life_days INTEGER NOT NULL CHECK (shelf_life_days > 0),
    safety_stock    INTEGER NOT NULL CHECK (safety_stock >= 0),
    CHECK (storage = 'AMBIENT' OR (min_temp_c IS NOT NULL AND max_temp_c IS NOT NULL AND min_temp_c < max_temp_c))
);

-- Which supplier is allowed to sell which SKU, at what price and lead time.
CREATE TABLE IF NOT EXISTS supplier_catalogue (
    supplier_id     TEXT NOT NULL REFERENCES suppliers(supplier_id),
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    unit_cost_inr   REAL NOT NULL CHECK (unit_cost_inr > 0),
    moq_units       INTEGER NOT NULL CHECK (moq_units > 0),
    lead_time_days  INTEGER NOT NULL CHECK (lead_time_days > 0),
    PRIMARY KEY (supplier_id, sku_id)
);

CREATE TABLE IF NOT EXISTS shipments (
    shipment_id     TEXT PRIMARY KEY,
    supplier_id     TEXT NOT NULL,
    sku_id          TEXT NOT NULL,
    destination_hub TEXT NOT NULL REFERENCES hubs(hub_name),
    qty_ordered     INTEGER NOT NULL CHECK (qty_ordered > 0),
    qty_received    INTEGER CHECK (qty_received >= 0),
    dispatched_on   TEXT NOT NULL,
    expected_arrival TEXT NOT NULL,
    actual_arrival  TEXT,
    status          TEXT NOT NULL CHECK (status IN ('IN_TRANSIT', 'DELIVERED')),
    FOREIGN KEY (supplier_id, sku_id) REFERENCES supplier_catalogue(supplier_id, sku_id),
    CHECK ((status = 'DELIVERED') = (actual_arrival IS NOT NULL AND qty_received IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_shipments_supplier ON shipments(supplier_id);

-- Data-logger readings for cold-chain shipments.
CREATE TABLE IF NOT EXISTS temperature_readings (
    shipment_id     TEXT NOT NULL REFERENCES shipments(shipment_id),
    recorded_at     TEXT NOT NULL,
    temp_c          REAL NOT NULL,
    PRIMARY KEY (shipment_id, recorded_at)
);

CREATE TABLE IF NOT EXISTS warehouse_bins (
    bin_id          TEXT PRIMARY KEY,
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    aisle           INTEGER NOT NULL CHECK (aisle >= 1),
    rack            INTEGER NOT NULL CHECK (rack >= 1),
    is_cold_storage INTEGER NOT NULL DEFAULT 0 CHECK (is_cold_storage IN (0, 1)),
    UNIQUE (hub_name, aisle, rack)
);

CREATE TABLE IF NOT EXISTS inventory_batches (
    batch_id        TEXT PRIMARY KEY,
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    bin_id          TEXT NOT NULL REFERENCES warehouse_bins(bin_id),
    quantity_on_hand INTEGER NOT NULL CHECK (quantity_on_hand >= 0),
    received_date   TEXT NOT NULL,
    expiry_date     TEXT NOT NULL,
    CHECK (expiry_date > received_date)
);
CREATE INDEX IF NOT EXISTS idx_batches_sku ON inventory_batches(sku_id, expiry_date);

CREATE TABLE IF NOT EXISTS sales_orders (
    order_id        TEXT PRIMARY KEY,
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    customer        TEXT NOT NULL,
    created_on      TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('PENDING', 'PICKED', 'SHIPPED'))
);

CREATE TABLE IF NOT EXISTS sales_order_lines (
    order_id        TEXT NOT NULL REFERENCES sales_orders(order_id),
    line_no         INTEGER NOT NULL,
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);

-- Share of each SKU's network demand served from each hub (sums to 1 per SKU).
CREATE TABLE IF NOT EXISTS hub_demand_share (
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    share           REAL NOT NULL CHECK (share >= 0 AND share <= 1),
    PRIMARY KEY (sku_id, hub_name)
);

-- Daily units sold per SKU (all hubs). Training data for the demand model.
CREATE TABLE IF NOT EXISTS daily_sales (
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    sale_date       TEXT NOT NULL,
    units           INTEGER NOT NULL CHECK (units >= 0),
    PRIMARY KEY (sku_id, sale_date)
);

-- The same sales split by the hub that served them. Used to learn each hub's
-- current share of demand (per-hub forecasts) instead of a fixed plan.
CREATE TABLE IF NOT EXISTS hub_daily_sales (
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    sale_date       TEXT NOT NULL,
    units           INTEGER NOT NULL CHECK (units >= 0),
    PRIMARY KEY (sku_id, hub_name, sale_date)
);
CREATE INDEX IF NOT EXISTS idx_hub_sales_date ON hub_daily_sales(sale_date);
CREATE INDEX IF NOT EXISTS idx_daily_sales_date ON daily_sales(sale_date);
CREATE INDEX IF NOT EXISTS idx_bins_hub ON warehouse_bins(hub_name, is_cold_storage);
CREATE INDEX IF NOT EXISTS idx_batches_bin ON inventory_batches(bin_id);
CREATE INDEX IF NOT EXISTS idx_shipments_sku ON shipments(sku_id, status);

-- ===== Round 13: day-to-day operations =====================================
-- New tables only (older databases gain them on the next start; nothing is rebuilt).

-- Customers a sales person can pick when taking an order.
CREATE TABLE IF NOT EXISTS customers (
    customer_id     TEXT PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    city            TEXT NOT NULL,
    phone           TEXT,
    kind            TEXT NOT NULL DEFAULT 'Retail'
);

-- Extra facts about a customer order (sales_orders keeps its original columns).
CREATE TABLE IF NOT EXISTS order_info (
    order_id        TEXT PRIMARY KEY REFERENCES sales_orders(order_id),
    need_by         TEXT,
    created_by      TEXT,
    created_at      TEXT,
    picked_at       TEXT,
    picked_by       TEXT,
    dispatched_at   TEXT,
    dispatched_by   TEXT,
    vehicle         TEXT,
    note            TEXT,
    source          TEXT
);

-- Bills pushed live from a shop's billing system (or the built-in shop simulator).
CREATE TABLE IF NOT EXISTS pos_sales (
    sale_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id         TEXT NOT NULL,
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    qty             INTEGER NOT NULL CHECK (qty > 0),
    sold_at         TEXT NOT NULL,
    source          TEXT NOT NULL,
    short_qty       INTEGER NOT NULL DEFAULT 0,
    UNIQUE (bill_id, sku_id)
);
CREATE INDEX IF NOT EXISTS idx_pos_time ON pos_sales(sold_at);

CREATE TABLE IF NOT EXISTS customer_returns (
    return_id       TEXT PRIMARY KEY,
    order_id        TEXT,
    customer        TEXT NOT NULL,
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    qty             INTEGER NOT NULL CHECK (qty > 0),
    reason          TEXT NOT NULL,
    condition       TEXT NOT NULL CHECK (condition IN ('RESELL', 'WRITE_OFF')),
    batch_id        TEXT,
    credit_inr      REAL NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL,
    created_by      TEXT NOT NULL
);

-- Cycle counts: a list of batches to count in one hub, counted on a phone.
CREATE TABLE IF NOT EXISTS stock_counts (
    count_id        TEXT PRIMARY KEY,
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    scope           TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('OPEN', 'CLOSED')),
    created_at      TEXT NOT NULL,
    created_by      TEXT NOT NULL,
    closed_at       TEXT,
    closed_by       TEXT
);
CREATE TABLE IF NOT EXISTS stock_count_lines (
    count_id        TEXT NOT NULL REFERENCES stock_counts(count_id),
    batch_id        TEXT NOT NULL,
    bin_id          TEXT NOT NULL,
    sku_id          TEXT NOT NULL,
    system_qty      INTEGER NOT NULL,
    counted_qty     INTEGER,
    counted_by      TEXT,
    status          TEXT NOT NULL DEFAULT 'TODO'
                    CHECK (status IN ('TODO', 'MATCH', 'ADJUSTED', 'NEEDS_APPROVAL', 'REJECTED')),
    PRIMARY KEY (count_id, batch_id)
);

-- Stock sent from one hub to another and received there.
CREATE TABLE IF NOT EXISTS hub_transfers (
    transfer_id     TEXT PRIMARY KEY,
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    from_hub        TEXT NOT NULL REFERENCES hubs(hub_name),
    to_hub          TEXT NOT NULL REFERENCES hubs(hub_name),
    qty             INTEGER NOT NULL CHECK (qty > 0),
    status          TEXT NOT NULL CHECK (status IN ('IN_TRANSIT', 'RECEIVED')),
    sent_on         TEXT NOT NULL,
    sent_by         TEXT NOT NULL,
    expected_arrival TEXT NOT NULL,
    received_on     TEXT,
    received_by     TEXT,
    received_qty    INTEGER
);
CREATE TABLE IF NOT EXISTS hub_transfer_lines (
    transfer_id     TEXT NOT NULL REFERENCES hub_transfers(transfer_id),
    batch_id        TEXT NOT NULL,
    qty             INTEGER NOT NULL CHECK (qty > 0),
    received_date   TEXT NOT NULL,
    expiry_date     TEXT NOT NULL,
    new_batch_id    TEXT,
    PRIMARY KEY (transfer_id, batch_id)
);

-- Stock removed because it is damaged, expired, spoiled or lost.
CREATE TABLE IF NOT EXISTS writeoffs (
    writeoff_id     TEXT PRIMARY KEY,
    batch_id        TEXT NOT NULL,
    sku_id          TEXT NOT NULL REFERENCES skus(sku_id),
    hub_name        TEXT NOT NULL REFERENCES hubs(hub_name),
    qty             INTEGER NOT NULL CHECK (qty > 0),
    reason          TEXT NOT NULL,
    value_inr       REAL NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('PENDING', 'DONE', 'REJECTED')),
    created_on      TEXT NOT NULL,
    created_by      TEXT NOT NULL,
    decided_by      TEXT,
    note            TEXT,
    source          TEXT
);

-- Money claimed back from suppliers for short, spoiled or damaged deliveries.
CREATE TABLE IF NOT EXISTS supplier_claims (
    claim_id        TEXT PRIMARY KEY,
    supplier_id     TEXT NOT NULL REFERENCES suppliers(supplier_id),
    shipment_id     TEXT,
    sku_id          TEXT,
    kind            TEXT NOT NULL,
    units           INTEGER NOT NULL DEFAULT 0,
    amount_inr      REAL NOT NULL CHECK (amount_inr >= 0),
    status          TEXT NOT NULL CHECK (status IN ('OPEN', 'SENT', 'SETTLED', 'REJECTED')),
    created_on      TEXT NOT NULL,
    created_by      TEXT NOT NULL,
    sent_on         TEXT,
    closed_on       TEXT,
    settled_inr     REAL,
    note            TEXT,
    UNIQUE (shipment_id, kind)
);

-- Spikes a person marked as one-offs: the forecast uses used_units for that day (daily_sales is never changed).
CREATE TABLE IF NOT EXISTS sales_adjustments (
    sku_id          TEXT NOT NULL,
    sale_date       TEXT NOT NULL,
    original_units  INTEGER NOT NULL,
    used_units      REAL NOT NULL,
    reason          TEXT NOT NULL,
    set_by          TEXT NOT NULL,
    set_on          TEXT NOT NULL,
    PRIMARY KEY (sku_id, sale_date)
);

-- Small facts about the database itself (which demo size was generated, ...).
CREATE TABLE IF NOT EXISTS app_meta (
    key             TEXT PRIMARY KEY,
    value           TEXT
);

-- A product with little sales history borrows the demand pattern of a similar one.
CREATE TABLE IF NOT EXISTS new_products (
    sku_id          TEXT PRIMARY KEY REFERENCES skus(sku_id),
    like_sku_id     TEXT NOT NULL REFERENCES skus(sku_id),
    scale           REAL NOT NULL DEFAULT 1.0 CHECK (scale > 0),
    launched_on     TEXT,
    set_by          TEXT
);
"""

TABLES_IN_DELETE_ORDER = [
    "app_meta",
    "sales_adjustments",
    "new_products",
    "supplier_claims",
    "writeoffs",
    "hub_transfer_lines",
    "hub_transfers",
    "stock_count_lines",
    "stock_counts",
    "customer_returns",
    "pos_sales",
    "order_info",
    "customers",
    "hub_daily_sales",
    "hub_demand_share",
    "daily_sales",
    "sales_order_lines",
    "sales_orders",
    "inventory_batches",
    "warehouse_bins",
    "temperature_readings",
    "shipments",
    "supplier_catalogue",
    "skus",
    "suppliers",
    "hubs",
]


def get_connection(path: Path | None = None) -> sqlite3.Connection:
    path = path or config.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # timeout: wait up to 10 s for another writer instead of failing with "database is locked"
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    # WAL lets the dashboard, the MCP server and the CLI read while one of them writes
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Open a connection, commit on success, always close."""
    conn = get_connection(path)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(path: Path | None = None) -> None:
    with connect(path) as conn:
        conn.executescript(SCHEMA)


def database_exists() -> bool:
    path = config.db_path()
    if not path.exists():
        return False
    with connect(path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='skus'"
        ).fetchone()
        return bool(row[0])


if __name__ == "__main__":
    init_db()
    print(f"Database schema ready at {config.db_path()}")
