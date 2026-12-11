"""Stock transfers between hubs.

Demand is forecast for the whole network, then split per hub by the share each
hub has actually sold over the last 8 weeks (forecasting/hubs.py; the
hub_demand_share plan table is the fallback). For every SKU and hub:

    cover (days) = usable stock in that hub (+ clean inbound arriving within the
                   transfer time) / that hub's daily demand

A hub below TRANSFER_TRIGGER_COVER_DAYS asks for stock. Another hub can give
only what it holds above DONOR_KEEP_COVER_DAYS of its own demand, so a transfer
never just moves the shortage. Batches with the most shelf life left are sent
(the donor keeps its oldest stock and sells it first, FEFO).
"""

from __future__ import annotations

import math
import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.forecasting.predict import forecast_demand
from omnichain.services import OmniChainError
from omnichain.services.shipments import VERDICT_QUARANTINE, cold_chain_status, shipment_row


def _shares(conn: sqlite3.Connection, sku_id: str, hubs: list[str]) -> dict[str, float]:
    from omnichain.forecasting.hubs import hub_shares
    return hub_shares(conn, sku_id, hubs)[0]


def hub_position(conn: sqlite3.Connection, sku_id: str) -> dict:
    """Cached per product (see cache.sku_state_key). Callers only read it."""
    from omnichain.cache import memo, sku_state_key
    return memo("hub_position", sku_state_key(conn, sku_id), lambda: _hub_position(conn, sku_id), copy_result=False)


def _hub_position(conn: sqlite3.Connection, sku_id: str) -> dict:
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (sku_id,)).fetchone()
    if sku is None:
        raise OmniChainError(f"SKU '{sku_id}' not found.")
    today = config.today()
    hubs = {r[0]: r[1] for r in conn.execute("SELECT hub_name, city FROM hubs ORDER BY hub_name")}
    fc = forecast_demand(conn, sku_id, start=today)
    network_daily = sum(u for _, u in fc.daily[:7]) / 7
    from omnichain.forecasting.hubs import _plan, hub_shares
    shares, share_source = hub_shares(conn, sku_id, list(hubs))
    plan = _plan(conn, sku_id, list(hubs))
    horizon = (today + timedelta(days=config.HUB_TRANSFER_DAYS)).isoformat()

    out = {}
    for hub, city in hubs.items():
        batches = [dict(r) for r in conn.execute(
            """SELECT b.batch_id, b.bin_id, b.quantity_on_hand AS qty, b.expiry_date
               FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
               WHERE b.sku_id = ? AND w.hub_name = ? AND b.expiry_date >= ? AND b.quantity_on_hand > 0
               ORDER BY b.expiry_date""", (sku_id, hub, today.isoformat()))]
        on_hand = sum(b["qty"] for b in batches)
        inbound = 0
        for (sid,) in conn.execute(
            "SELECT shipment_id FROM shipments WHERE sku_id = ? AND destination_hub = ? AND status = 'IN_TRANSIT' "
            "AND expected_arrival <= ?", (sku_id, hub, horizon)):
            row = shipment_row(conn, sid)
            if cold_chain_status(conn, row)["verdict"] != VERDICT_QUARANTINE:
                inbound += row["qty_ordered"]
        from omnichain.services.transfer_runs import arriving_lots
        inbound += sum(q for _, to, q, arr, _e in arriving_lots(conn, sku_id) if to == hub and arr.isoformat() <= horizon)
        daily = network_daily * shares[hub]
        cover = (on_hand + inbound) / daily if daily > 0 else math.inf
        out[hub] = {"hub": hub, "city": city, "on_hand": on_hand, "inbound_soon": inbound,
                    "demand_share": round(shares[hub], 2), "plan_share": round(plan[hub], 2),
                    "share_source": share_source, "daily_demand": round(daily, 1),
                    "cover_days": None if math.isinf(cover) else round(cover, 1), "_batches": batches,
                    "_daily": daily, "_cover": cover}
    return {"sku": sku, "hubs": out}


def _pick_batches(batches: list[dict], qty: int, today: date) -> list[dict]:
    """Send the freshest stock that will still have shelf life after the trip."""
    min_expiry = today + timedelta(days=config.HUB_TRANSFER_DAYS + 3)
    picks, left = [], qty
    for b in sorted(batches, key=lambda b: b["expiry_date"], reverse=True):
        if left <= 0:
            break
        if date.fromisoformat(b["expiry_date"]) < min_expiry:
            continue
        take = min(b["qty"], left)
        picks.append({"batch_id": b["batch_id"], "bin_id": b["bin_id"], "qty": take, "expiry_date": b["expiry_date"]})
        left -= take
    return picks


def suggest_transfers(conn: sqlite3.Connection, sku_id: str | None = None) -> dict:
    from omnichain.cache import memo, state_key
    return memo("transfers", (sku_id,) + state_key(), lambda: _suggest_transfers(conn, sku_id))


def _suggest_transfers(conn: sqlite3.Connection, sku_id: str | None = None) -> dict:
    today = config.today()
    sku_ids = [sku_id] if sku_id else [r[0] for r in conn.execute("SELECT sku_id FROM skus ORDER BY sku_id")]
    suggestions, positions = [], []
    for sid in sku_ids:
        pos = hub_position(conn, sid)
        sku, hubs = pos["sku"], pos["hubs"]
        positions.append({"sku_id": sid, "sku_name": sku["sku_name"],
                          "hubs": [{k: v for k, v in h.items() if not k.startswith("_")} for h in hubs.values()]})
        for to_hub, rcv in hubs.items():
            if rcv["_daily"] <= 0 or rcv["_cover"] >= config.TRANSFER_TRIGGER_COVER_DAYS:
                continue
            need = config.TRANSFER_TARGET_COVER_DAYS * rcv["_daily"] - (rcv["on_hand"] + rcv["inbound_soon"])
            best = None
            for from_hub, don in hubs.items():
                if from_hub == to_hub:
                    continue
                spare = don["on_hand"] - config.DONOR_KEEP_COVER_DAYS * don["_daily"]
                qty = int(min(need, spare))
                if qty < config.MIN_TRANSFER_UNITS:
                    continue
                batches = _pick_batches(don["_batches"], qty, today)
                qty = sum(b["qty"] for b in batches)
                if qty >= config.MIN_TRANSFER_UNITS and (best is None or qty > best[1]):
                    best = (from_hub, qty, batches)
            if best is None:
                continue
            from_hub, qty, batches = best
            arrives = today + timedelta(days=config.HUB_TRANSFER_DAYS)
            new_cover = (rcv["on_hand"] + rcv["inbound_soon"] + qty) / rcv["_daily"]
            suggestions.append({
                "sku_id": sid, "sku_name": sku["sku_name"],
                "from_hub": from_hub, "from_city": hubs[from_hub]["city"],
                "to_hub": to_hub, "to_city": rcv["city"],
                "qty": qty, "batches": batches,
                "arrives": arrives.isoformat(),
                "receiver_cover_days_now": round(rcv["_cover"], 1),
                "receiver_cover_days_after": round(new_cover, 1),
                "donor_cover_days_after": round((hubs[from_hub]["on_hand"] - qty) / hubs[from_hub]["_daily"], 1)
                if hubs[from_hub]["_daily"] > 0 else None,
                "urgency": "HIGH" if rcv["_cover"] < 1 else "MEDIUM",
                "needs_refrigerated_truck": sku["storage"] == "COLD",
            })
    suggestions.sort(key=lambda s: (s["urgency"] != "HIGH", s["receiver_cover_days_now"]))
    return {
        "as_of": today.isoformat(),
        "rule": (f"Suggest when a hub has under {config.TRANSFER_TRIGGER_COVER_DAYS} days of cover; top it up to "
                 f"{config.TRANSFER_TARGET_COVER_DAYS} days; the sending hub keeps at least "
                 f"{config.DONOR_KEEP_COVER_DAYS} days for itself; trip takes {config.HUB_TRANSFER_DAYS} days."),
        "suggestions": suggestions,
        "hub_positions": positions,
    }
