"""OmniChain dashboard: a local web page for people (not the AI).

    omnichain-dashboard            # opens http://127.0.0.1:8050 in your browser
    omnichain-dashboard --port 9000 --no-browser

It reads the same database and uses the same business logic as the MCP
server, so what you see here matches what Claude sees. The one thing only
this page (and the omnichain-approve CLI) can do is approve or reject
purchase orders: the AI has no tool for that.
"""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
import asyncio
import hashlib
import json
import threading
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

import logging
import time
import traceback

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from omnichain import config
from omnichain.db import connect, database_exists
from omnichain.forecasting.predict import forecast_demand, load_bundle
from omnichain.dashboard.humanize import humanize_alerts, translate_action
from omnichain.forecasting.train import METRICS_FILE
from omnichain.services import OmniChainError
from omnichain.services.alerts import control_tower_snapshot
from omnichain.services.inventory import forecast_stockout_and_expiry
from omnichain.services.picking import list_pending_orders, plan_pick_route
from omnichain.services.activity import count_events, log_event, read_events
from omnichain.services.clearance import clearance_plan
from omnichain.services.procurement import PENDING, decide, draft_purchase_order, list_drafts, undo_decision
from omnichain.services import tasks
from omnichain.services.receiving import record_arrival
from omnichain.services.picking import confirm_picked
from omnichain.services.suppliers import compare_suppliers
from omnichain.services.settings import current_rules, reset_rules, update_rules
from omnichain.services.shipments import audit_shipment, cold_chain_status, shipment_row, timing_status
from omnichain.services.suppliers import supplier_scorecard
from omnichain.services.transfers import suggest_transfers
from omnichain.services.weather import route_weather

STATIC = Path(__file__).parent / "static"


def _lang(request: Request) -> str:
    return "hi" if request.query_params.get("lang") == "hi" else "en"


def _err(exc: Exception, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": str(exc)}, status_code=status)


def _names(conn) -> dict:
    return {
        "skus": {r["sku_id"]: r["sku_name"] for r in conn.execute("SELECT sku_id, sku_name FROM skus")},
        "suppliers": {r["supplier_id"]: r["name"] for r in conn.execute("SELECT supplier_id, name FROM suppliers")},
    }


async def overview(request: Request) -> JSONResponse:
    with connect() as conn:
        snap = control_tower_snapshot(conn)
        snap["cards"] = humanize_alerts(conn, snap["alerts"], _lang(request))
        done = tasks.active()
        for c in snap["cards"]:
            c["key"] = f"{c['type']}:{c['ref']}"
            c["handled"] = done.get(c["key"])
        snap["open_summary"] = {s: sum(c["severity"] == s and not c["handled"] for c in snap["cards"])
                                for s in ("CRITICAL", "HIGH", "MEDIUM")}
        for a in snap["alerts"]:
            a.pop("transfer", None)
            a.pop("clearance", None)
        names = _names(conn)
        delivered = conn.execute(
            "SELECT COUNT(*), SUM(actual_arrival <= expected_arrival AND qty_received >= qty_ordered) "
            "FROM shipments WHERE status = 'DELIVERED' AND dispatched_on >= ?",
            ((config.today() - timedelta(days=90)).isoformat(),),
        ).fetchone()
        in_transit = conn.execute("SELECT COUNT(*) FROM shipments WHERE status = 'IN_TRANSIT'").fetchone()[0]
    otif = round(delivered[1] / delivered[0] * 100, 1) if delivered[0] else None
    return JSONResponse({**snap, "names": names, "network_otif_90d": otif, "in_transit": in_transit,
                         "model_trained": load_bundle() is not None})


async def shipments(request: Request) -> JSONResponse:
    since = (config.today() - timedelta(days=14)).isoformat()
    rows = []
    with connect() as conn:
        ids = [r[0] for r in conn.execute(
            "SELECT shipment_id FROM shipments WHERE status = 'IN_TRANSIT' OR actual_arrival >= ? "
            "ORDER BY status DESC, expected_arrival DESC", (since,))]
        for sid in ids:
            row = shipment_row(conn, sid)
            t = timing_status(row)
            cold = cold_chain_status(conn, row)
            rows.append({
                "shipment_id": sid, "sku_id": row["sku_id"], "sku_name": row["sku_name"],
                "supplier_id": row["supplier_id"], "supplier_name": row["supplier_name"],
                "lane": f"{row['origin_city']} → {row['dest_city']}", "status": t["state"],
                "expected_arrival": row["expected_arrival"], "actual_arrival": row["actual_arrival"],
                "late_days": t.get("overdue_days") or t.get("delay_days") or 0,
                "in_full": t.get("in_full"), "qty_ordered": row["qty_ordered"], "qty_received": row["qty_received"],
                "cold_verdict": cold["verdict"], "peak_c": cold.get("peak_c"),
            })
    return JSONResponse({"shipments": rows})


async def shipment_detail(request: Request) -> JSONResponse:
    sid = request.path_params["shipment_id"]
    try:
        with connect() as conn:
            audit = await audit_shipment(conn, sid, check_weather=True)
            readings = [{"t": r[0], "c": r[1]} for r in conn.execute(
                "SELECT recorded_at, temp_c FROM temperature_readings WHERE shipment_id = ? ORDER BY recorded_at", (sid,))]
    except OmniChainError as exc:
        return _err(exc, 404)
    audit["recommended_actions"] = [translate_action(a, _lang(request)) for a in audit["recommended_actions"]]
    return JSONResponse({**audit, "readings": readings})


async def inventory(request: Request) -> JSONResponse:
    out = []
    with connect() as conn:
        for (sku_id,) in conn.execute("SELECT sku_id FROM skus ORDER BY sku_id"):
            f = forecast_stockout_and_expiry(conn, sku_id)
            out.append({
                "sku_id": sku_id, "sku_name": f["sku_name"],
                "on_hand": f["stock"]["on_hand_usable"], "safety_stock": f["stock"]["safety_stock"],
                "avg_daily": f["demand_forecast"]["avg_daily_next_7d"],
                "days_until_stockout": f["projection"]["days_until_stockout"],
                "stockout_date": f["projection"]["stockout_date"],
                "waste_units": f["projection"]["total_projected_waste_units"],
                "urgency": f["replenishment"]["urgency"],
                "suggested_qty": f["replenishment"]["suggested_order_qty"],
                "supplier": f["replenishment"]["recommended_supplier"],
                "method": f["demand_forecast"]["method"],
            })
    order = {"CRITICAL": 0, "HIGH": 1, "OK": 2}
    out.sort(key=lambda x: (order[x["urgency"]], x["days_until_stockout"] if x["days_until_stockout"] is not None else 999))
    return JSONResponse({"today": config.today().isoformat(), "items": out})


async def inventory_detail(request: Request) -> JSONResponse:
    sku_id = request.path_params["sku_id"]
    try:
        with connect() as conn:
            f = forecast_stockout_and_expiry(conn, sku_id)
            today = config.today()
            hist = [{"d": r[0], "u": r[1]} for r in conn.execute(
                "SELECT sale_date, units FROM daily_sales WHERE sku_id = ? AND sale_date >= ? ORDER BY sale_date",
                (sku_id, (today - timedelta(days=56)).isoformat()))]
            fc = forecast_demand(conn, sku_id, start=today)
            tr = suggest_transfers(conn, sku_id)
            cl = clearance_plan(conn, sku_id)
            from omnichain.forecasting.hubs import hub_history, share_backtest
            hub_rows = tr["hub_positions"][0]["hubs"]
            hub_names = [h["hub"] for h in hub_rows]
            hub_view = {h["hub"]: {"history": hub_history(conn, sku_id, h["hub"]),
                                   "forecast": [{"d": d.isoformat(), "u": round(u * h["demand_share"], 2),
                                                 **({"lo": round(fc.low[i] * h["demand_share"], 2), "hi": round(fc.high[i] * h["demand_share"], 2)}
                                                    if fc.low else {})} for i, (d, u) in enumerate(fc.daily)]}
                        for h in hub_rows}
            mix = {"source": hub_rows[0].get("share_source", "plan") if hub_rows else "plan",
                   "backtest": share_backtest(conn, sku_id, hub_names, windows=3)}
            from omnichain.forecasting.accuracy import backtest_weeks
            bw = backtest_weeks()
            acc = (bw or {}).get("per_sku", {}).get(sku_id)
            acc = {k: acc[k] for k in ("model_err_pct", "trust", "bias_pct")} if acc else None
    except OmniChainError as exc:
        return _err(exc, 404)
    # The shelf check is done hub by hub (a batch in Nagpur cannot sell in Gurugram unless moved),
    # so show that number for batches on the shelf.
    hub_risk = {b["batch_id"]: b for p in cl["products"] for b in p["batches_at_risk"]}
    for b in f["fefo_sequence"]:
        if b["source"] == "on_hand":
            r = hub_risk.get(b["lot"])
            b["hub_waste_units"] = r["units_at_risk"] if r else 0
            b["hub_waste_value_inr"] = r["value_at_risk_inr"] if r else 0
            if r:
                b["projected_sold"] = r["will_sell"]
    f["clearance"] = {"units_at_risk": sum(b["units_at_risk"] for b in hub_risk.values()),
                      "recoverable_inr": sum(b["recommended"]["extra_revenue_inr"] for b in hub_risk.values() if b["recommended"])}
    return JSONResponse({**f, "history": hist, "hubs": hub_rows, "transfers": tr["suggestions"], "hub_view": hub_view, "hub_mix": mix, "accuracy": acc,
                         "forecast": [{"d": d.isoformat(), "u": round(u, 2), **({"lo": round(fc.low[i], 2), "hi": round(fc.high[i], 2)} if fc.low else {})}
                                      for i, (d, u) in enumerate(fc.daily)]})


async def warehouse(request: Request) -> JSONResponse:
    ids = [o for o in request.query_params.get("orders", "").split(",") if o]
    cold_last = request.query_params.get("cold_last", "1") != "0"
    try:
        with connect() as conn:
            pending = list_pending_orders(conn)
            route = plan_pick_route(conn, ids, cold_items_last=cold_last) if pending["count"] else {"routes": []}
            layout = {}
            for r in conn.execute("SELECT hub_name, MAX(aisle) AS aisles FROM warehouse_bins GROUP BY hub_name"):
                cold = [x[0] for x in conn.execute(
                    "SELECT DISTINCT aisle FROM warehouse_bins WHERE hub_name = ? AND is_cold_storage = 1", (r["hub_name"],))]
                layout[r["hub_name"]] = {"aisles": r["aisles"], "racks": config.RACKS_PER_AISLE, "cold_aisles": cold}
            names = _names(conn)
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"pending": pending, "plan": route, "layout": layout, "names": names})


async def suppliers(request: Request) -> JSONResponse:
    with connect() as conn:
        ids = [r[0] for r in conn.execute("SELECT supplier_id FROM suppliers ORDER BY supplier_id")]
        from omnichain.services.suppliers import supplier_trend
        cards = [supplier_scorecard(conn, s) | {"trend": supplier_trend(conn, s)} for s in ids]
    return JSONResponse({"suppliers": cards})


async def supplier_review_api(request: Request) -> JSONResponse:
    from omnichain.services.suppliers import supplier_review
    try:
        with connect() as conn:
            r = supplier_review(conn, request.path_params["supplier_id"], request.query_params.get("month") or None)
            r["names"] = _names(conn)
            return JSONResponse(r)
    except OmniChainError as exc:
        return _err(exc, 404)


async def purchase_orders(request: Request) -> JSONResponse:
    drafts = list_drafts(details=True)
    with connect() as conn:
        names = _names(conn)
        lines = {(r["supplier_id"], r["sku_id"]): dict(r) for r in conn.execute("SELECT * FROM supplier_catalogue")}
        for d in drafts:
            d["moq_units"] = lines.get((d["supplier_id"], d["sku_id"]), {}).get("moq_units")
            if d["status"] != PENDING:
                continue
            f = forecast_stockout_and_expiry(conn, d["sku_id"])
            p = f["projection"]
            d["context"] = {  # the facts an approver needs next to the button
                "on_hand": f["stock"]["on_hand_usable"], "safety_stock": f["stock"]["safety_stock"],
                "avg_daily": f["demand_forecast"]["avg_daily_next_7d"],
                "stockout_date": p["stockout_date"], "days_until_stockout": p["days_until_stockout"],
                "suggested_qty": f["replenishment"]["suggested_order_qty"],
                "arrives_after_stockout": bool(p["stockout_date"] and d["expected_delivery"] > p["stockout_date"]),
                "on_order": f["stock"]["on_order"],
            }
    return JSONResponse({"drafts": drafts, "names": names})


async def po_create(request: Request) -> JSONResponse:
    try:
        b = await _body(request)
        qty = b.get("quantity")
        if isinstance(qty, str) and qty.strip().isdigit():
            qty = int(qty)
        with connect() as conn:
            out = draft_purchase_order(conn, str(b.get("supplier_id", "")), str(b.get("sku_id", "")), qty,
                                       str(b.get("reason", "")), requested_by=str(b.get("by", "")))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"po": out["po"]})


async def supplier_options(request: Request) -> JSONResponse:
    try:
        with connect() as conn:
            return JSONResponse(compare_suppliers(conn, request.path_params["sku_id"]))
    except OmniChainError as exc:
        return _err(exc, 404)


async def receive_shipment(request: Request) -> JSONResponse:
    try:
        b = await _body(request)
        qty = b.get("qty")
        if isinstance(qty, str) and qty.strip().isdigit():
            qty = int(qty)
        with connect() as conn:
            out = record_arrival(conn, request.path_params["shipment_id"], qty, str(b.get("outcome", "")),
                                 str(b.get("by", "")), str(b.get("note", "")), (str(b["bin"]).strip().upper() or None) if b.get("bin") else None)
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse(out)


async def receive_info(request: Request) -> JSONResponse:
    from omnichain.services.receiving import receive_preview
    try:
        with connect() as conn:
            return JSONResponse(receive_preview(conn, request.path_params["shipment_id"]))
    except OmniChainError as exc:
        return _err(exc, 404)


async def scan(request: Request) -> JSONResponse:
    from omnichain.services.receiving import resolve_code
    try:
        with connect() as conn:
            return JSONResponse(resolve_code(conn, request.query_params.get("code", "")))
    except OmniChainError as exc:
        return _err(exc, 404)


async def bins(request: Request) -> JSONResponse:
    hub = request.query_params.get("hub")
    with connect() as conn:
        rows = [dict(r) for r in conn.execute(
            """SELECT w.bin_id, w.hub_name, w.aisle, w.rack, w.is_cold_storage,
                      (SELECT b.batch_id FROM inventory_batches b WHERE b.bin_id = w.bin_id AND b.quantity_on_hand > 0 LIMIT 1) AS batch
               FROM warehouse_bins w WHERE (? IS NULL OR w.hub_name = ?) ORDER BY w.hub_name, w.aisle, w.rack""", (hub, hub))]
        incoming = [dict(r) for r in conn.execute(
            """SELECT s.shipment_id, s.destination_hub, s.expected_arrival, s.qty_ordered, k.sku_name, p.name AS supplier
               FROM shipments s JOIN skus k USING (sku_id) JOIN suppliers p USING (supplier_id)
               WHERE s.status = 'IN_TRANSIT' ORDER BY s.expected_arrival""")]
    return JSONResponse({"bins": rows, "incoming": incoming})


LAN = {"on": False, "port": 8050}


def _lan_ip() -> str | None:
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))   # no packet is sent; this only picks the network card
        ip = s.getsockname()[0]
        s.close()
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


async def lan_info(request: Request) -> JSONResponse:
    ip = _lan_ip()
    return JSONResponse({"on": LAN["on"], "ip": ip, "url": f"http://{ip}:{LAN['port']}/#receive" if ip else None,
                         "how": "Stop the dashboard (Ctrl+C) and start it with: omnichain-dashboard --lan"})


async def warehouse_picked(request: Request) -> JSONResponse:
    try:
        b = await _body(request)
        orders = [str(o) for o in (b.get("orders") or [])]
        with connect() as conn:
            out = confirm_picked(conn, orders, str(b.get("by", "")), bool(b.get("cold_last", True)))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse(out)


async def handled_mark(request: Request) -> JSONResponse:
    try:
        b = await _body(request)
        rec = tasks.mark(str(b.get("key", "")), str(b.get("kind", "")), str(b.get("by", "")),
                         str(b.get("note", "")), b.get("until"), str(b.get("title", "")))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"record": rec})


async def handled_undo(request: Request) -> JSONResponse:
    try:
        b = await _body(request)
        tasks.unmark(str(b.get("key", "")), str(b.get("by", "")))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"ok": True})


async def _body(request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        raise OmniChainError("Invalid request body.") from None
    if not isinstance(body, dict):
        raise OmniChainError("Invalid request body.")
    user = getattr(request.state, "user", None)
    if user:  # signed in: actions are always recorded under the signed-in person
        body["by"] = user["name"]
    return body


def _role(request: Request) -> str | None:
    user = getattr(request.state, "user", None)
    return user["role"] if user else None


async def po_decision(request: Request) -> JSONResponse:
    po = request.path_params["po_number"]
    try:
        body = await _body(request)
        decision = body.get("decision")
        if decision not in ("approve", "reject"):
            raise OmniChainError("decision must be 'approve' or 'reject'.")
        comment = str(body.get("comment", "")).strip()
        if decision == "reject" and len(comment) < 3:
            raise OmniChainError("Please write why you are rejecting it, so the team and the AI know.")
        qty = body.get("quantity")
        if qty in ("", None):
            qty = None
        elif isinstance(qty, str) and qty.strip().isdigit():
            qty = int(qty)
        elif not isinstance(qty, int) or isinstance(qty, bool):
            raise OmniChainError("Quantity must be a whole number.")
        with connect() as conn:
            result = decide(po, decision == "approve", str(body.get("by", "")), comment, quantity=qty, conn=conn,
                            approver_role=_role(request))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"po": result})


async def po_undo(request: Request) -> JSONResponse:
    try:
        body = await _body(request)
        result = undo_decision(request.path_params["po_number"], str(body.get("by", "")))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"po": result})


async def clearance(request: Request) -> JSONResponse:
    with connect() as conn:
        plan = clearance_plan(conn)
    done = tasks.active()
    for p in plan["products"]:
        for b in p["batches_at_risk"]:
            b["done"] = done.get(f"CLEARANCE:{b['batch_id']}")
    return JSONResponse(plan)


async def settings_get(request: Request) -> JSONResponse:
    return JSONResponse(current_rules())


async def settings_save(request: Request) -> JSONResponse:
    try:
        body = await _body(request)
        result = update_rules(body.get("values") or {}, str(body.get("by", "")))
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse(result)


async def settings_reset(request: Request) -> JSONResponse:
    try:
        body = await _body(request)
        by = str(body.get("by", "")).strip()
        if not by:
            raise OmniChainError("Please enter your name: every rule change is recorded.")
    except OmniChainError as exc:
        return _err(exc)
    return JSONResponse({"rules": reset_rules(by)})


async def accuracy(request: Request) -> JSONResponse:
    from omnichain.cache import memo, state_key
    from omnichain.forecasting.accuracy import accuracy_report, log_file

    def compute():
        with connect() as conn:
            return accuracy_report(conn)
    lf = log_file()
    return JSONResponse(memo("accuracy", state_key() + (lf.stat().st_mtime_ns if lf.exists() else 0,), compute))


async def promise_check(request: Request) -> JSONResponse:
    from omnichain.services.promise import promise_order
    q = request.query_params
    try:
        qty = int(q.get("qty", "0"))
    except ValueError:
        return _err(OmniChainError("Quantity must be a whole number."))
    try:
        with connect() as conn:
            return JSONResponse(promise_order(conn, q.get("sku", ""), qty, q.get("hub", ""), q.get("by", "")))
    except OmniChainError as exc:
        return _err(exc)


async def promise_save(request: Request) -> JSONResponse:
    from omnichain.services.promise import create_promised_order
    try:
        b = await _body(request)
        with connect() as conn:
            return JSONResponse(create_promised_order(conn, str(b.get("sku", "")), int(b.get("qty") or 0), str(b.get("hub", "")),
                                                      str(b.get("by_date", "")), str(b.get("customer", "")), str(b.get("by", ""))))
    except (OmniChainError, ValueError) as exc:
        return _err(exc if isinstance(exc, OmniChainError) else OmniChainError("Quantity must be a whole number."))


async def health(request: Request) -> JSONResponse:
    from omnichain.services.health import system_health
    return JSONResponse(system_health(TIMINGS, STARTED, _lang(request)))


async def backup_now(request: Request) -> JSONResponse:
    from omnichain.backup import make_backup
    try:
        b = await _body(request)
        by = str(b.get("by", "")).strip()
        if not by:
            raise OmniChainError("Please enter your name: every backup is recorded.")
        return JSONResponse(make_backup("manual (dashboard)", by))
    except OmniChainError as exc:
        return _err(exc)


async def email_get(request: Request) -> JSONResponse:
    from omnichain.services.notify import email_settings
    return JSONResponse(email_settings())


async def email_save(request: Request) -> JSONResponse:
    from omnichain.services.notify import save_email_settings
    try:
        b = await _body(request)
        return JSONResponse(save_email_settings(b.get("values") or {}, str(b.get("by", ""))))
    except OmniChainError as exc:
        return _err(exc)


async def email_test(request: Request) -> JSONResponse:
    from omnichain.services.notify import send_digest, send_test
    try:
        b = await _body(request)
        by = str(b.get("by", "")).strip() or "Someone"
        if b.get("what") == "digest":
            return JSONResponse({"sent": send_digest(by)})
        send_test(by)
        return JSONResponse({"sent": "test"})
    except OmniChainError as exc:
        return _err(exc)


async def wa_get(request: Request) -> JSONResponse:
    from omnichain.services.whatsapp import digest_text, whatsapp_settings
    out = whatsapp_settings()
    out["preview"] = digest_text()[:1000]
    return JSONResponse(out)


async def wa_save(request: Request) -> JSONResponse:
    from omnichain.services.whatsapp import save_whatsapp_settings
    try:
        b = await _body(request)
        return JSONResponse(save_whatsapp_settings(b.get("values") or {}, str(b.get("by", ""))))
    except OmniChainError as exc:
        return _err(exc)


async def wa_test(request: Request) -> JSONResponse:
    from omnichain.services.whatsapp import send_digest_wa, send_whatsapp
    try:
        b = await _body(request)
        by = str(b.get("by", "")).strip() or "Someone"
        if b.get("what") == "digest":
            return JSONResponse({"sent": send_digest_wa()})
        n = send_whatsapp(f"OmniChain test from {by}: WhatsApp alerts are working.")
        return JSONResponse({"sent": n})
    except OmniChainError as exc:
        return _err(exc)


async def email_preview(request: Request) -> HTMLResponse:
    from omnichain.services.notify import build_digest
    subject, _, html = build_digest()
    return HTMLResponse(f"<title>{subject}</title><div style='padding:20px'><p style='color:#7b8394'>Subject: {subject}</p>{html}</div>")


async def search_index(request: Request) -> JSONResponse:
    """Everything the Ctrl+K search box can jump to."""
    items = []
    with connect() as conn:
        for r in conn.execute("SELECT sku_id, sku_name, category FROM skus ORDER BY sku_id"):
            items.append({"kind": "product", "id": r["sku_id"], "title": r["sku_name"], "sub": f"{r['sku_id']} · {r['category']}",
                          "tab": "stock", "link": r["sku_id"]})
        for r in conn.execute("""SELECT s.shipment_id, k.sku_name, p.name, p.origin_city, h.city, s.status
                                 FROM shipments s JOIN skus k USING (sku_id) JOIN suppliers p USING (supplier_id)
                                 JOIN hubs h ON h.hub_name = s.destination_hub
                                 WHERE s.status = 'IN_TRANSIT' OR s.actual_arrival >= ? ORDER BY s.shipment_id""",
                              ((config.today() - timedelta(days=14)).isoformat(),)):
            items.append({"kind": "shipment", "id": r[0], "title": f"{r[0]} · {r[1].split(' (')[0]}",
                          "sub": f"{r[2]} · {r[3]} → {r[4]}", "tab": "shipments", "link": r[0]})
        for r in conn.execute("SELECT supplier_id, name, origin_city FROM suppliers ORDER BY supplier_id"):
            items.append({"kind": "supplier", "id": r[0], "title": r[1], "sub": f"{r[0]} · {r[2]}", "tab": "suppliers", "link": r[0]})
        for r in conn.execute("""SELECT b.batch_id, k.sku_name, b.sku_id, b.bin_id, w.hub_name, b.expiry_date
                                 FROM inventory_batches b JOIN skus k USING (sku_id) JOIN warehouse_bins w USING (bin_id)
                                 WHERE b.quantity_on_hand > 0 ORDER BY b.batch_id"""):
            items.append({"kind": "batch", "id": r[0], "title": f"{r[0]} · {r[1].split(' (')[0]}",
                          "sub": f"{r[4]} · {r[3]} · exp {r[5]}", "tab": "stock", "link": r[2]})
        for r in conn.execute("SELECT order_id, customer, hub_name FROM sales_orders WHERE status = 'PENDING' ORDER BY order_id"):
            items.append({"kind": "order", "id": r[0], "title": f"{r[0]} · {r[1]}", "sub": r[2], "tab": "warehouse", "link": None})
    for d in list_drafts(details=True):
        items.append({"kind": "po", "id": d["po_number"], "title": f"{d['quantity']} × {d['sku_name'].split(' (')[0]}",
                      "sub": f"{d['po_number']} · {d['supplier_name']} · {d['status'].replace('_', ' ').lower()}",
                      "tab": "orders", "link": d["po_number"]})
    for g in current_rules()["groups"]:
        for r in g["rules"]:
            items.append({"kind": "rule", "id": r["key"], "title": r["label"], "sub": "", "tab": "settings", "link": r["key"]})
    return JSONResponse({"items": items})


async def whatif(request: Request) -> JSONResponse:
    try:
        mult = float(request.query_params.get("mult", "1"))
    except ValueError:
        return _err(OmniChainError("mult must be a number."))
    only = request.query_params.get("sku") or None
    rows = []
    try:
        with connect() as conn:
            skus = [r[0] for r in conn.execute("SELECT sku_id FROM skus ORDER BY sku_id")]
            for sku_id in skus:
                m = mult if (only is None or only == sku_id) else 1.0
                base = forecast_stockout_and_expiry(conn, sku_id)
                scen = forecast_stockout_and_expiry(conn, sku_id, demand_multiplier=m)
                rows.append({
                    "sku_id": sku_id, "sku_name": base["sku_name"], "multiplier": m,
                    "base": _scenario_row(base), "scenario": _scenario_row(scen),
                })
    except OmniChainError as exc:
        return _err(exc)
    total_base = sum(r["base"]["order_value"] for r in rows)
    total_scen = sum(r["scenario"]["order_value"] for r in rows)
    return JSONResponse({"multiplier": mult, "sku": only, "rows": rows,
                         "totals": {"base_order_value": total_base, "scenario_order_value": total_scen,
                                    "extra_order_value": total_scen - total_base,
                                    "lost_sales_units": round(sum(r["scenario"]["lost_units"] for r in rows)),
                                    "at_risk": sum(r["scenario"]["urgency"] != "OK" for r in rows)}})


def _scenario_row(f: dict) -> dict:
    r, p = f["replenishment"], f["projection"]
    return {"days_until_stockout": p["days_until_stockout"], "stockout_date": p["stockout_date"],
            "urgency": r["urgency"], "order_qty": r["suggested_order_qty"],
            "order_value": r["suggested_order_value_inr"], "waste_units": round(p["total_projected_waste_units"]),
            "lost_units": round(p["lost_sales_units_if_no_reorder"]), "avg_daily": f["demand_forecast"]["avg_daily_next_7d"],
            "supplier": r["recommended_supplier"]["name"]}


async def routes(request: Request) -> JSONResponse:
    today = config.today()
    with connect() as conn:
        hubs = [dict(r) for r in conn.execute("SELECT * FROM hubs")]
        sups = [dict(r) for r in conn.execute("SELECT * FROM suppliers")]
        since = (today - timedelta(days=3)).isoformat()
        out = []
        for (sid,) in conn.execute(
                "SELECT shipment_id FROM shipments WHERE status = 'IN_TRANSIT' OR actual_arrival >= ? ORDER BY shipment_id",
                (since,)):
            row = shipment_row(conn, sid)
            t = timing_status(row)
            cold = cold_chain_status(conn, row)
            start = datetime.fromisoformat(row["dispatched_on"]).date()
            end = datetime.fromisoformat(row["actual_arrival"] or row["expected_arrival"]).date()
            if t["state"] == "DELIVERED":
                progress = 1.0
            else:
                total = max((end - start).days, 1)
                progress = min(max((today - start).days / total, 0.05), 0.85)
            out.append({"shipment_id": sid, "sku_name": row["sku_name"], "supplier_name": row["supplier_name"],
                        "from": {"city": row["origin_city"], "lat": row["o_lat"], "lon": row["o_lon"]},
                        "to": {"hub": row["destination_hub"], "city": row["dest_city"], "lat": row["d_lat"], "lon": row["d_lon"]},
                        "status": t["state"], "late_days": t.get("overdue_days") or t.get("delay_days") or 0,
                        "progress": round(progress, 2), "cold_verdict": cold["verdict"], "peak_c": cold.get("peak_c"),
                        "expected_arrival": row["expected_arrival"], "qty": row["qty_ordered"]})
    return JSONResponse({"hubs": hubs, "suppliers": sups, "shipments": out})


async def routes_weather(request: Request) -> JSONResponse:
    with connect() as conn:
        rows = [shipment_row(conn, sid) for (sid,) in conn.execute(
            "SELECT shipment_id FROM shipments WHERE status = 'IN_TRANSIT' ORDER BY shipment_id")]
    results = await asyncio.gather(*(route_weather((r["origin_city"], r["o_lat"], r["o_lon"]),
                                                   (r["dest_city"], r["d_lat"], r["d_lon"])) for r in rows))
    return JSONResponse({r["shipment_id"]: w for r, w in zip(rows, results)})


async def activity(request: Request) -> JSONResponse:
    return JSONResponse({"events": read_events(int(request.query_params.get("limit", "300")))})


async def report(request: Request) -> JSONResponse:
    lang = _lang(request)
    today = config.today().isoformat()
    with connect() as conn:
        snap = control_tower_snapshot(conn)
        cards = humanize_alerts(conn, snap["alerts"], lang)
        names = _names(conn)
        clear = clearance_plan(conn)["totals"]
    drafts = list_drafts(details=True)
    clock_day = datetime.now().date().isoformat()   # the log and decisions carry wall-clock times
    events = [e for e in read_events(2000) if e["at"].startswith(clock_day)]
    metrics = None
    mf = config.models_dir() / METRICS_FILE
    if mf.exists():
        import json
        m = json.loads(mf.read_text())
        metrics = {"wape_model": m["overall"]["model"]["wape"], "wape_baseline": m["overall"]["moving_avg_28"]["wape"],
                   "improvement_pct": m["wape_improvement_vs_moving_avg_pct"]}
    return JSONResponse({
        "date": today, "summary": snap["summary"], "cards": cards, "names": names,
        "pending_pos": [d for d in drafts if d["status"] == PENDING],
        "decided_today": [d for d in drafts if d["status"] != PENDING and (d.get("decided_at") or "").startswith(clock_day)],
        "ai_actions_today": sum(e["kind"] == "ai_tool" for e in events),
        "people_decisions_today": sum(e["kind"] in ("po_approved", "po_rejected", "po_undone", "settings_changed")
                                      for e in events),
        "clearance": clear,
        "handled_today": [dict(v, key=k) for k, v in tasks.active().items() if v["on"] == today and v["kind"] != "done"],
        "model": metrics,
    })


async def pulse(request: Request) -> JSONResponse:
    """Cheap fingerprint of everything that can change, polled by the page every few seconds."""
    drafts = list_drafts()
    db = config.db_path()
    rules = config.settings_path()
    handled = config.home_dir() / "data" / "handled.json"
    raw = (f"{[(d['po_number'], d['status']) for d in drafts]}|{count_events()}|"
           f"{db.stat().st_mtime_ns if db.exists() else 0}|{rules.stat().st_mtime_ns if rules.exists() else 0}|"
           f"{handled.stat().st_mtime_ns if handled.exists() else 0}")
    pending = [d for d in drafts if d["status"] == PENDING]
    from omnichain.cache import memo, state_key
    lang = _lang(request)

    def crit_cards():
        with connect() as conn:
            snap = control_tower_snapshot(conn)
            crit = [a for a in snap["alerts"] if a["severity"] == "CRITICAL"]
            return humanize_alerts(conn, crit, lang) if crit else []
    done = tasks.active()
    critical = [{"key": f"{c['type']}:{c['ref']}", "title": c["title"], "text": c["text"], "link": c["link"]}
                for c in memo("crit_cards", (lang,) + state_key(), crit_cards) if f"{c['type']}:{c['ref']}" not in done]
    return JSONResponse({"fingerprint": hashlib.md5(raw.encode()).hexdigest(), "pending_pos": len(pending), "critical": critical,
                         "newest_pending": pending[0]["po_number"] if pending else None,
                         "all_pos": [d["po_number"] for d in drafts],
                         "requested_by": {d["po_number"]: d.get("requested_by") for d in list_drafts(PENDING, details=True)}})


def _asset_version() -> str:
    """Changes when any page file changes, so browsers can cache files for a year safely."""
    h = hashlib.md5()
    for f in sorted(STATIC.glob("*.*")):
        h.update(f.name.encode()); h.update(str(f.stat().st_mtime_ns).encode())
    return h.hexdigest()[:10]


async def index(request: Request) -> HTMLResponse:
    v = _asset_version()
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for name in ("styles.css", "i18n.js", "app.js"):
        html = html.replace(f"/static/{name}", f"/static/{name}?v={v}")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


class CachedStatic(StaticFiles):
    """Versioned files (?v=...) and fonts are cached by the browser for a year; the rest is revalidated."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        query = scope.get("query_string", b"")
        if resp.status_code == 200:
            immutable = b"v=" in query or path.startswith("fonts/")
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable" if immutable else "no-cache"
        return resp


# ---------------------------------------------------------------------------
# Timing and errors: every request is timed (shown on System health), and any
# unexpected error is written to data/errors.log instead of failing silently.
# ---------------------------------------------------------------------------
TIMINGS: dict[str, list[float]] = {}
STARTED = time.time()
log = logging.getLogger("omnichain.dashboard")


class TimingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            return await self.app(scope, receive, send)
        t0 = time.perf_counter()

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                ms = (time.perf_counter() - t0) * 1000
                message.setdefault("headers", []).append((b"server-timing", f"app;dur={ms:.1f}".encode()))
                key = "/" + "/".join(p for p in scope["path"].split("/")[1:3])
                bucket = TIMINGS.setdefault(key, [])
                bucket.append(ms)
                del bucket[:-200]
            await send(message)

        await self.app(scope, receive, send_wrapper)


class AuthMiddleware:
    """When sign-in is on (someone made the first account), every /api/ call needs a valid session
    cookie, and changes are checked against the person's role (services/users.py RULES)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        from omnichain.services import users
        scope.setdefault("state", {})["user"] = None
        path, method = scope["path"], scope["method"]
        if method == "POST" and config.public_demo() and path.startswith(DEMO_BLOCKED):
            return await JSONResponse({"error": DEMO_BLOCKED_MSG, "demo": True}, 403)(scope, receive, send)
        if path.startswith("/api/") and not path.startswith("/api/v1/") and users.enabled():  # /api/v1: API keys
            user = users.read_token(Request(scope).cookies.get(COOKIE))
            scope["state"]["user"] = user
            if not path.startswith("/api/auth/"):
                if user is None:
                    return await JSONResponse({"error": "Please sign in.", "auth": "required"}, 401)(scope, receive, send)
                if not users.allowed(user["role"], method, path):
                    need = users.ROLE_LABELS[users.required_role(method, path)]
                    return await JSONResponse({"error": f"Your role ({user['role_label']}) can't do this. "
                                                        f"Ask someone with the {need} role or above.", "auth": "role"},
                                              403)(scope, receive, send)
        await self.app(scope, receive, send)


COOKIE = "oc_session"

# Turned off on the hosted public demo: anything that sends messages, locks visitors out,
# replaces the demo data for everyone or needs a lot of CPU.
DEMO_BLOCKED = ("/api/auth/setup", "/api/auth/password", "/api/users", "/api/import/apply", "/api/model/retrain",
                "/api/backup", "/api/email", "/api/whatsapp")
DEMO_BLOCKED_MSG = ("This is turned off in the public demo. Download the project from GitHub to try it on your own "
                    "computer.")


def _session_response(data: dict, token: str | None) -> JSONResponse:
    from omnichain.services.users import SESSION_HOURS
    r = JSONResponse(data)
    if token:
        r.set_cookie(COOKIE, token, max_age=SESSION_HOURS * 3600, httponly=True, samesite="lax", path="/")
    else:
        r.delete_cookie(COOKIE, path="/")
    return r


async def auth_me(request: Request) -> JSONResponse:
    from omnichain.services import users
    return JSONResponse({"enabled": users.enabled(), "user": request.state.user, "public_demo": config.public_demo(),
                         "roles": [{"role": r, "label": users.ROLE_LABELS[r]} for r in users.ROLES]})


async def auth_login(request: Request) -> JSONResponse:
    from omnichain.services import users
    try:
        b = await request.json()
        u = users.authenticate(str(b.get("username", "")), str(b.get("password", "")))
    except (OmniChainError, ValueError) as exc:
        return _err(exc if isinstance(exc, OmniChainError) else OmniChainError("Invalid request."), 401)
    log_event(u["name"], "signed_in", f"{u['name']} signed in", u["username"])
    return _session_response({"user": u}, users.make_token(u["username"]))


async def auth_logout(request: Request) -> JSONResponse:
    return _session_response({"ok": True}, None)


async def auth_setup(request: Request) -> JSONResponse:
    """Make the first admin account (only while there are no accounts) and sign in."""
    from omnichain.services import users
    try:
        if users.enabled():
            raise OmniChainError("Sign-in is already set up. Ask an admin to add you.")
        b = await request.json()
        u = users.add_user(str(b.get("username", "")), str(b.get("name", "")), "admin", str(b.get("password", "")),
                           str(b.get("name", "")))
    except (OmniChainError, ValueError) as exc:
        return _err(exc if isinstance(exc, OmniChainError) else OmniChainError("Invalid request."))
    return _session_response({"user": u}, users.make_token(u["username"]))


async def auth_password(request: Request) -> JSONResponse:
    from omnichain.services import users
    user = request.state.user
    try:
        if not user:
            raise OmniChainError("Sign in first.")
        b = await request.json()
        users.change_own_password(user["username"], str(b.get("old", "")), str(b.get("new", "")))
    except (OmniChainError, ValueError) as exc:
        return _err(exc if isinstance(exc, OmniChainError) else OmniChainError("Invalid request."))
    return JSONResponse({"ok": True})


async def users_list(request: Request) -> JSONResponse:
    from omnichain.services import users
    if users.enabled() and _role(request) != "admin":
        return _err(OmniChainError("Only an admin can see the list of people."), 403)
    return JSONResponse({"users": users.list_users(), "enabled": users.enabled(),
                         "roles": [{"role": r, "label": users.ROLE_LABELS[r]} for r in users.ROLES]})


async def users_add(request: Request) -> JSONResponse:
    from omnichain.services import users
    try:
        b = await _body(request)
        if not users.enabled():
            raise OmniChainError("Set up sign-in first by making your own admin account.")
        return JSONResponse(users.add_user(str(b.get("username", "")), str(b.get("name", "")), str(b.get("role", "")),
                                           str(b.get("password", "")), str(b.get("by", ""))))
    except OmniChainError as exc:
        return _err(exc)


async def users_update(request: Request) -> JSONResponse:
    from omnichain.services import users
    try:
        b = await _body(request)
        return JSONResponse(users.update_user(request.path_params["username"], str(b.get("by", "")), role=b.get("role"),
                                              active=b.get("active"), password=b.get("password") or None))
    except OmniChainError as exc:
        return _err(exc)


async def model_info(request: Request) -> JSONResponse:
    from omnichain.forecasting.auto import status
    f = config.models_dir() / METRICS_FILE
    m = json.loads(f.read_text()) if f.exists() else {}
    return JSONResponse({"status": status(), "tournament": m.get("tournament"), "interval": m.get("interval"),
                         "description": m.get("model_description"), "trained_through": m.get("trained_through"),
                         "train_seconds": m.get("train_seconds"), "improvement_pct": m.get("wape_improvement_vs_moving_avg_pct"),
                         "overall": m.get("overall")})


async def model_retrain(request: Request) -> JSONResponse:
    from omnichain.forecasting.auto import retrain
    b = await _body(request)
    by = str(b.get("by", "")).strip() or "Someone"
    started = retrain(by, "asked on the dashboard", quick=bool(b.get("quick")))
    return JSONResponse({"started": started})


async def set_buffer(request: Request) -> JSONResponse:
    try:
        b = await _body(request)
        by = str(b.get("by", "")).strip()
        if not by:
            raise OmniChainError("Please enter your name: every change is recorded.")
        units = b.get("units")
        if isinstance(units, bool) or not isinstance(units, int) or not 0 <= units <= 100000:
            raise OmniChainError("The buffer must be a whole number from 0 to 100,000.")
        sku_id = request.path_params["sku_id"]
        with connect() as conn:
            row = conn.execute("SELECT sku_name, safety_stock FROM skus WHERE sku_id = ?", (sku_id,)).fetchone()
            if row is None:
                raise OmniChainError(f"Product {sku_id} not found.")
            conn.execute("UPDATE skus SET safety_stock = ? WHERE sku_id = ?", (units, sku_id))
            conn.commit()
        log_event(by, "buffer_changed", f"Buffer for {row['sku_name']}: {row['safety_stock']} -> {units} units", sku_id)
        return JSONResponse({"sku_id": sku_id, "from": row["safety_stock"], "to": units})
    except OmniChainError as exc:
        return _err(exc)


async def management(request: Request) -> JSONResponse:
    from omnichain.services.management import management_view
    with connect() as conn:
        return JSONResponse(management_view(conn))


async def import_info(request: Request) -> JSONResponse:
    from omnichain.services.importer import data_summary
    with connect() as conn:
        return JSONResponse(data_summary(conn))


async def import_template(request: Request):
    from starlette.responses import Response

    from omnichain.services.importer import export_csv, template_csv
    kind = request.path_params["kind"]
    try:
        if request.path_params["what"] == "template":
            text, name = template_csv(kind), f"omnichain-{kind}-template.csv"
        else:
            with connect() as conn:
                text, name = export_csv(conn, kind), f"omnichain-{kind}-{config.today().isoformat()}.csv"
    except OmniChainError as exc:
        return _err(exc, 404)
    return Response("\ufeff" + text, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


async def import_preview(request: Request) -> JSONResponse:
    from omnichain.services.importer import decode_upload, parse
    try:
        kind, name, data = decode_upload(await _body(request))
        with connect() as conn:
            p = parse(conn, kind, name, data)
        p.pop("_good", None)
        return JSONResponse(p)
    except OmniChainError as exc:
        return _err(exc)


async def import_apply(request: Request) -> JSONResponse:
    from omnichain.forecasting.auto import retrain
    from omnichain.services.importer import apply, decode_upload
    try:
        b = await _body(request)
        kind, name, data = decode_upload(b)
        with connect() as conn:
            out = apply(conn, kind, name, data, str(b.get("by", "")))
        if kind in ("sales", "products"):
            out["retraining"] = retrain(str(b.get("by", "")) or "System", "new data imported")
        return JSONResponse(out)
    except OmniChainError as exc:
        return _err(exc)


def errors_file() -> Path:
    return config.home_dir() / "data" / "errors.log"


async def on_error(request: Request, exc: Exception) -> JSONResponse:
    try:
        f = errors_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as fh:
            fh.write(f"--- {datetime.now().isoformat(timespec='seconds')} {request.method} {request.url.path}\n")
            fh.write("".join(traceback.format_exception(exc)) + "\n")
    except OSError:
        pass
    return JSONResponse({"error": "Something went wrong on the server. The details were saved in data/errors.log."},
                        status_code=500)


def warm_up() -> None:
    """Compute the heavy answers once at start-up, so the first visitor doesn't wait."""
    try:
        with connect() as conn:
            from omnichain.forecasting.predict import forecast_all
            forecast_all(conn)
            control_tower_snapshot(conn)
            clearance_plan(conn)
            for (sku_id,) in conn.execute("SELECT sku_id FROM skus"):
                forecast_stockout_and_expiry(conn, sku_id)
            from omnichain.services.management import management_view
            management_view(conn)
    except Exception:  # warm-up must never stop the dashboard from starting
        log.exception("warm-up failed")


def _log_error(where: str) -> None:
    try:
        f = errors_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as fh:
            fh.write(f"--- {datetime.now().isoformat(timespec='seconds')} {where}\n{traceback.format_exc()}\n")
    except OSError:
        pass


def background_jobs(stop: threading.Event) -> None:
    """Once a minute: today's backup (if missing) and email alerts. Errors go to data/errors.log."""
    from omnichain.backup import ensure_daily_backup
    from omnichain.forecasting.accuracy import snapshot_forecasts
    from omnichain.forecasting.auto import maybe_retrain
    from omnichain.services.notify import check_and_send
    from omnichain.services.whatsapp import check_and_send as whatsapp_check

    def snapshot():
        with connect() as conn:
            snapshot_forecasts(conn)
    while not stop.is_set():
        for job in (ensure_daily_backup, snapshot, maybe_retrain, check_and_send, whatsapp_check):
            try:
                job()
            except Exception:
                _log_error(f"background job {job.__name__}")
        stop.wait(60)


@asynccontextmanager
async def lifespan(app):
    """Start-up work runs in the background so the page opens immediately."""
    threading.Thread(target=warm_up, daemon=True).start()
    stop = threading.Event()
    threading.Thread(target=background_jobs, args=(stop,), daemon=True).start()
    yield
    stop.set()


from omnichain.dashboard.ops_api import ROUTES as OPS_ROUTES  # noqa: E402


def create_app() -> Starlette:
    return Starlette(middleware=[Middleware(GZipMiddleware, minimum_size=800), Middleware(TimingMiddleware),
                                 Middleware(AuthMiddleware)],
                     exception_handlers={Exception: on_error},
                     lifespan=lifespan,
                     routes=[
        Route("/", index),
        Route("/api/overview", overview),
        Route("/api/shipments", shipments),
        Route("/api/shipments/{shipment_id}", shipment_detail),
        Route("/api/inventory", inventory),
        Route("/api/inventory/{sku_id}", inventory_detail),
        Route("/api/warehouse", warehouse),
        Route("/api/suppliers", suppliers),
        Route("/api/whatif", whatif),
        Route("/api/routes", routes),
        Route("/api/routes/weather", routes_weather),
        Route("/api/activity", activity),
        Route("/api/report", report),
        Route("/api/pulse", pulse),
        Route("/api/purchase-orders", purchase_orders),
        Route("/api/purchase-orders/{po_number}/decision", po_decision, methods=["POST"]),
        Route("/api/purchase-orders/{po_number}/undo", po_undo, methods=["POST"]),
        Route("/api/clearance", clearance),
        Route("/api/settings", settings_get),
        Route("/api/settings", settings_save, methods=["POST"]),
        Route("/api/settings/reset", settings_reset, methods=["POST"]),
        Route("/api/search-index", search_index),
        Route("/api/purchase-orders", po_create, methods=["POST"]),
        Route("/api/suppliers-for/{sku_id}", supplier_options),
        Route("/api/shipments/{shipment_id}/receive", receive_shipment, methods=["POST"]),
        Route("/api/receive/{shipment_id}", receive_info),
        Route("/api/scan", scan),
        Route("/api/bins", bins),
        Route("/api/lan", lan_info),
        Route("/api/warehouse/picked", warehouse_picked, methods=["POST"]),
        Route("/api/handled", handled_mark, methods=["POST"]),
        Route("/api/handled/undo", handled_undo, methods=["POST"]),
        Route("/api/health", health),
        Route("/api/auth/me", auth_me),
        Route("/api/auth/login", auth_login, methods=["POST"]),
        Route("/api/auth/logout", auth_logout, methods=["POST"]),
        Route("/api/auth/setup", auth_setup, methods=["POST"]),
        Route("/api/auth/password", auth_password, methods=["POST"]),
        Route("/api/users", users_list),
        Route("/api/users", users_add, methods=["POST"]),
        Route("/api/users/{username}", users_update, methods=["POST"]),
        Route("/api/model", model_info),
        Route("/api/import", import_info),
        Route("/api/management", management),
        Route("/api/import/{what:str}/{kind:str}", import_template),
        Route("/api/import/preview", import_preview, methods=["POST"]),
        Route("/api/import/apply", import_apply, methods=["POST"]),
        Route("/api/model/retrain", model_retrain, methods=["POST"]),
        Route("/api/sku/{sku_id}/buffer", set_buffer, methods=["POST"]),
        Route("/api/promise", promise_check),
        Route("/api/accuracy", accuracy),
        Route("/api/suppliers/{supplier_id}/review", supplier_review_api),
        Route("/api/promise", promise_save, methods=["POST"]),
        Route("/api/backup", backup_now, methods=["POST"]),
        Route("/api/email", email_get),
        Route("/api/email", email_save, methods=["POST"]),
        Route("/api/email/test", email_test, methods=["POST"]),
        Route("/email-preview", email_preview),
        Route("/api/whatsapp", wa_get),
        Route("/api/whatsapp", wa_save, methods=["POST"]),
        Route("/api/whatsapp/test", wa_test, methods=["POST"]),
        *OPS_ROUTES,
        Mount("/static", CachedStatic(directory=STATIC), name="static"),
    ])


app = create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Open the OmniChain dashboard in your browser.")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--host", default=None, help="Address to listen on, e.g. 0.0.0.0 on a server (default: this computer only)")
    parser.add_argument("--lan", action="store_true",
                        help="Also accept phones and other computers on the same Wi-Fi (for receiving trucks on a phone)")
    args = parser.parse_args()
    if not database_exists():
        from omnichain.seed import seed_data
        print("No database yet: generating demo data...")
        seed_data()
    from omnichain.db import init_db
    init_db()   # adds any tables a newer version needs; existing data is untouched
    url = f"http://127.0.0.1:{args.port}"
    print(f"OmniChain dashboard running at {url}  (press Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    LAN.update(on=args.lan, port=args.port)
    if args.lan:
        ip = _lan_ip()
        print(f"Phones on the same Wi-Fi can open: http://{ip or '<this computer IP>'}:{args.port}/#receive")
        print("Anyone on this network can open the dashboard while --lan is on. There is no sign-in yet.")
    uvicorn.run(app, host=args.host or ("0.0.0.0" if args.lan else "127.0.0.1"), port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
