"""End-to-end through the MCP protocol with an in-process client."""

import json

from mcp import Client

from omnichain.server import mcp

READ_TOOLS = {
    "list_customer_orders", "get_live_sales_today", "get_weekly_purchase_plan", "get_product_classes",
    "find_unusual_sales", "get_supplier_delivery_times",
    "suggest_clearance_actions",
    "get_business_rules", "check_order_promise",
    "get_control_tower_alerts",
    "get_supplier_scorecard",
    "compare_suppliers_for_sku",
    "audit_shipment_health",
    "forecast_stockout_and_expiry",
    "optimize_batch_pick_route",
    "list_pending_orders",
    "suggest_stock_transfers",
    "list_purchase_order_drafts",
    "get_forecast_model_info",
}


async def test_tools_and_read_write_separation():
    async with Client(mcp) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert set(tools) == READ_TOOLS | {"draft_purchase_order"}
    for name in READ_TOOLS:
        assert tools[name].annotations.read_only_hint is True, name
    write = tools["draft_purchase_order"].annotations
    assert write.read_only_hint is False and write.destructive_hint is False


async def test_guardrail_error_reaches_the_model():
    async with Client(mcp) as c:
        res = await c.call_tool("draft_purchase_order", {"supplier_id": "SUP-03", "sku_id": "SKU-PHARMA-09",
                                                         "quantity": 50, "reason": "insulin restock needed"})
    assert res.is_error
    assert "not an approved supplier" in res.content[0].text


async def test_resources_and_prompt():
    async with Client(mcp) as c:
        uris = {str(r.uri) for r in (await c.list_resources()).resources}
        alerts = json.loads((await c.read_resource("control-tower://alerts")).contents[0].text)
        prompt = await c.get_prompt("daily_briefing", {"hub": "Central-Hub"})
    assert uris == {"control-tower://alerts", "control-tower://catalogue"}
    assert alerts["alerts"][0]["severity"] == "CRITICAL"
    assert "Central-Hub" in prompt.messages[0].content.text


async def test_demo_flow_end_to_end():
    async with Client(mcp) as c:
        alerts = json.loads((await c.call_tool("get_control_tower_alerts", {})).content[0].text)
        assert any(a["type"] == "COLD_CHAIN_EXCURSION" and a["ref"] == "SHP-501" for a in alerts["alerts"])
        audit = json.loads((await c.call_tool("audit_shipment_health", {"shipment_id": "SHP-501"})).content[0].text)
        assert audit["cold_chain"]["verdict"] == "QUARANTINE"
        best = json.loads((await c.call_tool("compare_suppliers_for_sku", {"sku_id": "SKU-DAIRY-01"})).content[0].text)
        po = await c.call_tool("draft_purchase_order", {"supplier_id": best["recommended_supplier_id"],
                                                        "sku_id": "SKU-DAIRY-01", "quantity": 200,
                                                        "reason": "Replace quarantined SHP-501"})
        assert not po.is_error
        drafts = json.loads((await c.call_tool("list_purchase_order_drafts", {})).content[0].text)
        assert drafts["count"] == 1


async def test_pick_route_without_ids_uses_all_pending_orders():
    async with Client(mcp) as c:
        pending = json.loads((await c.call_tool("list_pending_orders", {})).content[0].text)
        route = json.loads((await c.call_tool("optimize_batch_pick_route", {})).content[0].text)
    assert pending["count"] == 5
    assert sum(len(r["orders"]) for r in route["routes"]) == 5


async def test_tool_calls_are_logged_including_refusals():
    from omnichain.services.activity import read_events
    async with Client(mcp) as c:
        await c.call_tool("suggest_stock_transfers", {})
        await c.call_tool("draft_purchase_order", {"supplier_id": "SUP-03", "sku_id": "SKU-PHARMA-09",
                                                   "quantity": 50, "reason": "insulin restock needed"})
    ev = read_events()
    assert ev[0]["ok"] is False and "refused" in ev[0]["summary"]
    assert ev[1]["summary"].startswith("Checked stock transfers")
