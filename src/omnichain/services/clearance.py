"""Near-expiry clearance: what to do with stock that will expire before it sells.

Checked hub by hub, because a batch in Nagpur cannot be sold to a customer of
the Gurugram hub unless someone moves it. For each hub:

  1. demand = network forecast x that hub's share of demand
  2. FEFO day by day over the hub's own batches -> units of each batch that
     will still be on the shelf on its expiry date ("at risk")

For every batch with stock at risk, three ways out are priced, in rupees of
extra revenue compared with doing nothing:

  * Move it   to the other hub, if it arrives with shelf life left and that
              hub can sell at least MIN_TRANSFER_UNITS of it (simulated there too, net of any of that hub's
              own stock it would push out)
  * Discount  only this batch; each 1% off lifts its sales by the price
              elasticity (a setting). Units that would have sold at full
              price anyway are also sold at the discount, so a discount is
              only suggested when it still makes money overall
  * Donate    food that is still left (never medicines): no revenue, but
              nothing goes to landfill

Medicines are never discounted or donated: the option for them is a transfer,
or a return/credit request to the supplier.
Selling price = supplier cost x (1 + gross margin), a setting on the dashboard.
"""

from __future__ import annotations

import copy
import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.forecasting.predict import forecast_demand
from omnichain.services import OmniChainError
from omnichain.services.inventory import SIM_DAYS, Lot, _simulate, _state_key
from omnichain.services.transfers import _shares

DISCOUNT_STEPS = (10, 20, 30, 40, 50, 60, 70)
MIN_UNITS_AT_RISK = 1


def _hub_lots(conn: sqlite3.Connection, sku_id: str, hub: str, today: date) -> list[Lot]:
    return [Lot(b["batch_id"], b["bin_id"], b["quantity_on_hand"], date.fromisoformat(b["expiry_date"]), today, "on_hand")
            for b in conn.execute(
                """SELECT b.batch_id, b.bin_id, b.quantity_on_hand, b.expiry_date
                   FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                   WHERE b.sku_id = ? AND w.hub_name = ? AND b.quantity_on_hand > 0 AND b.expiry_date >= ?
                   ORDER BY b.expiry_date""", (sku_id, hub, today.isoformat()))]


def _run(lots: list[Lot], demand: list[float], today: date) -> dict[str, Lot]:
    fresh = copy.deepcopy(lots)
    _simulate(fresh, demand, today)
    return {l.lot_id: l for l in fresh}


def _discount_option(lots, lot, demand, today, at_risk, price, max_pct, elasticity) -> dict | None:
    """Best discount on this one batch, or None if no discount makes money."""
    days_left = (lot.expiry - today).days + 1
    base = _run(lots, demand, today)[lot.lot_id]
    best = None
    for pct in DISCOUNT_STEPS:
        if pct > max_pct:
            break
        lift = 1 + elasticity * pct / 100
        # Extra buyers come only while the discounted batch is on the shelf
        boosted = [u * lift if i < days_left else u for i, u in enumerate(demand)]
        sim = _run(lots, boosted, today)[lot.lot_id]
        cleared = base.wasted - sim.wasted
        if cleared < 1:
            continue
        sold_discounted = min(sim.sold, lot.qty)
        gain = sold_discounted * price * (1 - pct / 100) - base.sold * price
        if gain > 0 and (best is None or gain > best["extra_revenue_inr"]):
            best = {"type": "DISCOUNT", "discount_pct": pct, "units_cleared": round(cleared),
                    "units_still_left": round(sim.wasted), "extra_revenue_inr": round(gain),
                    "sales_lift_pct": round((lift - 1) * 100)}
        if sim.wasted < 1:
            break  # a bigger discount would only give money away
    return best


def _transfer_option(conn, sku_id, lot, from_hub, hubs, network, shares, today, at_risk, price) -> dict | None:
    trip = config.HUB_TRANSFER_DAYS
    arrives = today + timedelta(days=trip)
    if (lot.expiry - arrives).days < 1:
        return None
    best = None
    for hub, city in hubs.items():
        if hub == from_hub:
            continue
        demand = [u * shares[hub] for u in network]
        lots = _hub_lots(conn, sku_id, hub, today)
        before = _run(lots, demand, today)
        moved = Lot(f"{lot.lot_id}*", f"from {from_hub}", at_risk, lot.expiry, arrives, "transfer")
        after = _run(lots + [moved], demand, today)
        own_extra_waste = sum(after[l.lot_id].wasted - before[l.lot_id].wasted for l in lots)
        net = after[moved.lot_id].sold - max(own_extra_waste, 0)
        if net >= config.MIN_TRANSFER_UNITS and (best is None or net > best["units_cleared"]):
            best = {"type": "TRANSFER", "to_hub": hub, "to_city": city, "units_moved": round(at_risk),
                    "units_cleared": round(net), "units_still_left": round(at_risk - net),
                    "arrives": arrives.isoformat(), "extra_revenue_inr": round(net * price)}
    return best


def _plan_sku(conn: sqlite3.Connection, sku: sqlite3.Row, today: date) -> dict:
    """Cached per product: a change to another product's stock doesn't redo this one."""
    from omnichain.cache import memo, sku_state_key
    return memo("clearance_sku", sku_state_key(conn, sku["sku_id"]), lambda: _plan_sku_now(conn, sku, today),
                copy_result=False)


def _plan_sku_now(conn: sqlite3.Connection, sku: sqlite3.Row, today: date) -> dict:
    sku_id = sku["sku_id"]
    hubs = {r[0]: r[1] for r in conn.execute("SELECT hub_name, city FROM hubs ORDER BY hub_name")}
    shares = _shares(conn, sku_id, list(hubs))
    fc = forecast_demand(conn, sku_id, start=today)
    network = [fc.units_on(today + timedelta(days=i)) for i in range(SIM_DAYS)]
    cost = conn.execute("SELECT MIN(unit_cost_inr) FROM supplier_catalogue WHERE sku_id = ?", (sku_id,)).fetchone()[0] or 0
    price = cost * (1 + config.GROSS_MARGIN_PCT / 100)
    medicine = sku["category"] == "pharma"
    max_pct, elasticity = config.CLEARANCE_MAX_DISCOUNT_PCT, config.CLEARANCE_PRICE_ELASTICITY

    batches, expired = [], []
    for hub, city in hubs.items():
        for b in conn.execute(
                """SELECT b.batch_id, b.bin_id, b.quantity_on_hand, b.expiry_date FROM inventory_batches b
                   JOIN warehouse_bins w USING (bin_id) WHERE b.sku_id = ? AND w.hub_name = ?
                   AND b.quantity_on_hand > 0 AND b.expiry_date < ?""", (sku_id, hub, today.isoformat())):
            expired.append({"batch_id": b["batch_id"], "hub": hub, "city": city, "bin_id": b["bin_id"],
                            "qty": b["quantity_on_hand"], "expired_on": b["expiry_date"],
                            "write_off_value_inr": round(b["quantity_on_hand"] * cost)})
        demand = [u * shares[hub] for u in network]
        lots = _hub_lots(conn, sku_id, hub, today)
        sim = _run(lots, demand, today)
        for lot in lots:
            at_risk = sim[lot.lot_id].wasted
            if at_risk < MIN_UNITS_AT_RISK:
                continue
            options = []
            tr = _transfer_option(conn, sku_id, lot, hub, hubs, network, shares, today, at_risk, price)
            if tr:
                options.append(tr)
            if not medicine:
                dc = _discount_option(lots, lot, demand, today, at_risk, price, max_pct, elasticity)
                if dc:
                    options.append(dc)
            best = max(options, key=lambda o: (o["extra_revenue_inr"], o["units_cleared"])) if options else None
            left = best["units_still_left"] if best else round(at_risk)
            if medicine:
                rest = {"type": "SUPPLIER_RETURN", "units": left} if left >= 1 else None
            else:
                rest = {"type": "DONATE", "units": left} if left >= 1 else None
            if best is None and rest is not None:
                best, rest = rest | {"units_cleared": rest["units"], "units_still_left": 0, "extra_revenue_inr": 0}, None
            batches.append({
                "batch_id": lot.lot_id, "hub": hub, "city": city, "bin_id": lot.location, "qty": int(lot.qty),
                "expiry_date": lot.expiry.isoformat(), "days_left": (lot.expiry - today).days,
                "will_sell": round(sim[lot.lot_id].sold), "units_at_risk": round(at_risk),
                "value_at_risk_inr": round(at_risk * cost),
                "recommended": best, "then": rest, "options": options,
            })
    batches.sort(key=lambda b: (b["days_left"], -b["value_at_risk_inr"]))
    return {"sku_id": sku_id, "sku_name": sku["sku_name"], "category": sku["category"], "is_medicine": medicine,
            "unit_cost_inr": round(cost, 2), "selling_price_inr": round(price, 2),
            "batches_at_risk": batches, "expired_on_shelf": expired}


def clearance_plan(conn: sqlite3.Connection, sku_id: str | None = None) -> dict:
    """Every batch that will expire before it sells, with the best way to save it."""
    from omnichain.cache import memo
    return memo("clearance", (sku_id,) + _state_key(), lambda: _clearance_plan(conn, sku_id))


def _clearance_plan(conn: sqlite3.Connection, sku_id: str | None) -> dict:
    today = config.today()
    if sku_id:
        rows = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (sku_id,)).fetchall()
        if not rows:
            ids = [r[0] for r in conn.execute("SELECT sku_id FROM skus ORDER BY 1")]
            raise OmniChainError(f"SKU '{sku_id}' not found. Known SKUs: {', '.join(ids)}")
    else:
        rows = conn.execute("SELECT * FROM skus ORDER BY sku_id").fetchall()
    products = [_plan_sku(conn, r, today) for r in rows]
    batches = [b for p in products for b in p["batches_at_risk"]]
    expired = [e for p in products for e in p["expired_on_shelf"]]
    out = {
        "as_of": today.isoformat(),
        "method": ("Hub-by-hub FEFO over the forecast. Each option is valued as extra revenue versus doing nothing. "
                   f"Selling price = cost + {config.GROSS_MARGIN_PCT}% margin; discounts up to "
                   f"{config.CLEARANCE_MAX_DISCOUNT_PCT}%; 1% off lifts that batch's sales by "
                   f"{config.CLEARANCE_PRICE_ELASTICITY}%. Medicines are never discounted or donated."),
        "totals": {
            "batches_at_risk": len(batches),
            "units_at_risk": sum(b["units_at_risk"] for b in batches),
            "value_at_risk_inr": sum(b["value_at_risk_inr"] for b in batches),
            "recoverable_inr": sum(b["recommended"]["extra_revenue_inr"] for b in batches if b["recommended"]),
            "units_saved": sum(b["recommended"]["units_cleared"] for b in batches
                               if b["recommended"] and b["recommended"]["type"] in ("TRANSFER", "DISCOUNT")),
            "units_to_donate": sum((b["recommended"]["units"] if b["recommended"]["type"] == "DONATE" else 0)
                                   + (b["then"]["units"] if b["then"] and b["then"]["type"] == "DONATE" else 0)
                                   for b in batches if b["recommended"]),
            "expired_units_on_shelf": sum(e["qty"] for e in expired),
        },
        "products": [p for p in products if p["batches_at_risk"] or p["expired_on_shelf"]],
    }
    return out
