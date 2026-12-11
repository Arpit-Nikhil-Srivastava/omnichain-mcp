"""Inbound shipment health: lateness, cold-chain telemetry and route weather."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.weather import route_weather

VERDICT_OK = "OK"
VERDICT_INSPECT = "INSPECT"          # brief excursion: QA checks product on arrival
VERDICT_QUARANTINE = "QUARANTINE"    # product treated as compromised
VERDICT_NO_DATA = "NO_LOGGER_DATA"
VERDICT_NA = "NOT_COLD_CHAIN"


def analyse_telemetry(readings: list[tuple[str, float]], min_c: float, max_c: float) -> dict:
    """readings: [(iso timestamp, temp_c)] sorted by time.

    Each reading stands for one logging interval, so minutes outside range =
    readings outside range x interval.
    """
    if not readings:
        return {"verdict": VERDICT_NO_DATA, "readings": 0}
    step = config.TELEMETRY_INTERVAL_MINUTES
    temps = [t for _, t in readings]
    outside = [(ts, t) for ts, t in readings if t > max_c or t < min_c]

    longest = run = 0
    for _, t in readings:
        run = run + 1 if (t > max_c or t < min_c) else 0
        longest = max(longest, run)

    peak, low = max(temps), min(temps)
    minutes_outside = len(outside) * step
    worst_delta = max(peak - max_c, min_c - low, 0)
    if minutes_outside > config.EXCURSION_QUARANTINE_MINUTES or worst_delta > config.EXCURSION_QUARANTINE_DELTA_C:
        verdict = VERDICT_QUARANTINE
    elif outside:
        verdict = VERDICT_INSPECT
    else:
        verdict = VERDICT_OK
    return {
        "verdict": verdict,
        "allowed_range_c": [min_c, max_c],
        "readings": len(readings),
        "logged_from": readings[0][0],
        "logged_to": readings[-1][0],
        "peak_c": round(peak, 2),
        "low_c": round(low, 2),
        "minutes_outside_range": minutes_outside,
        "longest_excursion_minutes": longest * step,
        "first_breach_at": outside[0][0] if outside else None,
        "quarantine_after_minutes": config.EXCURSION_QUARANTINE_MINUTES,
        "quarantine_delta_c": config.EXCURSION_QUARANTINE_DELTA_C,
        "rule": (f"QUARANTINE if > {config.EXCURSION_QUARANTINE_MINUTES} min outside range "
                 f"or > {config.EXCURSION_QUARANTINE_DELTA_C} C beyond a limit; INSPECT for any shorter excursion"),
    }


def shipment_row(conn: sqlite3.Connection, shipment_id: str) -> sqlite3.Row:
    row = conn.execute(
        """SELECT sh.*, sup.name AS supplier_name, sup.origin_city, sup.lat AS o_lat, sup.lon AS o_lon,
                  h.city AS dest_city, h.lat AS d_lat, h.lon AS d_lon,
                  s.sku_name, s.storage, s.min_temp_c, s.max_temp_c
           FROM shipments sh
           JOIN suppliers sup ON sup.supplier_id = sh.supplier_id
           JOIN hubs h ON h.hub_name = sh.destination_hub
           JOIN skus s ON s.sku_id = sh.sku_id
           WHERE sh.shipment_id = ?""",
        (shipment_id,),
    ).fetchone()
    if row is None:
        raise OmniChainError(f"Shipment '{shipment_id}' not found.")
    return row


def cold_chain_status(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    if row["storage"] != "COLD":
        return {"verdict": VERDICT_NA}
    readings = conn.execute(
        "SELECT recorded_at, temp_c FROM temperature_readings WHERE shipment_id = ? ORDER BY recorded_at",
        (row["shipment_id"],),
    ).fetchall()
    return analyse_telemetry([(r[0], r[1]) for r in readings], row["min_temp_c"], row["max_temp_c"])


def timing_status(row: sqlite3.Row, today: date | None = None) -> dict:
    today = today or config.today()
    expected = date.fromisoformat(row["expected_arrival"])
    if row["status"] == "DELIVERED":
        delay = (date.fromisoformat(row["actual_arrival"]) - expected).days
        return {"state": "DELIVERED", "on_time": delay <= 0, "delay_days": max(delay, 0),
                "in_full": row["qty_received"] >= row["qty_ordered"],
                "qty_ordered": row["qty_ordered"], "qty_received": row["qty_received"]}
    overdue = (today - expected).days
    return {"state": "IN_TRANSIT", "overdue": overdue > 0, "overdue_days": max(overdue, 0),
            "days_to_expected_arrival": max(-overdue, 0), "qty_ordered": row["qty_ordered"]}


def _actions(timing: dict, cold: dict, weather: dict) -> list[str]:
    actions = []
    v = cold.get("verdict")
    if v == VERDICT_QUARANTINE:
        actions += ["Quarantine this lot on arrival; do not put away to sellable stock.",
                    "Raise a quality claim with the supplier using the logger trace.",
                    "Exclude it from available inbound and check if a replacement PO is needed."]
    elif v == VERDICT_INSPECT:
        actions.append("Hold for QA inspection at receiving before put-away.")
    elif v == VERDICT_NO_DATA:
        actions.append("No logger data: request the data-logger file from the carrier before receiving.")
    if timing.get("overdue"):
        actions.append(f"Shipment is {timing['overdue_days']} day(s) overdue: chase the carrier for a new ETA "
                       "and warn customers whose orders depend on it.")
    if timing.get("state") == "DELIVERED" and not timing.get("in_full"):
        short = timing["qty_ordered"] - timing["qty_received"]
        actions.append(f"Short-shipped by {short} units: request a debit note or the balance quantity.")
    if weather.get("route_risk") == "ELEVATED":
        actions.append("Weather risk on the route: confirm reefer settings and expect possible delay.")
    return actions or ["No issues: clear for standard receiving."]


async def audit_shipment(conn: sqlite3.Connection, shipment_id: str, check_weather: bool = True) -> dict:
    row = shipment_row(conn, shipment_id)
    timing = timing_status(row)
    cold = cold_chain_status(conn, row)

    weather: dict = {"available": False, "reason": "Weather check not requested"}
    if check_weather and row["status"] == "IN_TRANSIT":
        weather = await route_weather((row["origin_city"], row["o_lat"], row["o_lon"]),
                                      (row["dest_city"], row["d_lat"], row["d_lon"]))
    elif row["status"] == "DELIVERED":
        weather = {"available": False, "reason": "Shipment already delivered"}

    return {
        "shipment_id": shipment_id,
        "supplier": {"supplier_id": row["supplier_id"], "name": row["supplier_name"], "origin_city": row["origin_city"]},
        "sku": {"sku_id": row["sku_id"], "sku_name": row["sku_name"], "storage": row["storage"]},
        "lane": f"{row['origin_city']} -> {row['destination_hub']} ({row['dest_city']})",
        "dispatched_on": row["dispatched_on"],
        "expected_arrival": row["expected_arrival"],
        "actual_arrival": row["actual_arrival"],
        "timing": timing,
        "cold_chain": cold,
        "route_weather": weather,
        "recommended_actions": _actions(timing, cold, weather),
        "checked_at": datetime.now().isoformat(timespec="seconds"),
    }
