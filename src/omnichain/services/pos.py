"""Live sales from shop billing systems (point of sale), plus the API keys they use.

A billing system sends each bill as it is printed:

    POST /api/v1/sales        Authorization: Bearer oc_live_...
    {"bill_id": "NGP-000123", "hub": "Central-Hub",
     "lines": [{"sku_id": "SKU-GRAIN-04", "qty": 2}]}

For every line the units leave the hub's batches first-expiring-first (FEFO),
and today's sales (network and hub) go up, so stock, alerts and the
management view are live. A bill sent twice is counted once (bill_id + product).
Units a hub didn't have are recorded as short (lost sales).

Today's forecast is not changed by today's partial sales: forecasts are made
from complete days. Instead, the Live sales page compares sales so far with
the forecast for the hours passed ("demand sensing") and flags products selling
much faster than expected, early enough to move stock or order today.

API keys: created by an admin on Settings, shown once, stored only as a salted
hash in data/api_keys.json. Each key can be turned off.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
from datetime import datetime, timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import hub_row, now_iso, sell_price, take_fefo, unit_costs, whole, who

MAX_LINES = 200
OPEN_HOUR, CLOSE_HOUR = 8, 22          # shops sell between these hours (used to pace the forecast through the day)
FAST_RATIO = 1.5                       # "selling faster than forecast" when sales so far >= 1.5x expected
FAST_MIN_UNITS = 8


# ---------------------------------------------------------------- API keys
def _keys_file():
    return config.home_dir() / "data" / "api_keys.json"


def _read_keys() -> list[dict]:
    try:
        return json.loads(_keys_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _write_keys(keys: list[dict]) -> None:
    from omnichain.safe_io import write_json
    write_json(_keys_file(), keys)


def _hash(key: str, salt: str) -> str:
    return hashlib.sha256((salt + key).encode()).hexdigest()


def list_keys() -> list[dict]:
    return [{k: v for k, v in r.items() if k not in ("hash", "salt")} for r in _read_keys()]


def create_key(name: str, by: str) -> dict:
    by = who(by)
    name = (name or "").strip()
    if len(name) < 2:
        raise OmniChainError("Give the key a name, for example the shop or system using it.")
    keys = _read_keys()
    if len([k for k in keys if k["active"]]) >= 20:
        raise OmniChainError("At most 20 active keys. Turn off one you no longer use.")
    raw = "oc_live_" + secrets.token_urlsafe(24)
    salt = secrets.token_hex(8)
    rec = {"id": secrets.token_hex(4), "name": name[:60], "prefix": raw[:12], "salt": salt, "hash": _hash(raw, salt),
           "created_by": by, "created_at": now_iso(), "last_used": None, "bills": 0, "active": True}
    keys.append(rec)
    _write_keys(keys)
    log_event(by, "api_key_created", f"Created API key '{rec['name']}' ({rec['prefix']}...) for live sales", rec["id"])
    return {"key": raw, **{k: v for k, v in rec.items() if k not in ("hash", "salt")}}


def turn_off_key(key_id: str, by: str) -> None:
    by = who(by)
    keys = _read_keys()
    rec = next((k for k in keys if k["id"] == key_id), None)
    if rec is None:
        raise OmniChainError("Key not found.")
    rec["active"] = False
    _write_keys(keys)
    log_event(by, "api_key_off", f"Turned off API key '{rec['name']}' ({rec['prefix']}...)", key_id)


def check_key(raw: str | None) -> dict | None:
    raw = (raw or "").strip()
    if not raw.startswith("oc_live_"):
        return None
    keys = _read_keys()
    for rec in keys:
        if rec["active"] and hmac.compare_digest(rec["hash"], _hash(raw, rec["salt"])):
            return rec
    return None


def note_key_use(key_id: str, bills: int) -> None:
    keys = _read_keys()
    for rec in keys:
        if rec["id"] == key_id:
            rec["last_used"] = now_iso()
            rec["bills"] = rec.get("bills", 0) + bills
    _write_keys(keys)


# ---------------------------------------------------------------- bills
def record_bill(conn: sqlite3.Connection, hub: str, lines: list[dict], bill_id: str | None = None,
                sold_at: str | None = None, source: str = "api") -> dict:
    """Book one bill: stock out FEFO, today's sales up. Idempotent per bill_id + product."""
    hub_row(conn, hub)
    if not isinstance(lines, list) or not lines:
        raise OmniChainError("A bill needs at least one line: {\"sku_id\": ..., \"qty\": ...}.")
    if len(lines) > MAX_LINES:
        raise OmniChainError(f"A bill can have at most {MAX_LINES} lines.")
    today = config.today()
    when = sold_at or f"{today.isoformat()}T{datetime.now():%H:%M:%S}"
    try:
        day = datetime.fromisoformat(when).date()
    except ValueError:
        raise OmniChainError("sold_at must look like 2026-12-11T14:05:00.") from None
    if day != today:
        raise OmniChainError(f"Live sales are for today ({today}); load older sales on the Import data page.")
    bill_id = (bill_id or f"B-{datetime.now():%H%M%S}-{secrets.token_hex(2)}").strip()[:40]
    merged: dict[str, int] = {}
    for ln in lines:
        sku = str((ln or {}).get("sku_id") or "").strip()
        if not conn.execute("SELECT 1 FROM skus WHERE sku_id = ?", (sku,)).fetchone():
            raise OmniChainError(f"Product '{sku}' not found.")
        merged[sku] = merged.get(sku, 0) + whole(ln.get("qty"), "qty", 1, 10_000)
    booked, dup, short_total = [], [], 0
    for sku, qty in merged.items():
        if conn.execute("SELECT 1 FROM pos_sales WHERE bill_id = ? AND sku_id = ?", (bill_id, sku)).fetchone():
            dup.append(sku)
            continue
        taken, _ = take_fefo(conn, sku, hub, qty)
        short = qty - taken
        short_total += short
        conn.execute("INSERT INTO pos_sales (bill_id, hub_name, sku_id, qty, sold_at, source, short_qty) VALUES (?,?,?,?,?,?,?)",
                     (bill_id, hub, sku, qty, when, source, short))
        if taken:
            conn.execute("INSERT INTO daily_sales VALUES (?,?,?) ON CONFLICT(sku_id, sale_date) "
                         "DO UPDATE SET units = units + excluded.units", (sku, day.isoformat(), taken))
            conn.execute("INSERT INTO hub_daily_sales VALUES (?,?,?,?) ON CONFLICT(sku_id, hub_name, sale_date) "
                         "DO UPDATE SET units = units + excluded.units", (sku, hub, day.isoformat(), taken))
        booked.append({"sku_id": sku, "qty": qty, "sold": taken, "short": short})
    conn.commit()
    return {"bill_id": bill_id, "hub": hub, "lines": booked, "duplicates": dup, "short_units": short_total}


def simulate_bills(conn: sqlite3.Connection, n: int = 3, by: str = "Shop simulator") -> dict:
    """Demo helper: n random bills across the hubs, in proportion to each product's forecast."""
    import random

    from omnichain.forecasting.predict import forecast_all
    from omnichain.forecasting.hubs import hub_shares
    n = whole(n, "Bills", 1, 50)
    fc = forecast_all(conn)
    today = config.today()
    weights = {s: (v["pred"].get(today) if v["pred"] else v["ma"]) or 0.0 for s, v in fc.items()}
    skus = [s for s, w in weights.items() if w > 0.2]
    if not skus:
        raise OmniChainError("No product has a forecast to simulate from.")
    hubs = [r[0] for r in conn.execute("SELECT hub_name FROM hubs ORDER BY hub_name")]
    rnd = random.Random()
    out = []
    for _ in range(n):
        lines = {}
        for sku in rnd.choices(skus, weights=[weights[s] for s in skus], k=rnd.randint(1, 4)):
            lines[sku] = lines.get(sku, 0) + max(1, round(weights[sku] / 6 * rnd.uniform(0.3, 1.7)))
        sku0 = next(iter(lines))
        shares, _ = hub_shares(conn, sku0, hubs)
        hub = rnd.choices(hubs, weights=[shares.get(h, 0) + 0.01 for h in hubs])[0]
        out.append(record_bill(conn, hub, [{"sku_id": s, "qty": q} for s, q in lines.items()], source="simulator"))
    return {"bills": out}


def _day_fraction(now: datetime) -> float:
    """Share of a shop day that has passed. Outside opening hours (late at night or before opening)
    bills are compared with the whole day's forecast: the conservative choice."""
    h = now.hour + now.minute / 60
    if not OPEN_HOUR <= h < CLOSE_HOUR:
        return 1.0
    return min(max((h - OPEN_HOUR) / (CLOSE_HOUR - OPEN_HOUR), 0.0), 1.0)


def live_today(conn: sqlite3.Connection, now: datetime | None = None) -> dict:
    from omnichain.forecasting.predict import forecast_all
    today = config.today()
    now = now or datetime.now()
    frac = _day_fraction(now)
    names = {r[0]: r[1] for r in conn.execute("SELECT sku_id, sku_name FROM skus")}
    costs = unit_costs(conn)
    rows = conn.execute("SELECT * FROM pos_sales WHERE sold_at >= ? ORDER BY sale_id DESC",
                        (today.isoformat(),)).fetchall()
    by_sku: dict[str, dict] = {}
    by_hub: dict[str, dict] = {}
    by_hour = [0] * 24
    bills = set()
    for r in rows:
        bills.add(r["bill_id"])
        sold = r["qty"] - r["short_qty"]
        v = sold * sell_price(costs.get(r["sku_id"], 0))
        s = by_sku.setdefault(r["sku_id"], {"units": 0, "short": 0, "value": 0.0})
        s["units"] += sold
        s["short"] += r["short_qty"]
        s["value"] += v
        h = by_hub.setdefault(r["hub_name"], {"units": 0, "value": 0.0, "bills": set()})
        h["units"] += sold
        h["value"] += v
        h["bills"].add(r["bill_id"])
        try:
            by_hour[datetime.fromisoformat(r["sold_at"]).hour] += sold
        except ValueError:
            pass
    fc = forecast_all(conn)
    products = []
    for sku, s in by_sku.items():
        base = fc.get(sku)
        day_fc = (base["pred"].get(today) if base and base["pred"] else (base["ma"] if base else 0.0)) or 0.0
        expected = day_fc * frac
        ratio = s["units"] / expected if expected > 0.5 else None
        fast = bool(ratio and ratio >= FAST_RATIO and s["units"] >= FAST_MIN_UNITS)
        products.append({"sku_id": sku, "sku_name": names.get(sku, sku), "units": s["units"], "short": s["short"],
                         "value_inr": round(s["value"]), "forecast_today": round(day_fc, 1),
                         "expected_so_far": round(expected, 1), "ratio": round(ratio, 2) if ratio else None,
                         "selling_fast": fast})
    products.sort(key=lambda p: (-int(p["selling_fast"]), -p["value_inr"]))
    feed = [{"bill_id": r["bill_id"], "hub": r["hub_name"], "sku_id": r["sku_id"], "sku_name": names.get(r["sku_id"]),
             "qty": r["qty"], "short": r["short_qty"], "at": r["sold_at"][11:16], "source": r["source"]} for r in rows[:25]]
    return {"date": today.isoformat(), "day_passed_pct": round(frac * 100), "open_hours": [OPEN_HOUR, CLOSE_HOUR],
            "shops_open": OPEN_HOUR <= now.hour < CLOSE_HOUR,
            "bills": len(bills), "units": sum(p["units"] for p in products), "short_units": sum(p["short"] for p in products),
            "value_inr": sum(p["value_inr"] for p in products), "products": products,
            "hubs": [{"hub": h, "units": v["units"], "value_inr": round(v["value"]), "bills": len(v["bills"])}
                     for h, v in sorted(by_hub.items(), key=lambda kv: -kv[1]["value"])],
            "by_hour": by_hour, "feed": feed,
            "fast": [p for p in products if p["selling_fast"]],
            "sources": sorted({r["source"] for r in rows}),
            "keys_active": sum(1 for k in _read_keys() if k["active"]),
            "fast_ratio": FAST_RATIO, "fast_min_units": FAST_MIN_UNITS,
            "rule": (f"Selling fast = at least {FAST_RATIO:g}x the forecast for the part of the day that has passed "
                     f"(shops open {OPEN_HOUR}:00-{CLOSE_HOUR}:00) and at least {FAST_MIN_UNITS} units.")}


def stamp(minutes_ago: int = 0) -> str:
    return (datetime.now() - timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")
