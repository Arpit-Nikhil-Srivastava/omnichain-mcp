"""Dashboard API for the day-to-day operations pages (round 13).

Customer orders and returns, live sales (and the public /api/v1/sales feed for
billing systems), stock counts, transfers, write-offs, the weekly purchase
plan, supplier claims and delivery times, product classes, unusual sales and
new products. Each endpoint is a thin wrapper over a service function; who may
call what is decided by the role rules in services/users.py.
"""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from omnichain.db import connect
from omnichain.services import OmniChainError


def _err(exc: Exception, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=status)


async def _body(request: Request) -> dict:
    from omnichain.dashboard.app import _body as body
    return await body(request)


def _can(request: Request, role: str) -> bool:
    """Signed-in role at least `role`; with sign-in off everyone can (one-person shop)."""
    from omnichain.services.users import RANK
    user = getattr(request.state, "user", None)
    return user is None or RANK.get(user["role"], -1) >= RANK[role]


def _run(fn):
    """Wrap a service call: OmniChainError -> 400 with the message."""
    async def endpoint(request: Request) -> JSONResponse:
        try:
            with connect() as conn:
                return JSONResponse(await fn(request, conn))
        except OmniChainError as exc:
            return _err(exc)
    return endpoint


def _q(request: Request, key: str, default=None):
    v = request.query_params.get(key)
    return v if v not in (None, "") else default


# ---------------------------------------------------------------- customer orders & returns
@_run
async def orders_list(request, conn):
    from omnichain.services.custorders import list_customers, list_orders
    out = list_orders(conn, _q(request, "status"), _q(request, "hub"), int(_q(request, "days", 30)))
    out["customers"] = list_customers(conn)
    out["hubs"] = [dict(r) for r in conn.execute("SELECT hub_name, city FROM hubs ORDER BY hub_name")]
    return out


@_run
async def orders_create(request, conn):
    from omnichain.services.custorders import create_order
    b = await _body(request)
    return create_order(conn, b.get("customer", ""), b.get("hub", ""), b.get("lines") or [], b.get("need_by", ""),
                        b.get("by", ""), b.get("note", ""), bool(b.get("backorder")))


@_run
async def orders_dispatch(request, conn):
    from omnichain.services.custorders import dispatch_order
    b = await _body(request)
    return dispatch_order(conn, request.path_params["order_id"], b.get("by", ""), b.get("vehicle", ""))


@_run
async def orders_cancel(request, conn):
    from omnichain.services.custorders import cancel_order
    b = await _body(request)
    return cancel_order(conn, request.path_params["order_id"], b.get("by", ""), b.get("reason", ""))


@_run
async def returns_list(request, conn):
    from omnichain.services.returns import list_returns
    return list_returns(conn)


@_run
async def returns_create(request, conn):
    from omnichain.services.returns import record_return
    b = await _body(request)
    return record_return(conn, b.get("customer", ""), b.get("hub", ""), b.get("sku_id", ""), b.get("qty"), b.get("reason", ""),
                         b.get("condition", ""), b.get("by", ""), b.get("order_id") or None, b.get("expiry") or None)


# ---------------------------------------------------------------- live sales
@_run
async def live(request, conn):
    from omnichain.services.pos import live_today
    return live_today(conn)


@_run
async def live_simulate(request, conn):
    from omnichain.services.pos import simulate_bills
    b = await _body(request)
    return simulate_bills(conn, b.get("bills") or 3)


@_run
async def keys_list(request, conn):
    from omnichain.services.pos import list_keys
    return {"keys": list_keys()}


@_run
async def keys_create(request, conn):
    from omnichain.services.pos import create_key
    b = await _body(request)
    return create_key(b.get("name", ""), b.get("by", ""))


@_run
async def keys_off(request, conn):
    from omnichain.services.pos import turn_off_key
    b = await _body(request)
    turn_off_key(request.path_params["key_id"], b.get("by", ""))
    return {"ok": True}


async def v1_sales(request: Request) -> JSONResponse:
    """Public endpoint for billing systems. Needs an API key (Settings -> Live sales API keys)."""
    from omnichain.services.pos import check_key, note_key_use, record_bill
    auth = request.headers.get("authorization", "")
    raw = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-api-key")
    key = check_key(raw)
    if key is None:
        return JSONResponse({"error": "A valid API key is needed (header: Authorization: Bearer oc_live_...)."}, 401)
    try:
        body = await request.json()
    except ValueError:
        return _err(OmniChainError("Send the bill as JSON."))
    bills = body if isinstance(body, list) else [body]
    if not bills or len(bills) > 100 or not all(isinstance(b, dict) for b in bills):
        return _err(OmniChainError("Send one bill, or a list of up to 100 bills."))
    out = []
    try:
        with connect() as conn:
            for b in bills:
                out.append(record_bill(conn, b.get("hub", ""), b.get("lines") or [], b.get("bill_id"), b.get("sold_at"),
                                       source=f"api:{key['name']}"[:40]))
    except OmniChainError as exc:
        return JSONResponse({"error": str(exc), "accepted": out}, 400)
    note_key_use(key["id"], len(out))
    return JSONResponse({"accepted": len(out), "bills": out})


# ---------------------------------------------------------------- stock counts
@_run
async def counts_list(request, conn):
    from omnichain.services.counts import list_counts
    out = list_counts(conn)
    out["hubs"] = [dict(r) for r in conn.execute(
        "SELECT h.hub_name, h.city, MAX(w.aisle) AS aisles FROM hubs h JOIN warehouse_bins w USING (hub_name) GROUP BY h.hub_name")]
    return out


@_run
async def counts_create(request, conn):
    from omnichain.services.counts import create_count
    b = await _body(request)
    return create_count(conn, b.get("hub", ""), b.get("scope", ""), b.get("by", ""), b.get("aisle"), b.get("n") or 20)


@_run
async def count_get(request, conn):
    from omnichain.services.counts import get_count
    return get_count(conn, request.path_params["count_id"])


@_run
async def count_line(request, conn):
    from omnichain.services.counts import get_count, record_count
    b = await _body(request)
    r = record_count(conn, request.path_params["count_id"], b.get("batch_id", ""), b.get("counted"), b.get("by", ""))
    return {**r, "count": get_count(conn, request.path_params["count_id"])}


@_run
async def count_decide(request, conn):
    from omnichain.services.counts import decide_line, get_count
    b = await _body(request)
    decide_line(conn, request.path_params["count_id"], b.get("batch_id", ""), bool(b.get("accept")), b.get("by", ""))
    return get_count(conn, request.path_params["count_id"])


@_run
async def count_close(request, conn):
    from omnichain.services.counts import close_count
    b = await _body(request)
    return close_count(conn, request.path_params["count_id"], b.get("by", ""))


# ---------------------------------------------------------------- transfers
@_run
async def transfers_page(request, conn):
    from omnichain.services.transfer_runs import list_transfers
    from omnichain.services.transfers import suggest_transfers
    out = list_transfers(conn)
    out["suggestions"] = suggest_transfers(conn)["suggestions"]
    out["hubs"] = [dict(r) for r in conn.execute("SELECT hub_name, city FROM hubs ORDER BY hub_name")]
    return out


@_run
async def transfers_send(request, conn):
    from omnichain.services.transfer_runs import send_transfer
    b = await _body(request)
    return send_transfer(conn, b.get("sku_id", ""), b.get("from_hub", ""), b.get("to_hub", ""), b.get("qty"), b.get("by", ""))


@_run
async def transfers_receive(request, conn):
    from omnichain.services.transfer_runs import receive_transfer
    b = await _body(request)
    return receive_transfer(conn, request.path_params["transfer_id"], b.get("qty"), b.get("by", ""), b.get("bin_id") or None)


# ---------------------------------------------------------------- write-offs
@_run
async def writeoffs_list(request, conn):
    from omnichain.services.writeoffs import list_writeoffs
    return list_writeoffs(conn)


@_run
async def writeoffs_create(request, conn):
    from omnichain.services.writeoffs import request_writeoff
    b = await _body(request)
    return request_writeoff(conn, b.get("batch_id", ""), b.get("qty"), b.get("reason", ""), b.get("by", ""), b.get("note", ""),
                            can_approve=_can(request, "manager"))


@_run
async def writeoffs_decide(request, conn):
    from omnichain.services.writeoffs import decide_writeoff
    b = await _body(request)
    return decide_writeoff(conn, request.path_params["writeoff_id"], bool(b.get("approve")), b.get("by", ""), b.get("note", ""))


@_run
async def writeoffs_expired(request, conn):
    from omnichain.services.writeoffs import write_off_expired
    b = await _body(request)
    return write_off_expired(conn, b.get("by", ""), b.get("hub") or None)


@_run
async def batch_info(request, conn):
    from omnichain.services.common import unit_cost
    r = conn.execute("""SELECT b.*, w.hub_name, s.sku_name, s.storage FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                        JOIN skus s USING (sku_id) WHERE b.batch_id = ?""", (request.path_params["batch_id"],)).fetchone()
    if r is None:
        raise OmniChainError("Batch not found.")
    return {**dict(r), "unit_cost_inr": unit_cost(conn, r["sku_id"])}


@_run
async def bin_contents(request, conn):
    rows = conn.execute("""SELECT b.batch_id, b.sku_id, s.sku_name, b.quantity_on_hand, b.expiry_date FROM inventory_batches b
                           JOIN skus s USING (sku_id) WHERE b.bin_id = ? AND b.quantity_on_hand > 0 ORDER BY b.expiry_date""",
                        (request.path_params["bin_id"],)).fetchall()
    return {"bin_id": request.path_params["bin_id"], "batches": [dict(r) for r in rows]}


# ---------------------------------------------------------------- buying
@_run
async def plan(request, conn):
    from omnichain.services.weekly_plan import weekly_plan
    budget = _q(request, "budget")
    return weekly_plan(conn, float(budget) if budget else None)


@_run
async def plan_drafts(request, conn):
    from omnichain.services.weekly_plan import create_plan_drafts
    b = await _body(request)
    return create_plan_drafts(conn, b.get("by", ""), b.get("budget") or None, b.get("supplier_id") or None)


@_run
async def claims_list(request, conn):
    from omnichain.services.claims import list_claims
    return list_claims(conn)


@_run
async def claims_create(request, conn):
    from omnichain.services.claims import raise_claim
    b = await _body(request)
    return raise_claim(conn, b.get("shipment_id", ""), b.get("kind", ""), b.get("by", ""), b.get("amount_inr"), b.get("note", ""))


@_run
async def claims_update(request, conn):
    from omnichain.services.claims import update_claim
    b = await _body(request)
    return update_claim(conn, request.path_params["claim_id"], b.get("action", ""), b.get("by", ""), b.get("settled_inr"),
                        b.get("note", ""))


@_run
async def delivery_times(request, conn):
    from omnichain.services.leadtimes import delivery_times as dt
    return dt(conn)


# ---------------------------------------------------------------- planning
@_run
async def classes(request, conn):
    from omnichain.services.classes import product_classes
    return product_classes(conn)


@_run
async def unusual(request, conn):
    from omnichain.services.anomalies import unusual_sales
    return unusual_sales(conn)


@_run
async def unusual_one_off(request, conn):
    from omnichain.services.anomalies import mark_one_off
    b = await _body(request)
    return mark_one_off(conn, b.get("sku_id", ""), b.get("date", ""), b.get("by", ""), bool(b.get("undo")))


@_run
async def new_products(request, conn):
    from omnichain.services.newproducts import list_new_products
    out = list_new_products(conn)
    out["suppliers"] = [dict(r) for r in conn.execute("SELECT supplier_id, name FROM suppliers ORDER BY name")]
    out["all_products"] = [dict(r) for r in conn.execute("SELECT sku_id, sku_name, category FROM skus ORDER BY sku_name")]
    return out


@_run
async def new_product_add(request, conn):
    from omnichain.services.newproducts import add_product
    b = await _body(request)
    return add_product(conn, b, b.get("by", ""))


@_run
async def new_product_like(request, conn):
    from omnichain.services.newproducts import set_like, unlink
    b = await _body(request)
    if b.get("remove"):
        unlink(conn, request.path_params["sku_id"], b.get("by", ""))
        return {"ok": True}
    return set_like(conn, request.path_params["sku_id"], b.get("like_sku_id", ""), b.get("scale"), b.get("by", ""))


@_run
async def ops_summary(request, conn):
    """Counts for the Dashboard's operations strip (each links to its page)."""
    from omnichain import config
    from omnichain.services.anomalies import unusual_sales
    from omnichain.services.claims import suggestions
    today = config.today().isoformat()
    one = lambda sql, *a: conn.execute(sql, a).fetchone()[0] or 0  # noqa: E731
    un = unusual_sales(conn)
    sug = suggestions(conn)
    return {
        "orders_open": one("SELECT COUNT(*) FROM sales_orders WHERE status IN ('PENDING', 'PICKED')"),
        "orders_late": one("SELECT COUNT(*) FROM sales_orders o JOIN order_info i USING (order_id) WHERE o.status != 'SHIPPED' "
                           "AND i.need_by < ?", today),
        "to_dispatch": one("SELECT COUNT(*) FROM sales_orders WHERE status = 'PICKED'"),
        "transfers_on_road": one("SELECT COUNT(*) FROM hub_transfers WHERE status = 'IN_TRANSIT'"),
        "approvals": one("SELECT COUNT(*) FROM writeoffs WHERE status = 'PENDING'")
                     + one("SELECT COUNT(*) FROM stock_count_lines WHERE status = 'NEEDS_APPROVAL'"),
        "unusual": len([i for i in un["items"] if not i["one_off"] and not i["festival"]]),
        "claims": len(sug), "claims_inr": round(sum(c["amount_inr"] for c in sug)),
        "bills_today": one("SELECT COUNT(DISTINCT bill_id) FROM pos_sales WHERE sold_at >= ?", today),
        "new_products": one("SELECT COUNT(*) FROM new_products"),
        "size": (conn.execute("SELECT value FROM app_meta WHERE key = 'demo_size'").fetchone() or ["small"])[0],
        "hubs": [dict(r) for r in conn.execute("SELECT hub_name, city FROM hubs ORDER BY hub_name")],
        "products": one("SELECT COUNT(*) FROM skus"),
    }


ROUTES = [
    Route("/api/ops-summary", ops_summary),
    Route("/api/orders", orders_list),
    Route("/api/orders", orders_create, methods=["POST"]),
    Route("/api/orders/{order_id}/dispatch", orders_dispatch, methods=["POST"]),
    Route("/api/orders/{order_id}/cancel", orders_cancel, methods=["POST"]),
    Route("/api/returns", returns_list),
    Route("/api/returns", returns_create, methods=["POST"]),
    Route("/api/live", live),
    Route("/api/live/simulate", live_simulate, methods=["POST"]),
    Route("/api/live/keys", keys_list),
    Route("/api/live/keys", keys_create, methods=["POST"]),
    Route("/api/live/keys/{key_id}/off", keys_off, methods=["POST"]),
    Route("/api/v1/sales", v1_sales, methods=["POST"]),
    Route("/api/counts", counts_list),
    Route("/api/counts", counts_create, methods=["POST"]),
    Route("/api/counts/{count_id}", count_get),
    Route("/api/counts/{count_id}/line", count_line, methods=["POST"]),
    Route("/api/counts/{count_id}/decide", count_decide, methods=["POST"]),
    Route("/api/counts/{count_id}/close", count_close, methods=["POST"]),
    Route("/api/transfers", transfers_page),
    Route("/api/transfers/send", transfers_send, methods=["POST"]),
    Route("/api/transfers/{transfer_id}/receive", transfers_receive, methods=["POST"]),
    Route("/api/writeoffs", writeoffs_list),
    Route("/api/writeoffs", writeoffs_create, methods=["POST"]),
    Route("/api/writeoffs/expired", writeoffs_expired, methods=["POST"]),
    Route("/api/writeoffs/{writeoff_id}/decide", writeoffs_decide, methods=["POST"]),
    Route("/api/batch/{batch_id}", batch_info),
    Route("/api/bin/{bin_id}", bin_contents),
    Route("/api/plan", plan),
    Route("/api/plan/drafts", plan_drafts, methods=["POST"]),
    Route("/api/claims", claims_list),
    Route("/api/claims", claims_create, methods=["POST"]),
    Route("/api/claims/{claim_id}", claims_update, methods=["POST"]),
    Route("/api/delivery-times", delivery_times),
    Route("/api/classes", classes),
    Route("/api/unusual", unusual),
    Route("/api/unusual/one-off", unusual_one_off, methods=["POST"]),
    Route("/api/new-products", new_products),
    Route("/api/new-products", new_product_add, methods=["POST"]),
    Route("/api/new-products/{sku_id}/like", new_product_like, methods=["POST"]),
]
