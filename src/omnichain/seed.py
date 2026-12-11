"""Synthetic but realistic supply chain data.

Everything is generated relative to "today", so the planted problems are
always live when you demo:

  * SHP-501  dairy shipment from SUP-01 is a day late and its logger shows a
             2.5-hour excursion peaking at 8.4 C (limit 6 C)  -> quarantine
  * SHP-506  paneer shipment had a 30-minute blip to 6.8 C  -> QA inspection only
  * SHP-504  rice shipment arrived late AND short            -> OTIF miss
  * BAT-101  yogurt batch expires in 4 days; FEFO projects part of it to spoil
  * BAT-115  yogurt in Gurugram expires in 2 days: too late to move, partly clearable by discount, rest donated
  * SKU-PHARMA-09 is below safety stock; makhana runs out before any supplier can deliver
  * Nagpur is almost out of makhana while Gurugram has spare, and Gurugram has no
    paneer while Nagpur does: two stock-transfer suggestions
  * ORD-903 needs more yogurt than any single batch holds (batch split)
  * ORD-904 asks for more makhana than is left (shortfall)

Supplier history (≈6 months) follows a reliability profile per supplier, and
two years of daily sales give the demand model something to learn from.

Run:  omnichain-seed      (or: python -m omnichain.seed)
"""

from __future__ import annotations

import argparse
import math
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np

from omnichain import calendar_india, config
from omnichain.db import TABLES_IN_DELETE_ORDER, connect, init_db

HUBS = [
    ("Central-Hub", "Nagpur", 21.1458, 79.0882),
    ("North-Hub", "Gurugram", 28.4595, 77.0266),
]

SUPPLIERS = [
    ("SUP-01", "Himalayan Fresh Logistics", "Patna", 25.5941, 85.1376),
    ("SUP-02", "Deccan Pharma & ColdChain", "Hyderabad", 17.3850, 78.4867),
    ("SUP-03", "Western Agro Exports", "Pune", 18.5204, 73.8567),
    ("SUP-04", "Malwa Dairy Co-operative", "Indore", 22.7196, 75.8577),
]

# sku_id, name, category, storage, min_c, max_c, shelf_life_days, safety_stock
SKUS = [
    ("SKU-DAIRY-01", "Organic Greek Yogurt (Case)", "dairy", "COLD", 2.0, 6.0, 21, 60),
    ("SKU-PANEER-03", "Fresh Paneer Block 1kg (Case)", "dairy", "COLD", 2.0, 6.0, 14, 40),
    ("SKU-PHARMA-09", "Insulin Cold-Pack Vials (Box)", "pharma", "COLD", 2.0, 8.0, 365, 50),
    ("SKU-GRAIN-04", "Basmati Rice 25kg Sack", "staples", "AMBIENT", None, None, 540, 100),
    ("SKU-SNACK-07", "Roasted Makhana Bulk Box", "snacks", "AMBIENT", None, None, 120, 45),
]

# supplier_id, sku_id, unit_cost_inr, moq_units, lead_time_days
CATALOGUE = [
    ("SUP-01", "SKU-DAIRY-01", 1040.0, 50, 3),
    ("SUP-01", "SKU-PANEER-03", 3150.0, 20, 3),
    ("SUP-01", "SKU-GRAIN-04", 2300.0, 40, 5),
    ("SUP-02", "SKU-PHARMA-09", 7000.0, 20, 4),
    ("SUP-03", "SKU-SNACK-07", 1580.0, 30, 5),
    ("SUP-03", "SKU-GRAIN-04", 2250.0, 50, 6),
    ("SUP-04", "SKU-DAIRY-01", 1090.0, 60, 2),
    ("SUP-04", "SKU-PANEER-03", 3240.0, 20, 2),
]

# Reliability profiles drive the synthetic shipment history.
PROFILES = {
    "SUP-01": {"p_late": 0.35, "p_short": 0.10, "p_excursion": 0.20},
    "SUP-02": {"p_late": 0.03, "p_short": 0.02, "p_excursion": 0.02},
    "SUP-03": {"p_late": 0.10, "p_short": 0.25, "p_excursion": 0.00},
    "SUP-04": {"p_late": 0.08, "p_short": 0.05, "p_excursion": 0.05},
}

# Demand shape per SKU: base units/day, weekly multipliers (Mon..Sun),
# annual swing (amplitude, peak month), yearly growth, festival uplift.
DEMAND = {
    "SKU-DAIRY-01": dict(base=18, weekly=[0.95, 0.95, 0.95, 1.0, 1.05, 1.15, 1.15], annual=(0.20, 5), growth=0.08,
                         festivals={"diwali": 1.10, "holi": 1.30, "navratri": 1.30}),
    "SKU-PANEER-03": dict(base=14, weekly=[0.90, 0.90, 0.95, 1.0, 1.05, 1.20, 1.20], annual=(0.10, 11), growth=0.06,
                          festivals={"diwali": 1.60, "holi": 1.40, "navratri": 1.20}),
    "SKU-PHARMA-09": dict(base=12, weekly=[1.10, 1.10, 1.05, 1.05, 1.05, 0.95, 0.70], annual=(0.05, 1), growth=0.10,
                          festivals={}),
    "SKU-GRAIN-04": dict(base=22, weekly=[1.15, 1.0, 1.0, 1.0, 1.0, 0.95, 0.90], annual=(0.08, 10), growth=0.03,
                         festivals={"diwali": 1.35, "holi": 1.10, "navratri": 1.10}),
    "SKU-SNACK-07": dict(base=15, weekly=[0.90, 0.90, 0.95, 1.0, 1.05, 1.25, 1.25], annual=(0.10, 10), growth=0.05,
                         festivals={"diwali": 1.80, "holi": 1.30, "navratri": 2.00}),
}
NEG_BINOMIAL_DISPERSION = 12.0

# How each SKU's demand splits between the hubs (Central serves central/west India,
# North serves Delhi NCR; insulin is mostly sold through North's pharmacy network).
HUB_SHARES = [
    ("SKU-DAIRY-01", "Central-Hub", 0.75), ("SKU-DAIRY-01", "North-Hub", 0.25),
    ("SKU-PANEER-03", "Central-Hub", 0.60), ("SKU-PANEER-03", "North-Hub", 0.40),
    ("SKU-PHARMA-09", "Central-Hub", 0.35), ("SKU-PHARMA-09", "North-Hub", 0.65),
    ("SKU-GRAIN-04", "Central-Hub", 0.70), ("SKU-GRAIN-04", "North-Hub", 0.30),
    ("SKU-SNACK-07", "Central-Hub", 0.75), ("SKU-SNACK-07", "North-Hub", 0.25),
]  # lower = noisier


def _bins() -> list[tuple]:
    """Full bin grid. Aisles 1-2 at Central and aisle 1 at North are cold rooms."""
    rows = []
    for hub, prefix, aisles, cold_aisles in [("Central-Hub", "CEN", 6, {1, 2}), ("North-Hub", "NOR", 4, {1})]:
        for a in range(1, aisles + 1):
            for r in range(1, config.RACKS_PER_AISLE + 1):
                rows.append((f"{prefix}-A{a}-R{r:02d}", hub, a, r, int(a in cold_aisles)))
    return rows


def _batches(t: date) -> list[tuple]:
    def d(n: int) -> str:
        return (t + timedelta(days=n)).isoformat()

    # batch_id, sku_id, bin_id, qty, received, expiry
    return [
        ("BAT-107", "SKU-DAIRY-01", "CEN-A2-R05", 30, d(-19), d(2)),
        ("BAT-101", "SKU-DAIRY-01", "CEN-A1-R02", 60, d(-17), d(4)),
        ("BAT-102", "SKU-DAIRY-01", "CEN-A1-R08", 120, d(-3), d(18)),
        ("BAT-113", "SKU-DAIRY-01", "NOR-A1-R03", 40, d(-12), d(9)),
        ("BAT-108", "SKU-PANEER-03", "CEN-A2-R09", 60, d(-9), d(5)),
        ("BAT-109", "SKU-PANEER-03", "CEN-A1-R04", 50, d(-2), d(11)),
        ("BAT-103", "SKU-PHARMA-09", "NOR-A1-R05", 30, d(-60), d(45)),
        ("BAT-104", "SKU-GRAIN-04", "CEN-A3-R04", 310, d(-3), d(180)),
        ("BAT-110", "SKU-GRAIN-04", "CEN-A5-R07", 80, d(-10), d(300)),
        ("BAT-112", "SKU-GRAIN-04", "NOR-A3-R02", 90, d(-30), d(200)),
        ("BAT-105", "SKU-SNACK-07", "CEN-A4-R01", 25, d(-110), d(6)),
        ("BAT-111", "SKU-SNACK-07", "CEN-A6-R03", 18, d(-40), d(60)),
        ("BAT-114", "SKU-SNACK-07", "NOR-A2-R04", 45, d(-20), d(70)),
        ("BAT-115", "SKU-DAIRY-01", "NOR-A1-R06", 24, d(-19), d(2)),
    ]


def _orders(t: date) -> tuple[list[tuple], list[tuple]]:
    today_s = t.isoformat()
    orders = [
        ("ORD-901", "Central-Hub", "Fresh Basket Mart", today_s, "PENDING"),
        ("ORD-902", "Central-Hub", "Annapurna Kirana Store", today_s, "PENDING"),
        ("ORD-903", "Central-Hub", "CloudKitchen Co", today_s, "PENDING"),
        ("ORD-904", "Central-Hub", "Hotel Raj Palace", today_s, "PENDING"),
        ("ORD-905", "North-Hub", "LifeLine Pharmacy", today_s, "PENDING"),
    ]
    lines = [
        ("ORD-901", 1, "SKU-DAIRY-01", 20),
        ("ORD-901", 2, "SKU-SNACK-07", 10),
        ("ORD-902", 1, "SKU-GRAIN-04", 15),
        ("ORD-902", 2, "SKU-PANEER-03", 12),
        ("ORD-903", 1, "SKU-DAIRY-01", 50),
        ("ORD-903", 2, "SKU-SNACK-07", 10),
        ("ORD-904", 1, "SKU-GRAIN-04", 40),
        ("ORD-904", 2, "SKU-PANEER-03", 20),
        ("ORD-904", 3, "SKU-SNACK-07", 30),
        ("ORD-905", 1, "SKU-PHARMA-09", 10),
    ]
    return orders, lines


def _readings(
    shipment_id: str,
    start: datetime,
    end: datetime,
    min_c: float,
    max_c: float,
    rng: np.random.Generator,
    excursion: tuple[int, int, float] | None = None,
) -> list[tuple]:
    """Logger readings every TELEMETRY_INTERVAL_MINUTES.

    excursion = (start_index, n_readings, peak_temp): a hump that rises to
    peak_temp and falls back, e.g. a reefer failure or a long door-open.
    """
    step = timedelta(minutes=config.TELEMETRY_INTERVAL_MINUTES)
    centre = (min_c + max_c) / 2
    rows, ts, i = [], start, 0
    while ts <= end:
        temp = centre + rng.normal(0, 0.35)
        temp = min(max(temp, min_c + 0.3), max_c - 0.3)
        if excursion:
            first, n, peak = excursion
            if first <= i < first + n:
                pos = (i - first + 0.5) / n                  # 0..1 across the hump
                temp = max_c + 0.2 + (peak - max_c - 0.2) * math.sin(math.pi * pos)
        rows.append((shipment_id, ts.isoformat(timespec="minutes"), round(float(temp), 2)))
        ts += step
        i += 1
    return rows


def _history_shipments(t: date, rng: np.random.Generator) -> tuple[list[tuple], list[tuple]]:
    """About six months of delivered shipments per catalogue line."""
    skus = {s[0]: s for s in SKUS}
    shipments, readings = [], []
    n = 1000
    for supplier_id, sku_id, _cost, moq, lead in CATALOGUE:
        prof = PROFILES[supplier_id]
        sku = skus[sku_id]
        hub = "North-Hub" if sku_id == "SKU-PHARMA-09" else "Central-Hub"
        day = t - timedelta(days=180) + timedelta(days=int(rng.integers(0, 7)))
        while day < t - timedelta(days=8):
            n += 1
            sid = f"SHP-{n}"
            qty = int(moq * rng.integers(2, 5))
            expected = day + timedelta(days=lead)
            late_days = int(rng.integers(1, 4)) if rng.random() < prof["p_late"] else 0
            actual = expected + timedelta(days=late_days)
            received = qty if rng.random() >= prof["p_short"] else int(qty * rng.uniform(0.82, 0.97))
            shipments.append((sid, supplier_id, sku_id, hub, qty, received, day.isoformat(),
                              expected.isoformat(), actual.isoformat(), "DELIVERED"))
            if sku[3] == "COLD":
                start = datetime.combine(day, time(6, 0))
                end = datetime.combine(actual, time(9, 0))
                exc = None
                if rng.random() < prof["p_excursion"]:
                    total = int((end - start) / timedelta(minutes=config.TELEMETRY_INTERVAL_MINUTES))
                    length = int(rng.integers(2, 9))                     # 1 to 4 hours
                    exc = (int(rng.integers(0, max(1, total - length))), length,
                           sku[5] + float(rng.uniform(0.8, 4.0)))
                readings += _readings(sid, start, end, sku[4], sku[5], rng, exc)
            day += timedelta(days=int(rng.integers(9, 16)))
    return shipments, readings


def _planted_shipments(t: date, rng: np.random.Generator) -> tuple[list[tuple], list[tuple]]:
    def d(n: int) -> date:
        return t + timedelta(days=n)

    now = datetime.combine(t, time(8, 0))
    shipments = [
        # id, supplier, sku, hub, ordered, received, dispatched, expected, actual, status
        ("SHP-501", "SUP-01", "SKU-DAIRY-01", "Central-Hub", 200, None, d(-4).isoformat(), d(-1).isoformat(), None, "IN_TRANSIT"),
        ("SHP-502", "SUP-02", "SKU-PHARMA-09", "North-Hub", 100, None, d(-3).isoformat(), d(1).isoformat(), None, "IN_TRANSIT"),
        ("SHP-503", "SUP-03", "SKU-SNACK-07", "Central-Hub", 150, 150, d(-35).isoformat(), d(-30).isoformat(), d(-30).isoformat(), "DELIVERED"),
        ("SHP-504", "SUP-01", "SKU-GRAIN-04", "Central-Hub", 300, 280, d(-10).isoformat(), d(-5).isoformat(), d(-3).isoformat(), "DELIVERED"),
        ("SHP-505", "SUP-04", "SKU-DAIRY-01", "Central-Hub", 120, None, d(-1).isoformat(), d(1).isoformat(), None, "IN_TRANSIT"),
        ("SHP-506", "SUP-01", "SKU-PANEER-03", "Central-Hub", 80, 80, d(-5).isoformat(), d(-2).isoformat(), d(-2).isoformat(), "DELIVERED"),
    ]
    readings = []
    readings += _readings("SHP-501", datetime.combine(d(-4), time(6, 0)), now, 2.0, 6.0, rng, (60, 5, 8.4))
    readings += _readings("SHP-502", datetime.combine(d(-3), time(6, 0)), now, 2.0, 8.0, rng)
    readings += _readings("SHP-505", datetime.combine(d(-1), time(6, 0)), now, 2.0, 6.0, rng)
    readings += _readings("SHP-506", datetime.combine(d(-5), time(6, 0)), datetime.combine(d(-2), time(9, 0)),
                          2.0, 6.0, rng, (40, 1, 6.8))
    return shipments, readings


def _daily_sales(t: date, days: int, rng: np.random.Generator) -> list[tuple]:
    rows = []
    start = t - timedelta(days=days)
    for sku_id, p in DEMAND.items():
        amp, peak_month = p["annual"]
        for i in range(days):
            day = start + timedelta(days=i)
            years_before_today = (t - day).days / 365.0
            mean = p["base"] * (1 + p["growth"]) ** (-years_before_today)
            mean *= p["weekly"][day.weekday()]
            mean *= 1 + amp * math.cos(2 * math.pi * (day.timetuple().tm_yday - (peak_month - 0.5) * 30.4) / 365.25)
            for fest, uplift in p["festivals"].items():
                if calendar_india.in_window(fest, day):
                    mean *= uplift
            # Negative binomial = Poisson with gamma-distributed mean (overdispersed counts)
            lam = rng.gamma(NEG_BINOMIAL_DISPERSION, mean / NEG_BINOMIAL_DISPERSION)
            rows.append((sku_id, day.isoformat(), int(rng.poisson(lam))))
    return rows


# How each SKU's demand has really split between the hubs over the last two years.
# The plan table above (HUB_SHARES) is what the business assumed. Reality drifted
# for insulin (Gurugram hospitals now take far more of it); yogurt and paneer grew
# in the North up to the plan; rice and makhana barely moved.
HUB_MIX = {  # sku: (North share two years ago, North share today, winter bump for North)
    "SKU-DAIRY-01": (0.15, 0.25, 0.00),
    "SKU-PANEER-03": (0.32, 0.40, 0.00),
    "SKU-PHARMA-09": (0.55, 0.76, 0.00),
    "SKU-GRAIN-04": (0.30, 0.30, 0.00),
    "SKU-SNACK-07": (0.25, 0.27, 0.00),
}


def _hub_daily_sales(sales: list[tuple], t: date, days: int, rng: np.random.Generator) -> list[tuple]:
    """Split each day's network sales between the hubs (binomial around a drifting share)."""
    rows = []
    for sku_id, day_s, units in sales:
        day = date.fromisoformat(day_s)
        then, now, winter = HUB_MIX[sku_id]
        progress = 1 - (t - day).days / days                   # 0 two years ago, 1 today
        north = then + (now - then) * progress
        north += winter * max(0.0, math.cos(2 * math.pi * (day.timetuple().tm_yday - 15) / 365.25))
        north = min(max(north, 0.02), 0.98)
        n_units = int(rng.binomial(units, north)) if units else 0
        rows.append((sku_id, "North-Hub", day_s, n_units))
        rows.append((sku_id, "Central-Hub", day_s, units - n_units))
    return rows


CORE_CUSTOMERS = [
    ("CUS-001", "Fresh Basket Mart", "Central-Hub", "Nagpur", "+91 9822011401", "Retail"),
    ("CUS-002", "Annapurna Kirana Store", "Central-Hub", "Nagpur", "+91 9822011402", "Retail"),
    ("CUS-003", "CloudKitchen Co", "Central-Hub", "Nagpur", "+91 9822011403", "Restaurant"),
    ("CUS-004", "Hotel Raj Palace", "Central-Hub", "Nagpur", "+91 9822011404", "Restaurant"),
    ("CUS-005", "LifeLine Pharmacy", "North-Hub", "Gurugram", "+91 9811022505", "Hospital"),
    ("CUS-006", "Medanta Staff Canteen", "North-Hub", "Gurugram", "+91 9811022506", "Hospital"),
    ("CUS-007", "Cyber Hub Cafes", "North-Hub", "Gurugram", "+91 9811022507", "Restaurant"),
    ("CUS-008", "Sadar Bazaar Traders", "Central-Hub", "Nagpur", "+91 9822011408", "Retail"),
]


def seed_data(path: Path | None = None, today: date | None = None, history_days: int = 730, rng_seed: int = 42,
              size: str = "small") -> dict:
    """Wipe and regenerate the database. Returns row counts per table.

    size: small (5 products, 2 hubs), medium (60 products, 5 hubs) or large (200 products, 10 hubs).
    The small data is identical whatever the size: bigger sizes only add rows (seed_scale.py)."""
    from omnichain import seed_scale
    if size not in seed_scale.SIZES:
        raise ValueError(f"size must be one of {', '.join(seed_scale.SIZES)}")
    t = today or config.today()
    rng = np.random.default_rng(rng_seed)
    init_db(path)

    hist_ship, hist_read = _history_shipments(t, rng)
    plant_ship, plant_read = _planted_shipments(t, rng)
    orders, lines = _orders(t)
    extra = seed_scale.build(size, t, history_days, rng_seed)

    def x(table: str) -> list:
        return extra.get(table, [])

    with connect(path) as conn:
        for table in TABLES_IN_DELETE_ORDER:
            conn.execute(f"DELETE FROM {table}")
        conn.executemany("INSERT INTO hubs VALUES (?,?,?,?)", HUBS + x("hubs"))
        conn.executemany("INSERT INTO suppliers VALUES (?,?,?,?,?)", SUPPLIERS + x("suppliers"))
        conn.executemany("INSERT INTO skus VALUES (?,?,?,?,?,?,?,?)", SKUS + x("skus"))
        conn.executemany("INSERT INTO supplier_catalogue VALUES (?,?,?,?,?)", CATALOGUE + x("supplier_catalogue"))
        conn.executemany("INSERT INTO shipments VALUES (?,?,?,?,?,?,?,?,?,?)", hist_ship + plant_ship + x("shipments"))
        conn.executemany("INSERT INTO temperature_readings VALUES (?,?,?)", hist_read + plant_read + x("temperature_readings"))
        conn.executemany("INSERT INTO warehouse_bins VALUES (?,?,?,?,?)", _bins() + x("warehouse_bins"))
        conn.executemany("INSERT INTO inventory_batches VALUES (?,?,?,?,?,?)", _batches(t) + x("inventory_batches"))
        conn.executemany("INSERT INTO sales_orders VALUES (?,?,?,?,?)", orders + x("sales_orders"))
        conn.executemany("INSERT INTO sales_order_lines VALUES (?,?,?,?)", lines + x("sales_order_lines"))
        sales = _daily_sales(t, history_days, rng)
        conn.executemany("INSERT INTO daily_sales VALUES (?,?,?)", sales + x("daily_sales"))
        conn.executemany("INSERT INTO hub_demand_share VALUES (?,?,?)", HUB_SHARES + x("hub_demand_share"))
        # Separate random stream, so adding the hub split leaves every other number unchanged
        conn.executemany("INSERT INTO hub_daily_sales VALUES (?,?,?,?)",
                         _hub_daily_sales(sales, t, history_days, np.random.default_rng(rng_seed + 7)) + x("hub_daily_sales"))
        conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?)", CORE_CUSTOMERS + x("customers"))
        conn.executemany("INSERT INTO new_products VALUES (?,?,?,?,?)", x("new_products"))
        conn.executemany("INSERT INTO order_info (order_id, need_by, created_by, created_at, source) VALUES (?,?,?,?,?)",
                         [(o[0], (t + timedelta(days=2)).isoformat(), "Seed data", f"{t.isoformat()}T08:00", "phone")
                          for o in orders + x("sales_orders")])
        conn.executemany("INSERT INTO app_meta VALUES (?,?)", [("demo_size", size), ("seeded_for", t.isoformat())])
        counts = {tbl: conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] for tbl in reversed(TABLES_IN_DELETE_ORDER)}
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")  # fold the write-ahead log into the main file

        # Cold products must sit in cold bins: fail loudly if seed data breaks this.
        bad = conn.execute(
            """SELECT b.batch_id FROM inventory_batches b JOIN skus s USING (sku_id)
               JOIN warehouse_bins w USING (bin_id) WHERE s.storage = 'COLD' AND w.is_cold_storage = 0"""
        ).fetchall()
        if bad:
            raise ValueError(f"Cold SKUs placed in ambient bins: {[r[0] for r in bad]}")
    return counts


def demo_size(conn) -> str:
    try:
        row = conn.execute("SELECT value FROM app_meta WHERE key = 'demo_size'").fetchone()
    except Exception:
        return "small"
    return row[0] if row else "small"


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate the OmniChain demo database.")
    parser.add_argument("--today", help="Pretend today is YYYY-MM-DD (default: real date)")
    parser.add_argument("--history-days", type=int, default=730, help="Days of sales history (default 730)")
    parser.add_argument("--size", choices=["small", "medium", "large"], default="small",
                        help="small: 5 products, 2 hubs (default); medium: 60 products, 5 hubs; large: 200 products, 10 hubs")
    args = parser.parse_args()
    counts = seed_data(today=date.fromisoformat(args.today) if args.today else None, history_days=args.history_days,
                       size=args.size)
    print(f"Seeded {config.db_path()}")
    for table, n in counts.items():
        print(f"  {table:<22}{n:>7,}")


if __name__ == "__main__":
    main()
