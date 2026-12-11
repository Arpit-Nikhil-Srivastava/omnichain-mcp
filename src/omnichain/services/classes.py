"""ABC-XYZ product classes: which products matter most, and which are hard to forecast.

ABC (value): products sorted by the value they moved in the last 26 weeks
(units sold x cost). A = the products that make up the first 80% of value,
B = the next 15%, C = the last 5%. Typically 20% of products are A.

XYZ (predictability): coefficient of variation (spread / average) of weekly
sales over the same 26 weeks. X = steady (CV up to 0.25), Y = variable (up
to 0.5), Z = erratic (above 0.5, or no sales in many weeks).

Why it matters: buffers. Running out of an A product costs far more than
running out of a C product, so with USE_CLASS_SERVICE_LEVELS on the in-stock
target is raised for A (+CLASS_A_EXTRA_PCT) and lowered for C (-CLASS_C_LESS_PCT)
around SERVICE_LEVEL_PCT. Same money, spent where it protects the most sales.
"""

from __future__ import annotations

import sqlite3
from datetime import timedelta

import numpy as np

from omnichain import config

WEEKS = 26
A_CUT, B_CUT = 0.80, 0.95
X_CUT, Y_CUT = 0.25, 0.50

ADVICE = {
    "AX": "Most valuable and steady: automate reordering, keep tight buffers.",
    "AY": "Valuable, some swings: review the forecast every week.",
    "AZ": "Valuable but erratic: talk to the biggest customers, plan with them.",
    "BX": "Steady: automate reordering.",
    "BY": "Normal care: weekly plan is enough.",
    "BZ": "Erratic: keep a little more buffer or order to customer demand.",
    "CX": "Low value, steady: order in bigger, less frequent lots.",
    "CY": "Low value: review monthly.",
    "CZ": "Low value and erratic: consider ordering only against customer orders, or delisting.",
}


def product_classes(conn: sqlite3.Connection) -> dict:
    from omnichain.cache import memo, state_key
    return memo("classes", state_key(), lambda: _product_classes(conn))


def _product_classes(conn: sqlite3.Connection) -> dict:
    today = config.today()
    start = today - timedelta(days=7 * WEEKS)
    cost = {r[0]: r[1] for r in conn.execute("SELECT sku_id, MIN(unit_cost_inr) FROM supplier_catalogue GROUP BY sku_id")}
    skus = {r[0]: dict(r) for r in conn.execute("SELECT sku_id, sku_name, category FROM skus")}
    weekly: dict[str, np.ndarray] = {s: np.zeros(WEEKS) for s in skus}
    for sku, day, units in conn.execute(
            "SELECT sku_id, sale_date, units FROM daily_sales WHERE sale_date >= ? AND sale_date < ?",
            (start.isoformat(), today.isoformat())):
        if sku in weekly:
            w = (date_of(day) - start).days // 7
            if 0 <= w < WEEKS:
                weekly[sku][w] += units
    rows = []
    for sku, w in weekly.items():
        units = float(w.sum())
        value = units * cost.get(sku, 0.0)
        sold_weeks = w[w > 0]
        cv = float(np.std(w, ddof=1) / np.mean(w)) if np.mean(w) > 0 else None
        rows.append({"sku_id": sku, "sku_name": skus[sku]["sku_name"], "category": skus[sku]["category"],
                     "units_26w": int(units), "value_26w_inr": round(value), "weekly_avg": round(units / WEEKS, 1),
                     "cv": round(cv, 2) if cv is not None else None, "weeks_with_sales": int(len(sold_weeks))})
    total = sum(r["value_26w_inr"] for r in rows) or 1
    cum = 0.0
    for i, r in enumerate(sorted(rows, key=lambda r: -r["value_26w_inr"])):
        share = r["value_26w_inr"] / total
        r["value_share_pct"] = round(100 * share, 2)
        cum += share                       # running share of value, this product included
        r["abc"] = "A" if i == 0 or cum <= A_CUT + 1e-9 else "B" if cum <= B_CUT + 1e-9 else "C"
        cv = r["cv"]
        r["xyz"] = "Z" if cv is None or r["weeks_with_sales"] < WEEKS * 0.6 or cv > Y_CUT else "Y" if cv > X_CUT else "X"
        r["cls"] = r["abc"] + r["xyz"]
        r["advice"] = ADVICE[r["cls"]]
        r["service_level_pct"] = class_service_level(r["abc"])
    rows.sort(key=lambda r: (r["abc"], r["xyz"], -r["value_26w_inr"]))
    matrix = {}
    for a in "ABC":
        for x in "XYZ":
            sel = [r for r in rows if r["cls"] == a + x]
            matrix[a + x] = {"products": len(sel), "value_share_pct": round(sum(r["value_share_pct"] for r in sel), 1),
                             "advice": ADVICE[a + x]}
    return {"as_of": today.isoformat(), "weeks": WEEKS, "products": rows, "matrix": matrix,
            "use_class_service_levels": bool(config.rule("USE_CLASS_SERVICE_LEVELS")),
            "targets": {a: class_service_level(a) for a in "ABC"},
            "rules": (f"A = first {A_CUT:.0%} of value moved in {WEEKS} weeks, B = next {B_CUT - A_CUT:.0%}, C = the rest. "
                      f"X: weekly sales vary by up to {X_CUT:.0%} of the average, Y: up to {Y_CUT:.0%}, Z: more, "
                      "or no sales in many weeks.")}


def date_of(iso: str):
    from datetime import date
    return date.fromisoformat(iso)


def class_service_level(abc: str) -> float:
    base = float(config.rule("SERVICE_LEVEL_PCT"))
    if not config.rule("USE_CLASS_SERVICE_LEVELS"):
        return base
    if abc == "A":
        return min(99.5, base + float(config.rule("CLASS_A_EXTRA_PCT")))
    if abc == "C":
        return max(80.0, base - float(config.rule("CLASS_C_LESS_PCT")))
    return base


def class_of(conn: sqlite3.Connection, sku_id: str) -> dict | None:
    from omnichain.cache import memo, state_key
    by_sku = memo("class_map", state_key(), lambda: {r["sku_id"]: r for r in product_classes(conn)["products"]},
                  copy_result=False)
    r = by_sku.get(sku_id)
    return dict(r) if r else None
