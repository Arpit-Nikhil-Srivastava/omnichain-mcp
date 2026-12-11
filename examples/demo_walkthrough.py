"""Run the interview demo flow through the real MCP protocol, without Claude Desktop.

    python examples/demo_walkthrough.py            # uses live weather if online
    python examples/demo_walkthrough.py --offline  # no network calls

It starts the server as a subprocess over stdio (exactly how Claude Desktop
does), then calls the tools in the order an AI assistant would.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

from mcp import Client, StdioServerParameters


def show(title: str, data) -> None:
    print(f"\n=== {title} ===")
    print(json.dumps(data, indent=2, ensure_ascii=False)[:1800])


async def main(offline: bool) -> None:
    env = dict(os.environ)
    if offline:
        env["OMNICHAIN_OFFLINE"] = "1"
    params = StdioServerParameters(command=sys.executable, args=["-m", "omnichain.server"], env=env)

    async with Client(params) as c:
        async def call(name: str, args: dict | None = None):
            res = await c.call_tool(name, args or {})
            text = res.content[0].text
            return {"ERROR": text} if res.is_error else json.loads(text)

        tools = [t.name for t in (await c.list_tools()).tools]
        print(f"Connected. {len(tools)} tools: {', '.join(tools)}")

        alerts = await call("get_control_tower_alerts")
        show("1. Control tower alerts (summary)", {"summary": alerts["summary"],
                                                  "top": [f"{a['severity']} {a['type']} {a['ref']}: {a['detail']}" for a in alerts["alerts"][:6]]})

        audit = await call("audit_shipment_health", {"shipment_id": "SHP-501"})
        show("2. Audit SHP-501", {k: audit[k] for k in ("lane", "timing", "recommended_actions")}
             | {"cold_chain": {k: audit["cold_chain"].get(k) for k in ("verdict", "peak_c", "minutes_outside_range")},
                "route_risk": audit["route_weather"].get("route_risk", audit["route_weather"].get("reason"))})

        fc = await call("forecast_stockout_and_expiry", {"sku_id": "SKU-DAIRY-01"})
        show("3. Yogurt stock projection", {"forecast": fc["demand_forecast"], "projection": fc["projection"],
                                           "replenishment": fc["replenishment"]})

        route = await call("optimize_batch_pick_route", {"order_ids": ["ORD-901", "ORD-902", "ORD-903", "ORD-904"]})
        r = route["routes"][0]
        show("4. Pick route", {"stops": [f"{s['step']}. {s['bin_id']} ({s['zone']})" for s in r["route"]],
                               "distance_m": r["distance_m"], "s_shape_m": r["baseline_s_shape_m"],
                               "saving_pct": r["saving_vs_s_shape_pct"], "shortfalls": r["shortfalls"]})

        best = await call("compare_suppliers_for_sku", {"sku_id": "SKU-DAIRY-01"})
        bad = await call("draft_purchase_order", {"supplier_id": "SUP-03", "sku_id": "SKU-DAIRY-01",
                                                  "quantity": 200, "reason": "Replace quarantined SHP-501"})
        show("5a. Guardrail: wrong supplier", bad)
        po = await call("draft_purchase_order", {"supplier_id": best["recommended_supplier_id"], "sku_id": "SKU-DAIRY-01",
                                                 "quantity": 200, "reason": "Replace quarantined SHP-501"})
        show("5b. PO draft", po.get("ERROR") or {k: po[k] for k in ("message", "how_to_approve")})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--offline", action="store_true")
    asyncio.run(main(p.parse_args().offline))
