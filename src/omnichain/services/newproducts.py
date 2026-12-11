"""New products: a forecast from day one, borrowed from a similar product.

A product launched last week has too little history for the model (it needs
weeks of sales for its lag features). The usual answer in practice is an
analogue: "it will sell like X, about 60% as much". Here a person picks the
similar product and the scale; the forecast is that product's forecast x the
scale. After two weeks of real sales the scale is learned from them (sales of
the new product / sales of the similar one over the same days), and after
eight weeks, once the model has been retrained, the product uses its own
forecast. See forecasting/predict.py (_borrow_for_new_products).
"""

from __future__ import annotations

import difflib
import re
import sqlite3

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import sku_row, who


def _days_of_history(conn: sqlite3.Connection) -> dict[str, int]:
    return {r[0]: r[1] for r in conn.execute(
        "SELECT sku_id, COUNT(*) FROM daily_sales WHERE sale_date < ? GROUP BY sku_id", (config.today().isoformat(),))}


def similar_products(conn: sqlite3.Connection, sku_id: str, limit: int = 5) -> list[dict]:
    """Products in the same category with the most similar names (and enough history)."""
    me = sku_row(conn, sku_id)
    hist = _days_of_history(conn)
    from omnichain.forecasting.predict import NEW_PRODUCT_DAYS
    rows = [r for r in conn.execute("SELECT sku_id, sku_name, category FROM skus WHERE sku_id != ?", (sku_id,))
            if hist.get(r[0], 0) >= NEW_PRODUCT_DAYS]
    base = re.sub(r" (Premium|Economy)\b", "", me["sku_name"]).lower()
    scored = sorted(rows, key=lambda r: (r[2] != me["category"], -difflib.SequenceMatcher(None, base, r[1].lower()).ratio()))
    return [{"sku_id": r[0], "sku_name": r[1], "category": r[2]} for r in scored[:limit]]


def list_new_products(conn: sqlite3.Connection) -> dict:
    from omnichain.forecasting.predict import NEW_PRODUCT_DAYS, forecast_demand
    hist = _days_of_history(conn)
    links = {r["sku_id"]: dict(r) for r in conn.execute("SELECT * FROM new_products")}
    out = []
    for r in conn.execute("SELECT sku_id, sku_name, category FROM skus ORDER BY sku_id"):
        days = hist.get(r[0], 0)
        if days >= NEW_PRODUCT_DAYS and r[0] not in links:
            continue
        fc = forecast_demand(conn, r[0])
        out.append({"sku_id": r[0], "sku_name": r[1], "category": r[2], "days_of_history": days,
                    "link": links.get(r[0]), "method": fc.method, "like": fc.like, "note": fc.note,
                    "avg_daily_next_7d": round(sum(u for _, u in fc.daily[:7]) / 7, 1),
                    "graduated": days >= NEW_PRODUCT_DAYS and fc.method == "ml_model",
                    "suggestions": [] if r[0] in links else similar_products(conn, r[0], 3)})
    return {"products": out, "new_after_days": NEW_PRODUCT_DAYS,
            "how": ("Under 8 weeks of sales: forecast = a similar product's forecast x a scale. With 2+ weeks of sales "
                    "the scale is learned from them; after 8 weeks and a retrain the product gets its own forecast.")}


def set_like(conn: sqlite3.Connection, sku_id: str, like_sku_id: str, scale, by: str) -> dict:
    by = who(by)
    sku_row(conn, sku_id)
    sku_row(conn, like_sku_id)
    if sku_id == like_sku_id:
        raise OmniChainError("Pick a different product to copy from.")
    try:
        k = float(scale)
    except (TypeError, ValueError):
        raise OmniChainError("Scale must be a number, for example 0.6 for 60%.") from None
    if not 0.05 <= k <= 5:
        raise OmniChainError("Scale must be between 0.05 (5%) and 5 (five times).")
    conn.execute("INSERT INTO new_products VALUES (?,?,?,?,?) ON CONFLICT(sku_id) DO UPDATE SET like_sku_id = excluded.like_sku_id, "
                 "scale = excluded.scale, set_by = excluded.set_by",
                 (sku_id, like_sku_id, k, config.today().isoformat(), by))
    conn.commit()
    log_event(by, "new_product_linked", f"{sku_id} will be forecast like {like_sku_id} x {k:g} until it has its own history", sku_id)
    return {"sku_id": sku_id, "like_sku_id": like_sku_id, "scale": k}


def unlink(conn: sqlite3.Connection, sku_id: str, by: str) -> None:
    by = who(by)
    conn.execute("DELETE FROM new_products WHERE sku_id = ?", (sku_id,))
    conn.commit()
    log_event(by, "new_product_unlinked", f"{sku_id} no longer borrows another product's forecast", sku_id)


def add_product(conn: sqlite3.Connection, data: dict, by: str) -> dict:
    """Create a product with its first supplier, and (optionally) the product it should be forecast like."""
    by = who(by)
    d = {k: (v.strip() if isinstance(v, str) else v) for k, v in (data or {}).items()}
    sku_id = (d.get("sku_id") or "").upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{2,30}", sku_id):
        raise OmniChainError("Product code: 3-31 letters, digits or dashes, like SKU-GHEE-11.")
    if conn.execute("SELECT 1 FROM skus WHERE sku_id = ?", (sku_id,)).fetchone():
        raise OmniChainError(f"{sku_id} already exists.")
    name = d.get("sku_name") or ""
    if len(name) < 3:
        raise OmniChainError("Enter the product's name.")
    storage = (d.get("storage") or "AMBIENT").upper()
    if storage not in ("COLD", "AMBIENT"):
        raise OmniChainError("Storage must be cold or ambient.")

    def num(key, what, lo, hi, cast=float):
        try:
            v = cast(d.get(key))
        except (TypeError, ValueError):
            raise OmniChainError(f"{what} must be a number.") from None
        if not lo <= v <= hi:
            raise OmniChainError(f"{what} must be between {lo:g} and {hi:g}.")
        return v
    shelf = num("shelf_life_days", "Shelf life (days)", 1, 3650, int)
    safety = num("safety_stock", "Safety stock", 0, 100_000, int)
    lo_c = hi_c = None
    if storage == "COLD":
        lo_c, hi_c = num("min_temp_c", "Lowest temperature", -40, 20), num("max_temp_c", "Highest temperature", -30, 25)
        if lo_c >= hi_c:
            raise OmniChainError("The lowest temperature must be below the highest.")
    sup = d.get("supplier_id") or ""
    if not conn.execute("SELECT 1 FROM suppliers WHERE supplier_id = ?", (sup,)).fetchone():
        raise OmniChainError("Choose the supplier.")
    cost = num("unit_cost_inr", "Cost per unit", 0.01, 10_000_000)
    moq = num("moq_units", "Minimum order", 1, 100_000, int)
    lead = num("lead_time_days", "Delivery time (days)", 1, 120, int)
    conn.execute("INSERT INTO skus VALUES (?,?,?,?,?,?,?,?)",
                 (sku_id, name[:100], (d.get("category") or "general").lower()[:30], storage, lo_c, hi_c, shelf, safety))
    conn.execute("INSERT INTO supplier_catalogue VALUES (?,?,?,?,?)", (sup, sku_id, cost, moq, lead))
    hubs = [r[0] for r in conn.execute("SELECT hub_name FROM hubs ORDER BY hub_name")]
    conn.executemany("INSERT INTO hub_demand_share VALUES (?,?,?)", [(sku_id, h, round(1 / len(hubs), 4)) for h in hubs])
    conn.commit()
    log_event(by, "product_added", f"Added product {sku_id} ({name}) from {sup} at Rs {cost:,.2f}", sku_id)
    out = {"sku_id": sku_id}
    if d.get("like_sku_id"):
        out["link"] = set_like(conn, sku_id, d["like_sku_id"], d.get("scale") or 1.0, by)
    return out
