"""OmniChain Control Tower MCP server.

    omnichain-mcp                                    # stdio (Claude Desktop, Cursor, Inspector)
    omnichain-mcp --transport streamable-http        # http://127.0.0.1:8000/mcp

Read tools are annotated readOnlyHint=True. The single write tool only drafts a
PO file for a human to approve; nothing leaves the machine.
Never print to stdout here: in stdio mode stdout carries the protocol.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from omnichain import __version__, config
from omnichain.db import connect, database_exists
from omnichain.forecasting.predict import load_bundle
from omnichain.forecasting.train import METRICS_FILE
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.alerts import control_tower_snapshot
from omnichain.services.promise import promise_order
from omnichain.services.inventory import forecast_stockout_and_expiry as _forecast
from omnichain.services.picking import list_pending_orders as _pending
from omnichain.services.picking import plan_pick_route
from omnichain.services.procurement import draft_purchase_order as _draft
from omnichain.services.procurement import list_drafts
from omnichain.services.shipments import audit_shipment
from omnichain.services.suppliers import compare_suppliers, supplier_scorecard
from omnichain.services.transfers import suggest_transfers
from omnichain.services.clearance import clearance_plan
from omnichain.services.settings import rules_summary

AI = "AI assistant"

log = logging.getLogger("omnichain")

INSTRUCTIONS = """\
OmniChain Control Tower gives read access to an Indian food & pharma distributor's
suppliers, inbound shipments (with cold-chain logger data), warehouse stock and
pending orders, plus one guarded write action.

Suggested flow: start with get_control_tower_alerts, drill into shipments,
SKUs and suppliers it mentions, then act.
- IDs look like SUP-01, SHP-501, SKU-DAIRY-01, ORD-901. Use list_pending_orders to find order IDs;
  the catalogue resource lists suppliers and SKUs. Work only through these tools.
- draft_purchase_order only creates a DRAFT for human approval. Never tell the
  user a PO was placed or sent. Pick the supplier with compare_suppliers_for_sku
  and the quantity from forecast_stockout_and_expiry unless the user says otherwise.
- Shipments flagged QUARANTINE are excluded from available inbound stock.
- Before ordering more, check suggest_stock_transfers: the other hub may have spare stock.
- Approved POs already count as incoming stock; don't draft the same order again.
- For stock that will expire unsold, suggest_clearance_actions prices a transfer, a discount or a
  donation per batch. Medicines are never discounted or donated.
- Limits (approval levels, quarantine rules, discounts) are set by people on the dashboard;
  get_business_rules shows the current values. You cannot change them.
- Day-to-day: list_customer_orders (open orders and whether stock covers them), get_live_sales_today
  (bills from shop billing systems, products selling faster than forecast), get_weekly_purchase_plan
  (what to order this week within the budget), get_product_classes (ABC-XYZ: what matters most),
  find_unusual_sales (spikes and sales that stopped), get_supplier_delivery_times (promised vs real).
- Money is in Indian rupees (INR).
"""

READ = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
READ_WEB = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
WRITE_DRAFT = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)

mcp = MCPServer(
    name="omnichain-control-tower",
    title="OmniChain Control Tower",
    version=__version__,
    instructions=INSTRUCTIONS,
)


@contextmanager
def guarded(summary: str, ref: str | None = None, log_success: bool = True) -> Iterator[None]:
    """Turn expected business errors into MCP tool errors the model can read,
    and record every call in the activity log (data/activity.jsonl)."""
    try:
        yield
    except OmniChainError as exc:
        log_event(AI, "ai_tool", f"{summary}: refused. {exc}", ref, ok=False)
        raise ToolError(str(exc)) from exc
    if log_success:
        log_event(AI, "ai_tool", summary, ref)


# ---------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------
@mcp.resource("control-tower://alerts", name="alerts", title="Live control tower alerts",
              description="Ranked list of today's issues: cold-chain excursions, late shipments, stockouts, expiry.",
              mime_type="application/json")
def alerts_resource() -> str:
    with connect() as conn:
        return json.dumps(control_tower_snapshot(conn), indent=2)


@mcp.resource("control-tower://catalogue", name="catalogue", title="Master data",
              description="Hubs, suppliers, SKUs and which supplier sells which SKU (IDs, prices, MOQ, lead times).",
              mime_type="application/json")
def catalogue_resource() -> str:
    with connect() as conn:
        data = {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t}")]
                for t in ("hubs", "suppliers", "skus", "supplier_catalogue")}
        data["pending_orders"] = [dict(r) for r in conn.execute(
            "SELECT order_id, hub_name, customer FROM sales_orders WHERE status = 'PENDING'")]
    return json.dumps(data, indent=2)


# ---------------------------------------------------------------------------
# Read tools
# ---------------------------------------------------------------------------
@mcp.tool(annotations=READ)
def get_control_tower_alerts(include_forecast: bool = True) -> dict:
    """Today's ranked alerts across the network: cold-chain excursions, overdue shipments,
    SKUs below safety stock, projected stockouts and waste, near-expiry and expired batches.
    Same data as the control-tower://alerts resource. Set include_forecast=False for a faster check."""
    with connect() as conn, guarded("Checked the control tower alerts"):
        return control_tower_snapshot(conn, include_forecast=include_forecast)


@mcp.tool(annotations=READ)
def get_supplier_scorecard(supplier_id: str, days: int = 180) -> dict:
    """Supplier performance over the last `days` days: OTIF (on time AND in full), on-time %,
    in-full %, unit fill rate, cold-chain compliance, grade A/B/C, recent failures and open shipments,
    plus `monthly_trend`: the same rates month by month for the last 7 months (the current one partial) and whether the supplier is
    getting better, worse or staying steady (last 3 months vs the 3 before)."""
    with connect() as conn, guarded(f"Looked at the scorecard of supplier {supplier_id}", supplier_id):
        if not 7 <= days <= 730:
            raise OmniChainError("days must be between 7 and 730.")
        from omnichain.services.suppliers import supplier_trend
        return supplier_scorecard(conn, supplier_id, days) | {"monthly_trend": supplier_trend(conn, supplier_id)}


@mcp.tool(annotations=READ)
def compare_suppliers_for_sku(sku_id: str) -> dict:
    """Rank the approved suppliers for a SKU by reliability (OTIF, cold-chain record) and price.
    Use before drafting a purchase order."""
    with connect() as conn, guarded(f"Compared suppliers for {sku_id}", sku_id):
        return compare_suppliers(conn, sku_id)


@mcp.tool(annotations=READ_WEB)
async def audit_shipment_health(shipment_id: str, check_weather: bool = True) -> dict:
    """Audit one inbound shipment: lateness, quantity received, cold-chain logger analysis
    (minutes outside range, peak, verdict OK / INSPECT / QUARANTINE) and, if still in transit,
    live weather at origin, midpoint and destination from Open-Meteo. Returns recommended actions."""
    with connect() as conn, guarded(f"Audited shipment {shipment_id} (temperature log and route weather)", shipment_id):
        return await audit_shipment(conn, shipment_id, check_weather)


@mcp.tool(annotations=READ)
def forecast_stockout_and_expiry(sku_id: str, demand_multiplier: float = 1.0, include_inbound: bool = True) -> dict:
    """Project stock for a SKU day by day using the trained demand model and FEFO consumption:
    stockout date, units that will expire unsold (per batch), inbound shipments counted or excluded,
    and a replenishment suggestion (supplier, quantity, urgency). demand_multiplier scales demand
    for what-if scenarios, e.g. 1.5 for a promotion."""
    what_if = f" with demand x{demand_multiplier:g}" if demand_multiplier != 1 else ""
    with connect() as conn, guarded(f"Forecast stock and expiry for {sku_id}{what_if}", sku_id):
        return _forecast(conn, sku_id, demand_multiplier, include_inbound)


@mcp.tool(annotations=READ)
def list_pending_orders(hub: str | None = None) -> dict:
    """List pending sales orders (IDs, hub, customer, order lines). Optionally filter by hub:
    Central-Hub or North-Hub. Use this to get order IDs for optimize_batch_pick_route."""
    with connect() as conn, guarded("Listed pending orders" + (f" at {hub}" if hub else "")):
        return _pending(conn, hub)


@mcp.tool(annotations=READ)
def optimize_batch_pick_route(order_ids: list[str] | None = None, cold_items_last: bool = True) -> dict:
    """Plan one picking wave: allocate each order line to batches FEFO (splitting across batches if
    needed), group by hub, and return the shortest walking route in metres versus an S-shape route.
    Reports shortfalls. Leave order_ids empty to plan for ALL pending orders. cold_items_last keeps
    chilled picks to the end. Read-only: it does not reserve stock or change order status."""
    which = ", ".join(order_ids) if order_ids else "all pending orders"
    with connect() as conn, guarded(f"Planned a picking route for {which}"):
        return plan_pick_route(conn, order_ids, cold_items_last)


@mcp.tool(annotations=READ)
def suggest_stock_transfers(sku_id: str | None = None) -> dict:
    """Suggest moving stock between Central-Hub (Nagpur) and North-Hub (Gurugram) when one hub is
    about to run out and the other has spare. Shows each hub's stock, daily demand and days of cover,
    which batches to send (freshest first) and when they arrive. Leave sku_id empty to check all SKUs.
    Use this before ordering more when the network has stock in the wrong place."""
    with connect() as conn, guarded("Checked stock transfers between hubs" + (f" for {sku_id}" if sku_id else ""), sku_id):
        return suggest_transfers(conn, sku_id)


@mcp.tool(annotations=READ)
def suggest_clearance_actions(sku_id: str | None = None) -> dict:
    """Find batches that will expire before they sell (checked hub by hub with FEFO) and price the
    ways to save them: move to the other hub, discount that batch, donate food that is left, or ask
    the supplier to take back medicines. Each option shows units cleared and extra revenue in INR
    versus doing nothing; `recommended` is the best one. Also lists expired stock still on a shelf.
    Leave sku_id empty to check all SKUs. Read-only: nothing is changed or ordered."""
    with connect() as conn, guarded("Checked near-expiry stock for clearance" + (f" ({sku_id})" if sku_id else ""), sku_id):
        return clearance_plan(conn, sku_id)


@mcp.tool(annotations=READ)
def check_order_promise(sku_id: str, quantity: int, hub: str, need_by: str) -> dict:
    """Answer a customer's "can you deliver N units to <hub> by <date>?" (available-to-promise).
    hub is a hub name such as Central-Hub (Nagpur) or North-Hub (Gurugram) (bigger demo data has more hubs;
    see the catalogue resource); need_by is a date like 2026-12-18 within 45 days.
    Counts good stock at that hub plus clean trucks arriving before the date, minus open customer orders,
    the hub's forecast regular sales until then and its buffer. If short, tries a transfer of spare stock
    from the other hub, then a new order from the best supplier if its lead time fits. Returns status
    (YES, YES_WITH_TRANSFER, YES_IF_ORDERED_TODAY, PARTIAL, NO), the plan, the earliest date the full
    quantity is possible and a plain-language explanation. Read-only: nothing is reserved; a person saves
    the promise on the dashboard."""
    with connect() as conn, guarded(f"Checked if {quantity} x {sku_id} can reach {hub} by {need_by}", sku_id):
        return promise_order(conn, sku_id, quantity, hub, need_by)


@mcp.tool(annotations=READ)
def get_business_rules() -> dict:
    """Current business rules set by people on the dashboard's Settings page: purchase-order
    limits and approval levels, cold-chain quarantine thresholds, transfer and clearance rules,
    weather warning levels. Read-only: the AI cannot change them."""
    with guarded("Read the business rules"):
        return rules_summary()


@mcp.tool(annotations=READ)
def list_purchase_order_drafts(status: str | None = None) -> dict:
    """List PO drafts and their approval status. status: PENDING_APPROVAL, APPROVED or REJECTED (optional)."""
    with guarded("Listed purchase order drafts"):
        if status not in (None, "PENDING_APPROVAL", "APPROVED", "REJECTED"):
            raise OmniChainError("status must be PENDING_APPROVAL, APPROVED or REJECTED.")
        drafts = list_drafts(status)
        return {"count": len(drafts), "drafts": drafts}


@mcp.tool(annotations=READ)
def get_forecast_model_info() -> dict:
    """How the demand forecast is produced and how accurate it was in backtesting
    (WAPE vs a 28-day moving average and a seasonal-naive baseline), plus week-level error per
    product over the last 12 weeks with a trust level (high/medium/low). Use the trust level to
    say how much safety margin an order needs."""
    bundle = load_bundle()
    metrics_file = config.models_dir() / METRICS_FILE
    if bundle is None or not metrics_file.exists():
        return {"trained": False, "fallback": "28-day moving average",
                "how_to_train": "Run `omnichain-train` in the project folder."}
    m = json.loads(metrics_file.read_text())
    tour = m.get("tournament") or {}
    return {
        "trained": True,
        "model": m.get("model_description") or "Gradient-boosted trees (Poisson loss), one global model for all SKUs",
        "how_chosen": ("A tournament of gradient-boosted trees (several settings), random forest, extra trees and Poisson "
                       "regression, plus averages of the best; chosen on earlier weeks, judged on later weeks."),
        "leaderboard": [{k: r[k] for k in ("label", "validation_wape", "test_wape")} for r in tour.get("leaderboard", [])],
        "training_mode": (tour.get("scale") or {}).get("mode", "full"),
        "forecast_range_coverage_pct": (m.get("interval") or {}).get("coverage_pct"),
        "features": bundle["feature_columns"],
        "trained_through": bundle["trained_through"],
        "horizon_days": bundle["horizon_days"],
        "backtest": {k: m[k] for k in ("folds", "overall", "per_sku_wape", "wape_improvement_vs_moving_avg_pct")},
        "weekly_accuracy": _weekly_accuracy(),
    }


def _weekly_accuracy() -> dict | None:
    from omnichain.forecasting.accuracy import backtest_weeks
    b = backtest_weeks()
    if not b or b.get("needs_retrain"):
        return None
    return {"model_weekly_error_pct": b["model_err_pct"], "moving_avg_weekly_error_pct": b["avg_err_pct"],
            "per_sku": {s: {k: v[k] for k in ("model_err_pct", "recent_err_pct", "trust", "bias_pct")} for s, v in b["per_sku"].items()},
            "trust_rule": "high: weekly error under 15%; medium: 15-30%; low: over 30%"}


# ---------------------------------------------------------------------------
# Day-to-day operations (read-only)
# ---------------------------------------------------------------------------
@mcp.tool(annotations=READ)
def list_customer_orders(status: str | None = None, hub: str | None = None) -> dict:
    """Customer orders of the last 30 days: customer, hub, needed-by date, lines, value, whether they are
    late, and for open orders which products the hub can't cover from stock right now (short_now).
    status: PENDING (to pick), PICKED or SHIPPED (optional). Read-only."""
    from omnichain.services.custorders import list_orders
    with connect() as conn, guarded("Listed customer orders"):
        if status not in (None, "PENDING", "PICKED", "SHIPPED"):
            raise OmniChainError("status must be PENDING, PICKED or SHIPPED.")
        d = list_orders(conn, status, hub)
        d["orders"] = d["orders"][:50]
        return d


@mcp.tool(annotations=READ)
def get_live_sales_today() -> dict:
    """Today's sales as they happen (bills sent by shop billing systems): bills, units, value, per hub,
    per product versus the forecast for the hours passed, and products selling much faster than
    forecast (worth checking stock or ordering today). Read-only."""
    from omnichain.services.pos import live_today
    with connect() as conn, guarded("Read today's live sales"):
        d = live_today(conn)
        d["products"] = d["products"][:40]
        return d


@mcp.tool(annotations=READ)
def get_weekly_purchase_plan(budget_inr: float | None = None) -> dict:
    """What to order this week for all products within a budget (default: the weekly budget on
    Settings), grouped by supplier, most urgent and most valuable (class A) first. Shows planned,
    cut-to-minimum and deferred lines and when trucks usually arrive (learned delivery times).
    Read-only: to order, draft purchase orders with draft_purchase_order (people approve them)."""
    from omnichain.services.weekly_plan import weekly_plan
    with connect() as conn, guarded("Read the weekly purchase plan"):
        return weekly_plan(conn, budget_inr)


@mcp.tool(annotations=READ)
def get_product_classes(class_filter: str | None = None) -> dict:
    """ABC-XYZ classes. A/B/C: share of value moved in 26 weeks (A = first 80%). X/Y/Z: how steady
    weekly sales are (X steady, Z erratic). Each product gets advice and its in-stock target.
    class_filter like "A", "AZ" or "C" narrows the product list. Read-only."""
    from omnichain.services.classes import product_classes
    with connect() as conn, guarded("Read product classes"):
        d = product_classes(conn)
        f = (class_filter or "").upper().strip()
        rows = [p for p in d["products"] if not f or p["cls"].startswith(f) or p["cls"] == f]
        d["products"] = rows[:80]
        d["products_shown"], d["products_total"] = len(d["products"]), len(rows)
        return d


@mcp.tool(annotations=READ)
def find_unusual_sales() -> dict:
    """Days in the last two weeks where a product sold far more than normal (spike: bulk order,
    local event or typing mistake) or stopped selling (empty shelf, delisting or a broken billing
    feed), with a likely reason and current stock. Read-only; people can mark a spike as a one-off
    on the dashboard so the forecast ignores it."""
    from omnichain.services.anomalies import unusual_sales
    with connect() as conn, guarded("Looked for unusual sales"):
        return unusual_sales(conn)


@mcp.tool(annotations=READ)
def get_supplier_delivery_times(supplier_id: str | None = None) -> dict:
    """Promised versus real delivery times per supplier (last 180 days): average days, 9-in-10 days
    (p90), spread and share of late deliveries; with supplier_id also per product. Use it to judge
    whether a supplier's lead time can be trusted for an urgent order. Read-only."""
    from omnichain.services.leadtimes import delivery_times
    with connect() as conn, guarded("Read supplier delivery times", supplier_id):
        d = delivery_times(conn)
        if supplier_id:
            d["suppliers"] = [s for s in d["suppliers"] if s["supplier_id"] == supplier_id]
            if not d["suppliers"]:
                raise OmniChainError(f"No deliveries from '{supplier_id}' in the last {d['window_days']} days.")
            d["lines"] = {k: v for k, v in d["lines"].items() if k.startswith(supplier_id + "|")}
        else:
            d.pop("lines")
        return d


# ---------------------------------------------------------------------------
# Guarded write tool
# ---------------------------------------------------------------------------
@mcp.tool(annotations=WRITE_DRAFT)
def draft_purchase_order(supplier_id: str, sku_id: str, quantity: int, reason: str) -> dict:
    """Create a purchase order DRAFT (JSON file) for human approval. Does not send anything to the
    supplier. Refused if the supplier is not approved for the SKU, quantity is below MOQ or above the
    unit limit, value is above the AI's value limit, the reason is missing, or a pending draft (or an
    approved order still due) exists for the same supplier and SKU. Drafts above the director limit
    need director approval. Current limits: get_business_rules (defaults 10,000 units, Rs 25 lakh,
    director above Rs 1 lakh)."""
    with connect() as conn, guarded(f"Tried to draft a PO for {quantity} x {sku_id} from {supplier_id}", sku_id,
                                    log_success=False):
        return _draft(conn, supplier_id, sku_id, quantity, reason)


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------
@mcp.prompt(name="daily_briefing", title="Daily control tower briefing")
def daily_briefing(hub: str = "all hubs") -> str:
    """A ready-made instruction for the morning operations review."""
    return (
        f"Run the morning control tower review for {hub}.\n"
        "1. Call get_control_tower_alerts and summarise the CRITICAL and HIGH items.\n"
        "2. Audit every shipment with a cold-chain or overdue alert.\n"
        "3. For each SKU with a projected stockout, run forecast_stockout_and_expiry and compare_suppliers_for_sku.\n"
        "4. Check suggest_stock_transfers and suggest_clearance_actions for stock in the wrong place or about to expire.\n"
        "5. Plan the pick route for all pending orders.\n"
        "6. Draft purchase orders only where urgency is CRITICAL or HIGH, with a clear reason.\n"
        "End with a short table: issue, impact, action taken, decision needed from a human."
    )


# ---------------------------------------------------------------------------
def ensure_data() -> None:
    if not database_exists():
        from omnichain.seed import seed_data
        log.warning("No database at %s; generating demo data.", config.db_path())
        seed_data()
    from omnichain.db import init_db
    init_db()   # adds any tables a newer version needs


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the OmniChain Control Tower MCP server.")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    ensure_data()
    if load_bundle() is None:
        log.warning("Demand model not trained; forecasts use a 28-day moving average. Run `omnichain-train`.")
    if args.transport == "stdio":
        mcp.run()
    else:
        mcp.run(transport="streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
