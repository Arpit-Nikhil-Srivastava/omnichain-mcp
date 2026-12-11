"""Weekly purchase plan: what to order this week for ALL products, within a budget.

For every product the stock projection already knows the suggested order
(order-up-to logic, best supplier, MOQ, shelf-life cap). The plan collects
them, leaves out products that already have an order waiting for approval,
and ranks them by how much they matter:

    1. CRITICAL (runs out before any truck can arrive), then HIGH urgency
    2. product class A before B before C (ABC-XYZ)
    3. fewer days until stockout first

Lines are accepted in that order until WEEKLY_BUDGET_INR is used. A line that
doesn't fit whole is cut to the supplier's minimum order if that fits;
otherwise it is deferred to next week (with the reason shown). Lines are
grouped by supplier, with the date a truck usually arrives (learned delivery
times, not just the promise). One click turns the plan into purchase-order
drafts, which still need the usual approval.
"""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.common import who

URGENCY_RANK = {"CRITICAL": 0, "HIGH": 1, "OK": 2}


def weekly_plan(conn: sqlite3.Connection, budget_inr: float | None = None) -> dict:
    from omnichain.cache import memo, state_key
    budget = float(budget_inr) if budget_inr else float(config.rule("WEEKLY_BUDGET_INR"))
    return memo("weekly_plan", (budget,) + state_key(), lambda: _weekly_plan(conn, budget))


def _weekly_plan(conn: sqlite3.Connection, budget: float) -> dict:
    from omnichain.services.classes import class_of
    from omnichain.services.inventory import forecast_stockout_and_expiry
    from omnichain.services.leadtimes import for_line
    from omnichain.services.procurement import PENDING, list_drafts
    today = config.today()
    pending_skus = {d["sku_id"] for d in list_drafts(PENDING)}
    candidates, skipped = [], []
    for (sku_id,) in conn.execute("SELECT sku_id FROM skus ORDER BY sku_id"):
        f = forecast_stockout_and_expiry(conn, sku_id, copy=False)
        r = f["replenishment"]
        if not r["reorder_needed"] or r["suggested_order_qty"] <= 0:
            continue
        sup = r["recommended_supplier"]
        if sku_id in pending_skus:
            skipped.append({"sku_id": sku_id, "sku_name": f["sku_name"], "why": "an order is already waiting for approval"})
            continue
        c = class_of(conn, sku_id) or {}
        lt = for_line(conn, sup["supplier_id"], sku_id)
        usual = round(lt["average_days"]) if lt else sup["lead_time_days"]
        candidates.append({
            "sku_id": sku_id, "sku_name": f["sku_name"], "supplier_id": sup["supplier_id"], "supplier_name": sup["name"],
            "qty": int(r["suggested_order_qty"]), "moq": int(sup["moq_units"]), "unit_cost_inr": sup["unit_cost_inr"],
            "value_inr": round(r["suggested_order_qty"] * sup["unit_cost_inr"]),
            "full_value_inr": round(r["suggested_order_qty"] * sup["unit_cost_inr"]), "urgency": r["urgency"],
            "cls": c.get("cls"), "abc": c.get("abc") or "C",
            "days_to_stockout": f["projection"]["days_until_stockout"],
            "promised_days": sup["lead_time_days"], "usual_days": usual,
            "arrives_usually": (today + timedelta(days=usual)).isoformat(),
            "left_at_arrival": round(r["projected_stock_at_arrival"]),
            "why": (f"runs out {('in ' + str(f['projection']['days_until_stockout']) + ' days') if f['projection']['days_until_stockout'] is not None else 'later'}; "
                    f"{r['projected_stock_at_arrival']:.0f} units left when a truck arrives"),
        })
    candidates.sort(key=lambda c: (URGENCY_RANK.get(c["urgency"], 3), c["abc"],
                                   c["days_to_stockout"] if c["days_to_stockout"] is not None else 999, -c["value_inr"]))
    left = budget
    accepted, deferred = [], []
    for c in candidates:
        if c["value_inr"] <= left:
            c["status"] = "planned"
        else:
            cut = c["moq"] * c["unit_cost_inr"]
            if c["moq"] < c["qty"] and cut <= left:
                c.update(status="cut to minimum order", original_qty=c["qty"], qty=c["moq"], value_inr=round(cut))
            else:
                c["status"] = "deferred"
                c["defer_reason"] = f"needs Rs {c['value_inr']:,.0f}; Rs {max(left, 0):,.0f} of the budget is left"
                c["budget_left_inr"] = round(max(left, 0))
                deferred.append(c)
                continue
        left -= c["value_inr"]
        accepted.append(c)
    groups: dict[str, dict] = {}
    for c in accepted:
        g = groups.setdefault(c["supplier_id"], {"supplier_id": c["supplier_id"], "supplier_name": c["supplier_name"],
                                                 "lines": [], "value_inr": 0, "arrives_usually": c["arrives_usually"]})
        g["lines"].append(c)
        g["value_inr"] += c["value_inr"]
        g["arrives_usually"] = max(g["arrives_usually"], c["arrives_usually"])
    critical_deferred = [d for d in deferred if d["urgency"] == "CRITICAL"]
    return {"week_of": today.isoformat(), "budget_inr": round(budget), "planned_inr": round(budget - left),
            "left_inr": round(left), "suppliers": sorted(groups.values(), key=lambda g: -g["value_inr"]),
            "lines": len(accepted), "deferred": deferred, "skipped": skipped,
            "needed_inr": round(sum(c["full_value_inr"] for c in candidates)),
            "critical_deferred": len(critical_deferred),
            "warning": (f"{len(critical_deferred)} product(s) that will run out before a truck can arrive did not fit the "
                        "budget. Raise the budget or approve them separately." if critical_deferred else None),
            "rule": ("Order of priority: urgency (CRITICAL, HIGH), then product class (A, B, C), then days until "
                     "stockout. Lines that don't fit are cut to the minimum order, or deferred.")}


def create_plan_drafts(conn: sqlite3.Connection, by: str, budget_inr: float | None = None,
                       supplier_id: str | None = None) -> dict:
    from omnichain.services.procurement import draft_purchase_order
    by = who(by)
    plan = _weekly_plan(conn, float(budget_inr) if budget_inr else float(config.rule("WEEKLY_BUDGET_INR")))
    made, failed = [], []
    for g in plan["suppliers"]:
        if supplier_id and g["supplier_id"] != supplier_id:
            continue
        for ln in g["lines"]:
            try:
                d = draft_purchase_order(conn, ln["supplier_id"], ln["sku_id"], int(ln["qty"]),
                                         f"Weekly purchase plan, week of {plan['week_of']}: {ln['why']}", requested_by=by)
                made.append(d["po"]["po_number"])
            except OmniChainError as exc:
                failed.append({"sku_id": ln["sku_id"], "error": str(exc)})
    if not made and not failed:
        raise OmniChainError("Nothing to order in this plan.")
    from omnichain.services.activity import log_event
    log_event(by, "plan_drafted", f"Created {len(made)} purchase-order draft(s) from the weekly plan "
              f"(Rs {plan['planned_inr']:,} of Rs {plan['budget_inr']:,})", ",".join(made[:10]))
    return {"drafts": made, "failed": failed}
