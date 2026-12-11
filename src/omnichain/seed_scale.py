"""Bigger demo businesses: `python -m omnichain.reset --size medium|large`.

    small   5 products, 2 hubs   (the hand-made scenarios; unchanged)
    medium  60 products, 5 hubs
    large   200 products, 10 hubs

The 5 hand-made products and every planted scenario stay exactly as in the
small demo. The extra products are generated from a food & grocery catalogue
(74 everyday items, in Regular, Premium and Economy versions) with a separate
random stream, so the small demo never changes.

Each generated product gets its own demand shape: a base volume drawn from a
long-tailed distribution (a few fast movers, many slow ones, like a real
catalogue), the weekday and seasonal pattern of its category, festival peaks
(sweets and dry fruits at Diwali, cold drinks in May, tea in winter), growth,
and noise. Slow movers sell lumpily, which is what makes some products hard to
forecast (Z class). A few planted cases show the newer features:

  * two products launched three weeks ago (forecast borrowed from a similar product)
  * one product with a one-day bulk spike and one whose sales suddenly stopped
  * low stock in some hubs, a few batches close to expiry, trucks on the way
"""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta

import numpy as np

from omnichain import calendar_india, config

SIZES = {
    "small": {"products": 5, "hubs": 2, "suppliers": 4},
    "medium": {"products": 60, "hubs": 5, "suppliers": 8},
    "large": {"products": 200, "hubs": 10, "suppliers": 16},
}

# hub_name, city, lat, lon, bin prefix, weight (share of network demand)
EXTRA_HUBS = [
    ("West-Hub", "Mumbai", 19.0760, 72.8777, "WST", 0.17),
    ("South-Hub", "Bengaluru", 12.9716, 77.5946, "STH", 0.14),
    ("East-Hub", "Kolkata", 22.5726, 88.3639, "EST", 0.11),
    ("Hyderabad-Hub", "Hyderabad", 17.3850, 78.4867, "HYD", 0.07),
    ("Ahmedabad-Hub", "Ahmedabad", 23.0225, 72.5714, "AMD", 0.06),
    ("Lucknow-Hub", "Lucknow", 26.8467, 80.9462, "LKO", 0.05),
    ("Chennai-Hub", "Chennai", 13.0827, 80.2707, "CHN", 0.05),
    ("Jaipur-Hub", "Jaipur", 26.9124, 75.7873, "JPR", 0.03),
]
CORE_HUB_WEIGHTS = {"Central-Hub": 0.18, "North-Hub": 0.16}

# supplier_id, name, city, lat, lon, specialities, p_late, p_short, p_excursion, extra days when late
EXTRA_SUPPLIERS = [
    ("SUP-05", "Doaba Dairy Union", "Jalandhar", 31.3260, 75.5762, {"dairy", "sweets"}, 0.12, 0.05, 0.06, 2),
    ("SUP-06", "Punjab Grain Mills", "Ludhiana", 30.9010, 75.8573, {"staples"}, 0.20, 0.08, 0.0, 3),
    ("SUP-07", "Narmada Oils & Spices", "Vadodara", 22.3072, 73.1812, {"staples", "spices"}, 0.06, 0.03, 0.0, 1),
    ("SUP-08", "Ganga Packaged Foods", "Kanpur", 26.4499, 80.3319, {"packaged", "snacks", "bakery"}, 0.28, 0.12, 0.0, 3),
    ("SUP-09", "Nilgiri Beverages", "Coimbatore", 11.0168, 76.9558, {"beverages"}, 0.10, 0.04, 0.0, 2),
    ("SUP-10", "Thar Dry Fruits Co.", "Jodhpur", 26.2389, 73.0243, {"dryfruits", "sweets", "snacks"}, 0.15, 0.10, 0.0, 2),
    ("SUP-11", "Vindhya Frozen Foods", "Bhopal", 23.2599, 77.4126, {"frozen", "dairy"}, 0.08, 0.04, 0.12, 2),
    ("SUP-12", "Malabar Spice Traders", "Kochi", 9.9312, 76.2673, {"spices", "beverages"}, 0.18, 0.06, 0.0, 4),
    ("SUP-13", "Deccan Fresh Produce", "Nashik", 19.9975, 73.7898, {"produce"}, 0.25, 0.15, 0.0, 1),
    ("SUP-14", "Sabarmati Home Care", "Ahmedabad", 23.0225, 72.5714, {"household", "personal"}, 0.05, 0.02, 0.0, 1),
    ("SUP-15", "Hooghly Bakers", "Kolkata", 22.5726, 88.3639, {"bakery", "sweets", "packaged"}, 0.14, 0.07, 0.0, 2),
    ("SUP-16", "Konkan Coastal Foods", "Ratnagiri", 16.9902, 73.3120, {"packaged", "frozen", "produce"}, 0.09, 0.05, 0.08, 2),
]

# category: code, storage, min_c, max_c, weekday pattern Mon..Sun, (annual swing, peak month), festival uplifts
CATEGORIES = {
    "dairy": ("DAIRY", "COLD", 2.0, 6.0, [0.95, 0.95, 0.95, 1.0, 1.05, 1.15, 1.15], (0.12, 5), {"holi": 1.25, "diwali": 1.15}),
    "frozen": ("FROZEN", "COLD", -22.0, -15.0, [0.9, 0.9, 0.95, 1.0, 1.05, 1.2, 1.2], (0.30, 5), {}),
    "bakery": ("BAKERY", "AMBIENT", None, None, [1.0, 1.0, 1.0, 1.0, 1.0, 1.05, 1.1], (0.05, 12), {"diwali": 1.3}),
    "beverages": ("BEV", "AMBIENT", None, None, [0.95, 0.95, 0.95, 1.0, 1.05, 1.15, 1.15], (0.35, 5), {"holi": 1.3}),
    "staples": ("STAPLES", "AMBIENT", None, None, [1.15, 1.0, 1.0, 1.0, 1.0, 0.95, 0.9], (0.06, 10), {"diwali": 1.3, "navratri": 1.15, "holi": 1.1}),
    "spices": ("SPICE", "AMBIENT", None, None, [1.1, 1.0, 1.0, 1.0, 1.0, 0.95, 0.95], (0.05, 11), {"diwali": 1.2}),
    "snacks": ("SNACK", "AMBIENT", None, None, [0.9, 0.9, 0.95, 1.0, 1.05, 1.25, 1.25], (0.08, 10), {"diwali": 1.8, "holi": 1.3, "navratri": 1.6}),
    "dryfruits": ("DRYFRT", "AMBIENT", None, None, [1.0, 1.0, 1.0, 1.0, 1.0, 1.05, 1.05], (0.10, 11), {"diwali": 2.6, "navratri": 1.3}),
    "packaged": ("PACKED", "AMBIENT", None, None, [1.0, 1.0, 1.0, 1.0, 1.0, 1.1, 1.1], (0.08, 7), {}),
    "sweets": ("SWEETS", "AMBIENT", None, None, [0.95, 0.95, 0.95, 1.0, 1.05, 1.15, 1.2], (0.05, 11), {"diwali": 3.0, "holi": 1.6, "navratri": 1.4}),
    "produce": ("PRODUCE", "AMBIENT", None, None, [1.1, 1.0, 1.0, 1.0, 1.0, 1.05, 0.95], (0.15, 7), {"navratri": 1.2}),
    "household": ("HOME", "AMBIENT", None, None, [1.05, 1.0, 1.0, 1.0, 1.0, 1.0, 0.95], (0.04, 10), {"diwali": 1.4}),
    "personal": ("CARE", "AMBIENT", None, None, [1.05, 1.0, 1.0, 1.0, 1.0, 1.0, 0.95], (0.04, 6), {"diwali": 1.15}),
}

# name, category, shelf life (days), cost per unit (INR), base units/day for the network, (annual swing, peak) override
ITEMS = [
    ("Toned Milk 1 L (Crate of 12)", "dairy", 4, 620, 40, None),
    ("Toor Dal 5 kg Bag", "staples", 365, 780, 14, None),
    ("Potato Chips 50 g (Case of 60)", "snacks", 120, 1000, 14, None),
    ("Instant Noodles 70 g (Case of 48)", "packaged", 270, 560, 16, (0.10, 7)),
    ("Mango Drink 1.2 L (Case of 12)", "beverages", 270, 840, 12, None),
    ("Brown Bread 400 g (Tray of 20)", "bakery", 5, 700, 22, None),
    ("Vanilla Ice Cream 1 L (Case of 8)", "frozen", 270, 1500, 7, (0.45, 5)),
    ("Whole Wheat Atta 10 kg Bag", "staples", 120, 420, 30, None),
    ("Cashew W320 1 kg (Case of 10)", "dryfruits", 270, 9200, 2.5, None),
    ("Soan Papdi 500 g (Case of 24)", "sweets", 180, 2600, 2.0, None),
    ("Onion 50 kg Sack", "produce", 30, 1400, 12, None),
    ("Detergent Powder 1 kg (Case of 20)", "household", 730, 1900, 6, None),
    ("Bathing Soap 100 g (Case of 72)", "personal", 1095, 2200, 4, None),
    ("Turmeric Powder 500 g (Case of 24)", "spices", 365, 2200, 4, None),
    ("Fresh Curd 400 g (Case of 24)", "dairy", 10, 760, 18, (0.25, 5)),
    ("Mustard Oil 1 L (Case of 12)", "staples", 270, 1900, 11, (0.10, 12)),
    ("Aloo Bhujia 1 kg (Case of 12)", "snacks", 120, 2700, 8, None),
    ("Tomato Ketchup 1 kg (Case of 12)", "packaged", 365, 1450, 6, None),
    ("Masala Chai Leaf 1 kg (Case of 12)", "beverages", 365, 4300, 6, (0.18, 1)),
    ("Milk Rusk 300 g (Case of 24)", "bakery", 180, 1150, 7, None),
    ("Frozen Green Peas 1 kg (Case of 10)", "frozen", 365, 1300, 6, (0.10, 1)),
    ("Refined Sugar 25 kg Sack", "staples", 730, 1050, 12, None),
    ("California Almonds 1 kg (Case of 10)", "dryfruits", 365, 8300, 2.5, None),
    ("Gulab Jamun Tin 1 kg (Case of 12)", "sweets", 365, 2500, 1.5, None),
    ("Potato 50 kg Sack", "produce", 45, 1100, 14, None),
    ("Dishwash Bar (Case of 100)", "household", 730, 900, 5, None),
    ("Toothpaste 150 g (Case of 48)", "personal", 730, 3900, 3, None),
    ("Red Chilli Powder 500 g (Case of 24)", "spices", 365, 2600, 4, None),
    ("Table Butter 500 g (Case of 20)", "dairy", 120, 4800, 6, (0.10, 12)),
    ("Iodised Salt 1 kg (Case of 25)", "staples", 540, 340, 10, None),
    ("Roasted Peanuts 1 kg (Case of 12)", "snacks", 180, 1700, 5, (0.15, 1)),
    ("Mango Pickle 500 g (Case of 24)", "packaged", 365, 2400, 3, (0.15, 5)),
    ("Packaged Water 1 L (Case of 12)", "beverages", 180, 150, 45, (0.40, 5)),
    ("Butter Cookies 200 g (Case of 48)", "bakery", 180, 2400, 6, None),
    ("Frozen Paratha 20 pc (Case of 12)", "frozen", 180, 2600, 4, (0.10, 1)),
    ("Sunflower Oil 15 L Tin", "staples", 270, 2050, 8, None),
    ("Golden Raisins 500 g (Case of 20)", "dryfruits", 270, 3000, 2, None),
    ("Kaju Katli 500 g (Case of 20)", "sweets", 30, 7200, 1.0, None),
    ("Tomato 25 kg Crate", "produce", 7, 700, 9, (0.25, 8)),
    ("Floor Cleaner 1 L (Case of 12)", "household", 730, 1500, 3, None),
    ("Coconut Hair Oil 500 ml (Case of 24)", "personal", 540, 3300, 2, (0.10, 12)),
    ("Garam Masala 100 g (Case of 60)", "spices", 365, 3300, 3, None),
    ("Cheese Slices 200 g (Case of 24)", "dairy", 180, 3100, 5, None),
    ("Moong Dal 5 kg Bag", "staples", 365, 720, 8, None),
    ("Khakhra 200 g (Case of 24)", "snacks", 90, 1400, 3, None),
    ("Ready Dal Makhani 300 g (Case of 24)", "packaged", 365, 2600, 2, None),
    ("Instant Coffee 200 g (Case of 12)", "beverages", 540, 5200, 3, (0.15, 1)),
    ("Fruit Cake 250 g (Case of 24)", "bakery", 30, 1900, 3, (0.30, 12)),
    ("Veg Nuggets 500 g (Case of 12)", "frozen", 270, 2100, 3, None),
    ("Chana Dal 5 kg Bag", "staples", 365, 520, 9, None),
    ("Dry Fruit Gift Box (Case of 10)", "dryfruits", 180, 6500, 0.8, None),
    ("Rasgulla Tin 1 kg (Case of 12)", "sweets", 365, 2300, 1.2, None),
    ("Banana 12 kg Crate", "produce", 6, 450, 7, None),
    ("Garbage Bags Large (Case of 30)", "household", 1095, 1300, 2, None),
    ("Hand Wash Refill 750 ml (Case of 12)", "personal", 730, 1500, 2, None),
    ("Cumin Seeds 1 kg (Case of 10)", "spices", 365, 3100, 2, None),
    ("Fresh Cream 1 L (Case of 12)", "dairy", 30, 2300, 4, (0.15, 11)),
    ("Poha 1 kg (Case of 20)", "staples", 180, 1100, 5, None),
    ("Masala Mixture 400 g (Case of 24)", "snacks", 120, 2100, 4, None),
    ("Durum Pasta 500 g (Case of 24)", "packaged", 540, 1500, 3, None),
    ("Tender Coconut Water 200 ml (Case of 24)", "beverages", 270, 820, 6, (0.45, 5)),
    ("Frozen Sweet Corn 1 kg (Case of 10)", "frozen", 365, 1250, 3, None),
    ("Besan 1 kg (Case of 20)", "staples", 180, 1500, 5, None),
    ("Sweet Lassi 200 ml (Crate of 30)", "dairy", 21, 480, 10, (0.40, 5)),
    ("Mixed Fruit Jam 500 g (Case of 24)", "packaged", 365, 2700, 2, None),
    ("Lemon Soda 600 ml (Case of 24)", "beverages", 180, 720, 9, (0.50, 5)),
    ("Sooji 1 kg (Case of 20)", "staples", 180, 900, 4, None),
    ("Black Pepper 250 g (Case of 20)", "spices", 540, 3000, 1.2, (0.10, 1)),
    ("Mozzarella Block 1 kg (Case of 10)", "dairy", 90, 3900, 3, None),
    ("Pure Honey 500 g (Case of 24)", "packaged", 730, 4300, 1.5, (0.15, 1)),
    ("Jaggery 1 kg (Case of 20)", "staples", 270, 1200, 3, (0.35, 1)),
    ("Rolled Oats 1 kg (Case of 12)", "packaged", 270, 2300, 3, None),
    ("Sona Masoori Rice 25 kg Sack", "staples", 540, 1600, 9, None),
    ("Corn Flakes 875 g (Case of 12)", "packaged", 270, 3000, 3, None),
]
# Versions of each item: name suffix, cost factor, demand factor
VERSIONS = [("", 1.0, 1.0), (" Premium", 1.3, 0.45), (" Economy", 0.82, 0.7)]

CUSTOMER_NAMES = ["Fresh Basket Mart", "Annapurna Kirana Store", "CloudKitchen Co", "Hotel Raj Palace", "LifeLine Pharmacy",
                  "Daily Needs Supermart", "Green Leaf Grocers", "Spice Route Restaurant", "City Hospital Canteen",
                  "Sunrise General Store", "Metro Cash Corner", "Royal Caterers", "Campus Food Court", "Highway Dhaba",
                  "Neighbourhood Bazaar", "Corporate Cafeteria"]


def catalogue(n_extra: int) -> list[dict]:
    """The first n_extra generated products, interleaved so every category is represented."""
    out, n = [], 101
    for suffix, cost_f, demand_f in VERSIONS:
        for name, cat, shelf, cost, base, annual in ITEMS:
            if len(out) >= n_extra:
                return out
            code = CATEGORIES[cat][0]
            named = name.replace(" (", f"{suffix} (", 1) if " (" in name else name + suffix   # "Atta 10 kg Premium Bag" style
            out.append({"sku_id": f"SKU-{code}-{n}", "name": named, "category": cat, "shelf": shelf,
                        "cost": round(cost * cost_f), "base": base * demand_f, "annual": annual})
            n += 1
    return out


def _festival_matrix(days: list[date]) -> dict[str, np.ndarray]:
    return {f: np.array([calendar_india.in_window(f, d) for d in days], dtype=bool) for f in calendar_india.FESTIVALS}


def build(size: str, t: date, history_days: int, rng_seed: int) -> dict:
    """All extra rows for a size. Returns {table: rows}; empty for 'small'."""
    spec = SIZES[size]
    if size == "small":
        return {}
    rng = np.random.default_rng(rng_seed + 1000)
    hubs = EXTRA_HUBS[: spec["hubs"] - 2]
    hub_names = list(CORE_HUB_WEIGHTS) + [h[0] for h in hubs]
    weights = np.array(list(CORE_HUB_WEIGHTS.values()) + [h[5] for h in hubs])
    weights = weights / weights.sum()
    suppliers = EXTRA_SUPPLIERS[: spec["suppliers"] - 4]
    products = catalogue(spec["products"] - 5)

    days = [t - timedelta(days=history_days - i) for i in range(history_days)]
    fest = _festival_matrix(days)
    dow = np.array([d.weekday() for d in days])
    doy = np.array([d.timetuple().tm_yday for d in days])
    age_years = np.array([(t - d).days / 365.0 for d in days])

    rows: dict[str, list] = {k: [] for k in ("hubs", "suppliers", "skus", "supplier_catalogue", "warehouse_bins",
                                             "inventory_batches", "daily_sales", "hub_daily_sales", "hub_demand_share",
                                             "shipments", "temperature_readings", "sales_orders", "sales_order_lines",
                                             "customers", "new_products")}
    rows["hubs"] = [(h[0], h[1], h[2], h[3]) for h in hubs]
    rows["suppliers"] = [(s[0], s[1], s[2], s[3], s[4]) for s in suppliers]

    # ---- bins: every new hub gets 10 aisles; aisles 1-3 are cold rooms
    prefixes = {"Central-Hub": "CEN", "North-Hub": "NOR", **{h[0]: h[4] for h in hubs}}
    hub_aisles = {"Central-Hub": (6, {1, 2}), "North-Hub": (4, {1})}
    for h in hubs:
        hub_aisles[h[0]] = (10, {1, 2, 3})
        for a in range(1, 11):
            for r in range(1, config.RACKS_PER_AISLE + 1):
                rows["warehouse_bins"].append((f"{h[4]}-A{a}-R{r:02d}", h[0], a, r, int(a in {1, 2, 3})))
    bins_by = {}
    for hub, (aisles, cold) in hub_aisles.items():
        bins_by[(hub, True)] = [f"{prefixes[hub]}-A{a}-R{r:02d}" for a in sorted(cold) for r in range(1, config.RACKS_PER_AISLE + 1)]
        bins_by[(hub, False)] = [f"{prefixes[hub]}-A{a}-R{r:02d}" for a in range(1, aisles + 1) if a not in cold
                                 for r in range(1, config.RACKS_PER_AISLE + 1)]

    # ---- suppliers per product: specialists first, sometimes a second source
    all_sup = [("SUP-01", {"dairy", "staples", "produce"}), ("SUP-03", {"snacks", "staples", "dryfruits"}),
               ("SUP-04", {"dairy", "sweets"})] + [(s[0], s[5]) for s in suppliers]
    profiles = {"SUP-01": (0.35, 0.10, 0.20, 2), "SUP-03": (0.10, 0.25, 0.0, 2), "SUP-04": (0.08, 0.05, 0.05, 1),
                **{s[0]: s[6:10] for s in suppliers}}

    batch_no, ship_no, order_no = 2001, 5001, 1001
    special = {}
    if len(products) >= 20:
        # planted cases (ids are stable for a given size)
        special = {"spike": products[2]["sku_id"], "stopped": products[7]["sku_id"],
                   "new_a": products[-1]["sku_id"], "new_b": products[-2]["sku_id"]}

    for p in products:
        code, storage, tmin, tmax, weekly, annual, fests = CATEGORIES[p["category"]]
        amp, peak = p["annual"] or annual
        base = p["base"] * float(rng.lognormal(-0.35, 0.9))   # long tail: a few products carry most of the value
        growth = float(rng.uniform(-0.04, 0.16))
        cold = storage == "COLD"
        safety = max(2, int(round(base * 3)))
        rows["skus"].append((p["sku_id"], p["name"], p["category"], storage, tmin, tmax, p["shelf"], safety))

        # demand: level x weekday x season x festivals, gamma-Poisson noise (lumpier for slow movers)
        mean = base * (1 + growth) ** (-age_years)
        mean = mean * np.array(weekly)[dow]
        mean = mean * (1 + amp * np.cos(2 * np.pi * (doy - (peak - 0.5) * 30.4) / 365.25))
        for f, up in fests.items():
            mean = np.where(fest[f], mean * up, mean)
        k = 12.0 if base >= 6 else 5.0 if base >= 2 else 2.0
        units = rng.poisson(rng.gamma(k, mean / k)).astype(int)
        start_i = 0
        if p["sku_id"] in (special.get("new_a"), special.get("new_b")):
            start_i = history_days - 21
            ramp = np.clip(np.arange(21) / 10, 0.3, 1.0)
            units[start_i:] = rng.poisson(mean[start_i:] * ramp * 1.4)
            units[:start_i] = 0
        if p["sku_id"] == special.get("spike"):
            units[-3] = int(units[-3] * 6 + 40)
        if p["sku_id"] == special.get("stopped"):
            units[-5:] = 0
        for i in range(start_i, history_days):
            rows["daily_sales"].append((p["sku_id"], days[i].isoformat(), int(units[i])))

        # hub split: each product's mix differs a little from the network mix and drifts over time
        then = rng.dirichlet(weights * 60)
        now = rng.dirichlet(weights * 60)
        for h, s in zip(hub_names, (then + now) / 2):
            rows["hub_demand_share"].append((p["sku_id"], h, round(float(s), 4)))
        split_days = min(182, history_days - start_i)
        for i in range(history_days - split_days, history_days):
            prog = 1 - (history_days - i) / split_days
            share = then + (now - then) * prog
            left, rest = int(units[i]), 1.0
            for j, h in enumerate(hub_names):
                if j == len(hub_names) - 1:
                    n = left
                else:
                    n = int(rng.binomial(left, min(1.0, share[j] / rest))) if left else 0
                    rest -= share[j]
                left -= n
                rows["hub_daily_sales"].append((p["sku_id"], h, days[i].isoformat(), n))

        # suppliers: one or two who make this category
        makers = [s for s, cats in all_sup if p["category"] in cats] or [all_sup[0][0]]
        chosen = list(rng.choice(makers, size=min(len(makers), 1 + int(rng.random() < 0.35)), replace=False))
        lines = []
        for sup in chosen:
            lead = int(rng.integers(2, 7)) if not p["category"] == "produce" else int(rng.integers(1, 3))
            cost = round(p["cost"] * float(rng.uniform(0.95, 1.08)), 0)
            moq = max(5, int(round(base * float(rng.uniform(2, 6)) / 5) * 5))
            rows["supplier_catalogue"].append((sup, p["sku_id"], cost, moq, lead))
            lines.append((sup, lead, moq))

        # stock in each hub, as 1-3 batches
        recent = float(units[-28:].mean()) if units[-28:].sum() else base
        share_now = now
        for h, sh in zip(hub_names, share_now):
            d = recent * sh
            if d < 0.05:
                continue
            target = float(rng.uniform(6, 24))
            if rng.random() < 0.08:
                target = float(rng.uniform(0.5, 3.0))      # running low in this hub
            target = min(target, p["shelf"] * 0.7)
            qty = int(round(d * target))
            if qty <= 0:
                continue
            n_b = 1 if qty < 10 else int(rng.integers(1, 4))
            parts = np.maximum(1, (rng.dirichlet(np.ones(n_b)) * qty).astype(int))
            pool = bins_by[(h, cold)]
            for q in parts:
                age = int(rng.integers(0, max(1, int(p["shelf"] * 0.5))))
                received = t - timedelta(days=age)
                expiry = received + timedelta(days=p["shelf"])
                if rng.random() < 0.04 and p["shelf"] > 6:   # a batch close to expiry
                    expiry = t + timedelta(days=int(rng.integers(1, 6)))
                    received = expiry - timedelta(days=p["shelf"])
                if expiry <= t:
                    expiry = t + timedelta(days=1)
                    received = min(received, expiry - timedelta(days=1))
                rows["inventory_batches"].append((f"BAT-{batch_no}", p["sku_id"], pool[int(rng.integers(0, len(pool)))],
                                                  int(q), received.isoformat(), expiry.isoformat()))
                batch_no += 1

        # deliveries in the last six months, and sometimes a truck on its way now
        for sup, lead, moq in lines:
            p_late, p_short, p_exc, late_extra = profiles[sup]
            day = t - timedelta(days=180) + timedelta(days=int(rng.integers(0, 14)))
            while day < t - timedelta(days=8):
                hub = hub_names[int(rng.choice(len(hub_names), p=share_now))]
                qty = int(moq * rng.integers(2, 5))
                expected = day + timedelta(days=lead)
                late = int(rng.integers(1, late_extra + 1)) if rng.random() < p_late else 0
                actual = expected + timedelta(days=late)
                received = qty if rng.random() >= p_short else int(qty * rng.uniform(0.82, 0.97))
                sid = f"SHP-{ship_no}"
                ship_no += 1
                rows["shipments"].append((sid, sup, p["sku_id"], hub, qty, received, day.isoformat(),
                                          expected.isoformat(), actual.isoformat(), "DELIVERED"))
                if cold:
                    rows["temperature_readings"] += _readings(sid, datetime.combine(day, time(6, 0)),
                                                              datetime.combine(actual, time(9, 0)), tmin, tmax, rng,
                                                              p_exc)
                day += timedelta(days=int(rng.integers(14, 28)))
            if rng.random() < 0.18:
                hub = hub_names[int(rng.choice(len(hub_names), p=share_now))]
                sent = t - timedelta(days=int(rng.integers(0, lead)))
                sid = f"SHP-{ship_no}"
                ship_no += 1
                rows["shipments"].append((sid, sup, p["sku_id"], hub, int(moq * rng.integers(2, 4)), None,
                                          sent.isoformat(), (sent + timedelta(days=lead)).isoformat(), None, "IN_TRANSIT"))
                if cold:
                    rows["temperature_readings"] += _readings(sid, datetime.combine(sent, time(6, 0)),
                                                              datetime.combine(t, time(8, 0)), tmin, tmax, rng, p_exc / 2)

    # ---- new products borrow from the most similar established product (same item, else same category)
    import difflib
    new_ids = {special.get("new_a"), special.get("new_b")}
    for key in ("new_a", "new_b"):
        sku = special.get(key)
        if sku:
            p = next(x for x in products if x["sku_id"] == sku)
            base = p["name"].replace(" Premium", "").replace(" Economy", "").lower()
            pool = [x for x in products if x["sku_id"] not in new_ids]
            like = max(pool, key=lambda x: (x["category"] == p["category"],
                                            difflib.SequenceMatcher(None, base, x["name"].lower()).ratio()))["sku_id"]
            rows["new_products"].append((sku, like, 0.6, (t - timedelta(days=21)).isoformat(), "Seed data"))

    # ---- customers and today's open orders in every hub
    cities = {"Central-Hub": "Nagpur", "North-Hub": "Gurugram", **{h[0]: h[1] for h in hubs}}
    stock_by_hub: dict[str, list[str]] = {}
    hub_of_bin = {b[0]: b[1] for b in rows["warehouse_bins"]}
    for b in rows["inventory_batches"]:
        hub = hub_of_bin.get(b[2]) or ("Central-Hub" if b[2].startswith("CEN") else "North-Hub")
        stock_by_hub.setdefault(hub, []).append(b[1])
    c_no = 101
    for h in hub_names:
        for name in rng.choice(CUSTOMER_NAMES, size=4, replace=False):
            rows["customers"].append((f"CUS-{c_no}", f"{name} ({cities[h]})", h, cities[h],
                                      f"+91 9{int(rng.integers(100000000, 999999999))}",
                                      "Hospital" if "Hospital" in name or "Pharmacy" in name else
                                      "Restaurant" if any(w in name for w in ("Kitchen", "Hotel", "Restaurant", "Caterers", "Dhaba", "Cafeteria", "Court"))
                                      else "Retail"))
            c_no += 1
        if h in ("Central-Hub", "North-Hub"):
            continue
        skus_here = sorted(set(stock_by_hub.get(h, [])))
        hub_customers = [c[1] for c in rows["customers"] if c[2] == h]
        for _ in range(3):
            if len(skus_here) < 2:
                break
            oid = f"ORD-{order_no}"
            order_no += 1
            rows["sales_orders"].append((oid, h, hub_customers[int(rng.integers(0, len(hub_customers)))],
                                         t.isoformat(), "PENDING"))
            for ln, sku in enumerate(rng.choice(skus_here, size=min(len(skus_here), int(rng.integers(2, 5))), replace=False), 1):
                rows["sales_order_lines"].append((oid, ln, str(sku), int(rng.integers(2, 12))))
    return rows


def _readings(sid: str, start: datetime, end: datetime, lo: float, hi: float, rng: np.random.Generator,
              p_exc: float) -> list[tuple]:
    step = timedelta(minutes=config.TELEMETRY_INTERVAL_MINUTES)
    n = int((end - start) / step) + 1
    centre = (lo + hi) / 2
    temps = np.clip(centre + rng.normal(0, 0.35, n), lo + 0.3, hi - 0.3)
    if n > 10 and rng.random() < p_exc:
        first, length = int(rng.integers(0, n - 9)), int(rng.integers(2, 9))
        peak = hi + float(rng.uniform(0.8, 4.0))
        for i in range(first, first + length):
            pos = (i - first + 0.5) / length
            temps[i] = hi + 0.2 + (peak - hi - 0.2) * math.sin(math.pi * pos)
    return [(sid, (start + step * i).isoformat(timespec="minutes"), round(float(v), 2)) for i, v in enumerate(temps)]
