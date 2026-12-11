"""One small cache for expensive answers (forecasts, alerts, supplier scores).

Every entry is keyed on a fingerprint of everything an answer can depend on:
the database file and its write-ahead log, the trained model, the purchase-order
drafts, the business rules, the handled/snoozed list and the business date.
Change any of them and the next request recomputes, so a cached answer is never
stale. Several processes (dashboard, MCP server) each keep their own cache.
"""

from __future__ import annotations

import copy
import threading
from collections import OrderedDict
from pathlib import Path

from omnichain import config

_LOCK = threading.Lock()
_STORE: "OrderedDict[tuple, object]" = OrderedDict()
MAX_ENTRIES = 3000   # 200 products x a few cached answers each, with room for older versions
stats = {"hits": 0, "misses": 0}


def _mtime(p: Path) -> tuple[int, int]:
    try:
        st = p.stat()
        return st.st_mtime_ns, st.st_size
    except OSError:
        return 0, 0


def data_key() -> tuple:
    """Fingerprint of the database (and its WAL file, where recent writes live) and the model."""
    from omnichain.forecasting.train import MODEL_FILE
    db = config.db_path()
    # The -wal file is created and removed as connections open and close, so only its size
    # counts: a write either grows it or (after a checkpoint) changes the main file.
    return (str(db), _mtime(db), _mtime(db.with_name(db.name + "-wal"))[1], _mtime(config.models_dir() / MODEL_FILE),
            config.today().isoformat())


def state_key() -> tuple:
    """data_key plus everything people change outside the database."""
    drafts = config.drafts_dir()
    draft_state = tuple(sorted((f.name, _mtime(f)) for f in drafts.glob("PO-*.json"))) if drafts.exists() else ()
    data = config.home_dir() / "data"
    return data_key() + (draft_state, _mtime(config.settings_path()), _mtime(data / "handled.json"))


def _table_exists(conn, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone() is not None


def sku_keys(conn) -> dict:
    """A small fingerprint per product of everything its stock projection reads from the database
    (its batches, its shipments, its transfers), computed for all products in three grouped queries
    after each change. A live bill for 2 products changes only those 2 fingerprints, so only they
    are recalculated, instead of all 200."""
    def compute():
        out: dict = {}
        for sku, *v in conn.execute("SELECT sku_id, COUNT(*), TOTAL(quantity_on_hand), MAX(rowid), MAX(expiry_date) "
                                    "FROM inventory_batches GROUP BY sku_id"):
            out.setdefault(sku, []).append(("b", *v))
        for sku, *v in conn.execute("SELECT sku_id, COUNT(*), SUM(status = 'IN_TRANSIT'), TOTAL(COALESCE(qty_received, -1)), "
                                    "MAX(rowid) FROM shipments GROUP BY sku_id"):
            out.setdefault(sku, []).append(("s", *v))
        if _table_exists(conn, "hub_transfers"):
            for sku, *v in conn.execute("SELECT sku_id, COUNT(*), SUM(status = 'IN_TRANSIT') FROM hub_transfers GROUP BY sku_id"):
                out.setdefault(sku, []).append(("t", *v))
        glob = tuple(conn.execute("SELECT COUNT(*), TOTAL(COALESCE(qty_received, -1)), MAX(rowid) FROM shipments").fetchone())
        skus = tuple(conn.execute("SELECT COUNT(*), TOTAL(safety_stock), TOTAL(shelf_life_days) FROM skus").fetchone())
        cat = tuple(conn.execute("SELECT COUNT(*), TOTAL(unit_cost_inr), TOTAL(lead_time_days), TOTAL(moq_units) "
                                 "FROM supplier_catalogue").fetchone())
        place = tuple(conn.execute("SELECT (SELECT COUNT(*) FROM hubs), COUNT(*), TOTAL(is_cold_storage) "
                                   "FROM warehouse_bins").fetchone())
        return {"per_sku": {k: tuple(v) for k, v in out.items()}, "shared": glob + skus + cat + place}
    return memo("sku_keys", data_key(), compute, copy_result=False)


def sku_state_key(conn, sku_id: str) -> tuple:
    """Like state_key, but for one product: unchanged when only OTHER products' stock moved."""
    from omnichain.forecasting.predict import _model_key, sales_key
    keys = sku_keys(conn)
    drafts = config.drafts_dir()
    draft_state = tuple(sorted((f.name, _mtime(f)) for f in drafts.glob("PO-*.json"))) if drafts.exists() else ()
    return (sku_id, keys["per_sku"].get(sku_id), keys["shared"], sales_key(conn), _model_key(), draft_state,
            _mtime(config.settings_path()), config.today().isoformat(), str(config.db_path()))


def memo(name: str, key: tuple, compute, copy_result: bool = True):
    """Return the cached value for (name, key) or compute and store it."""
    full = (name,) + key
    with _LOCK:
        if full in _STORE:
            _STORE.move_to_end(full)
            stats["hits"] += 1
            value = _STORE[full]
            return copy.deepcopy(value) if copy_result else value
    value = compute()
    with _LOCK:
        stats["misses"] += 1
        _STORE[full] = value
        while len(_STORE) > MAX_ENTRIES:
            _STORE.popitem(last=False)
    return copy.deepcopy(value) if copy_result else value


def clear() -> None:
    with _LOCK:
        _STORE.clear()
