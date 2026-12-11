"""Supplier performance: OTIF, fill rate, cold-chain compliance, comparison per SKU."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.shipments import (
    VERDICT_INSPECT,
    VERDICT_NA,
    VERDICT_QUARANTINE,
    cold_chain_status,
    shipment_row,
    timing_status,
)


def _pct(n: int, d: int) -> float | None:
    return round(n / d * 100, 1) if d else None


def _grade(otif: float | None) -> str:
    if otif is None:
        return "NO_DATA"
    return "A" if otif >= 95 else "B" if otif >= 85 else "C"


def supplier_scorecard(conn: sqlite3.Connection, supplier_id: str, days: int = 180) -> dict:
    """Cached until the data or the rules change (see omnichain.cache)."""
    from omnichain.cache import memo, state_key
    return memo("scorecard", (supplier_id, days) + state_key(), lambda: _supplier_scorecard(conn, supplier_id, days))


def _supplier_scorecard(conn: sqlite3.Connection, supplier_id: str, days: int = 180) -> dict:
    """OTIF over delivered shipments dispatched in the last `days` days.

    On time = arrived on or before the expected date.
    In full = received quantity >= ordered quantity.
    OTIF    = both. Cold-chain compliance is reported separately, plus a
    "perfect delivery" rate that also requires no quarantine-level excursion.
    """
    sup = conn.execute("SELECT * FROM suppliers WHERE supplier_id = ?", (supplier_id,)).fetchone()
    if sup is None:
        ids = [r[0] for r in conn.execute("SELECT supplier_id FROM suppliers ORDER BY 1")]
        raise OmniChainError(f"Supplier '{supplier_id}' not found. Known suppliers: {', '.join(ids)}")

    since = (config.today() - timedelta(days=days)).isoformat()
    ids = [r[0] for r in conn.execute(
        "SELECT shipment_id FROM shipments WHERE supplier_id = ? AND dispatched_on >= ? ORDER BY dispatched_on",
        (supplier_id, since),
    )]
    delivered = on_time = in_full = otif = perfect = 0
    cold_total = cold_ok = 0
    ordered = received = 0
    delays: list[int] = []
    failures: list[dict] = []
    open_shipments: list[dict] = []

    for sid in ids:
        row = shipment_row(conn, sid)
        timing = timing_status(row)
        cold = cold_chain_status(conn, row)
        v = cold["verdict"]
        if v != VERDICT_NA:
            cold_total += 1
            cold_ok += v not in (VERDICT_QUARANTINE, VERDICT_INSPECT)
        if timing["state"] == "IN_TRANSIT":
            open_shipments.append({"shipment_id": sid, "sku_id": row["sku_id"], "expected_arrival": row["expected_arrival"],
                                   "overdue_days": timing["overdue_days"], "cold_chain": v})
            continue
        delivered += 1
        ordered += row["qty_ordered"]
        received += row["qty_received"]
        on_time += timing["on_time"]
        in_full += timing["in_full"]
        hit = timing["on_time"] and timing["in_full"]
        otif += hit
        perfect += hit and v != VERDICT_QUARANTINE
        if timing["delay_days"]:
            delays.append(timing["delay_days"])
        reasons = []
        if not timing["on_time"]:
            reasons.append(f"late {timing['delay_days']}d")
        if not timing["in_full"]:
            reasons.append(f"short {row['qty_ordered'] - row['qty_received']} units")
        if v in (VERDICT_QUARANTINE, VERDICT_INSPECT):
            reasons.append(f"cold chain {v.lower()}")
        if reasons:
            failures.append({"shipment_id": sid, "sku_id": row["sku_id"], "arrived": row["actual_arrival"],
                             "issues": reasons})

    otif_pct = _pct(otif, delivered)
    catalogue = [dict(r) for r in conn.execute(
        """SELECT c.sku_id, s.sku_name, c.unit_cost_inr, c.moq_units, c.lead_time_days
           FROM supplier_catalogue c JOIN skus s USING (sku_id) WHERE c.supplier_id = ?""",
        (supplier_id,),
    )]
    return {
        "supplier": dict(sup),
        "window": f"shipments dispatched since {since} ({days} days)",
        "delivered_shipments": delivered,
        "otif_pct": otif_pct,
        "on_time_pct": _pct(on_time, delivered),
        "in_full_pct": _pct(in_full, delivered),
        "unit_fill_rate_pct": _pct(received, ordered),
        "cold_chain_compliance_pct": _pct(cold_ok, cold_total),
        "perfect_delivery_pct": _pct(perfect, delivered),
        "avg_delay_days_when_late": round(sum(delays) / len(delays), 1) if delays else 0.0,
        "grade": _grade(otif_pct),
        "grading": "A >= 95% OTIF, B >= 85%, C below",
        "recent_failures": failures[-8:],
        "failure_count": len(failures),
        "open_shipments": open_shipments,
        "catalogue": catalogue,
    }


def compare_suppliers(conn: sqlite3.Connection, sku_id: str) -> dict:
    """Rank the suppliers allowed to sell a SKU. Score weighs reliability over price."""
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (sku_id,)).fetchone()
    if sku is None:
        raise OmniChainError(f"SKU '{sku_id}' not found.")
    lines = conn.execute("SELECT * FROM supplier_catalogue WHERE sku_id = ?", (sku_id,)).fetchall()
    if not lines:
        raise OmniChainError(f"No supplier is set up to sell {sku_id}.")

    cheapest = min(r["unit_cost_inr"] for r in lines)
    options = []
    for line in lines:
        card = supplier_scorecard(conn, line["supplier_id"])
        otif = card["otif_pct"] if card["otif_pct"] is not None else 50.0
        cold = card["cold_chain_compliance_pct"]
        reliability = otif if (sku["storage"] != "COLD" or cold is None) else 0.6 * otif + 0.4 * cold
        price_index = cheapest / line["unit_cost_inr"] * 100          # 100 = cheapest
        score = round(0.7 * reliability + 0.3 * price_index, 1)
        options.append({
            "supplier_id": line["supplier_id"],
            "name": card["supplier"]["name"],
            "unit_cost_inr": line["unit_cost_inr"],
            "moq_units": line["moq_units"],
            "lead_time_days": line["lead_time_days"],
            "otif_pct": card["otif_pct"],
            "cold_chain_compliance_pct": cold,
            "grade": card["grade"],
            "score": score,
        })
    options.sort(key=lambda o: o["score"], reverse=True)
    return {
        "sku_id": sku_id,
        "sku_name": sku["sku_name"],
        "scoring": "70% reliability (OTIF, blended 60/40 with cold-chain compliance for cold SKUs) + 30% price",
        "recommended_supplier_id": options[0]["supplier_id"],
        "options": options,
    }


# ---------------------------------------------------------------------------
# Month-by-month trend and the monthly supplier review
# ---------------------------------------------------------------------------
TREND_POINTS = 5   # OTIF points of change that count as better or worse


def _months_back(today, n: int) -> list[str]:
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


def _month_stats(conn: sqlite3.Connection, supplier_id: str) -> dict[str, dict]:
    """Delivered shipments grouped by the month they arrived."""
    by: dict[str, dict] = {}
    for (sid,) in conn.execute("SELECT shipment_id FROM shipments WHERE supplier_id = ? AND status = 'DELIVERED'", (supplier_id,)):
        row = shipment_row(conn, sid)
        timing = timing_status(row)
        v = cold_chain_status(conn, row)["verdict"]
        m = (row["actual_arrival"] or row["expected_arrival"])[:7]
        s = by.setdefault(m, {"delivered": 0, "on_time": 0, "in_full": 0, "otif": 0, "cold_total": 0, "cold_ok": 0, "issues": []})
        s["delivered"] += 1
        s["on_time"] += timing["on_time"]
        s["in_full"] += timing["in_full"]
        s["otif"] += timing["on_time"] and timing["in_full"]
        if v != VERDICT_NA:
            s["cold_total"] += 1
            s["cold_ok"] += v not in (VERDICT_QUARANTINE, VERDICT_INSPECT)
        reasons = []
        if not timing["on_time"]:
            reasons.append(f"late {timing['delay_days']}d")
        if not timing["in_full"]:
            reasons.append(f"short {row['qty_ordered'] - row['qty_received']} units")
        if v in (VERDICT_QUARANTINE, VERDICT_INSPECT):
            reasons.append(f"cold chain {v.lower()}")
        if reasons:
            s["issues"].append({"shipment_id": sid, "sku_id": row["sku_id"], "arrived": row["actual_arrival"], "issues": reasons})
    return by


def supplier_trend(conn: sqlite3.Connection, supplier_id: str, months: int = 7) -> dict:
    """OTIF, on-time, in-full and kept-cold rates for each of the last `months` months (the current
    one marked partial), and whether the supplier is getting better or worse: the last 3 complete
    months vs the 3 before."""
    from omnichain.cache import memo, state_key
    return memo("trend", (supplier_id, months) + state_key(), lambda: _supplier_trend(conn, supplier_id, months))


def _supplier_trend(conn: sqlite3.Connection, supplier_id: str, months: int) -> dict:
    if conn.execute("SELECT 1 FROM suppliers WHERE supplier_id = ?", (supplier_id,)).fetchone() is None:
        raise OmniChainError(f"Supplier '{supplier_id}' not found.")
    stats = _month_stats(conn, supplier_id)
    series = []
    for m in _months_back(config.today(), months):
        s = stats.get(m)
        series.append({"month": m, "delivered": s["delivered"] if s else 0,
                       "otif_pct": _pct(s["otif"], s["delivered"]) if s else None,
                       "on_time_pct": _pct(s["on_time"], s["delivered"]) if s else None,
                       "in_full_pct": _pct(s["in_full"], s["delivered"]) if s else None,
                       "cold_chain_pct": _pct(s["cold_ok"], s["cold_total"]) if s else None})

    def pooled(ms):
        d = sum(stats[m]["delivered"] for m in ms if m in stats)
        return _pct(sum(stats[m]["otif"] for m in ms if m in stats), d), d
    series[-1]["partial"] = True        # the current month isn't over yet
    full = _months_back(config.today(), 7)[:-1]  # the last 6 complete months
    recent, rn = pooled(full[-3:])
    before, bn = pooled(full[:3])
    if recent is None or before is None or rn < 3 or bn < 3:
        direction, change = "not_enough_data", None
    else:
        change = round(recent - before, 1)
        direction = "better" if change >= TREND_POINTS else "worse" if change <= -TREND_POINTS else "steady"
    return {"supplier_id": supplier_id, "months": series, "last_3_months_otif_pct": recent, "previous_3_months_otif_pct": before,
            "change_points": change, "direction": direction,
            "rule": f"better/worse = OTIF of the last 3 complete months vs the 3 before changed by {TREND_POINTS}+ points (3+ deliveries each)"}


def supplier_review(conn: sqlite3.Connection, supplier_id: str, month: str | None = None) -> dict:
    """The monthly review to send a supplier: that month vs the month before, what went wrong, what we ask."""
    sup = conn.execute("SELECT * FROM suppliers WHERE supplier_id = ?", (supplier_id,)).fetchone()
    if sup is None:
        raise OmniChainError(f"Supplier '{supplier_id}' not found.")
    today = config.today()
    month = month or _months_back(today, 2)[0]  # default: the last full month
    if len(month) != 7 or month[4] != "-":
        raise OmniChainError("month must look like 2026-11.")
    y, m = int(month[:4]), int(month[5:])
    prev = f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"
    stats = _month_stats(conn, supplier_id)

    def view(key):
        s = stats.get(key)
        if not s:
            return {"month": key, "delivered": 0}
        return {"month": key, "delivered": s["delivered"], "otif_pct": _pct(s["otif"], s["delivered"]),
                "on_time_pct": _pct(s["on_time"], s["delivered"]), "in_full_pct": _pct(s["in_full"], s["delivered"]),
                "cold_chain_pct": _pct(s["cold_ok"], s["cold_total"])}
    this, before = view(month), view(prev)
    issues = stats.get(month, {}).get("issues", [])
    asks = []
    kinds = " ".join(" ".join(i["issues"]) for i in issues)
    if "late" in kinds:
        asks.append("late")
    if "short" in kinds:
        asks.append("short")
    if "cold chain" in kinds:
        asks.append("cold")
    open_now = [r[0] for r in conn.execute(
        "SELECT shipment_id FROM shipments WHERE supplier_id = ? AND status = 'IN_TRANSIT' ORDER BY expected_arrival", (supplier_id,))]
    return {"supplier": dict(sup), "month": month, "previous_month": prev, "this_month": this, "previous": before,
            "issues": issues, "asks": asks, "open_shipments": open_now, "trend": supplier_trend(conn, supplier_id)}
