"""Near-expiry clearance: hub-by-hub expiry risk and the three ways to save stock."""

import pytest

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.clearance import clearance_plan
from omnichain.services.settings import update_rules


def _batches(plan):
    return {b["batch_id"]: b for p in plan["products"] for b in p["batches_at_risk"]}


def test_planted_yogurt_batches_get_three_different_plans(conn):
    b = _batches(clearance_plan(conn))
    assert set(b) == {"BAT-101", "BAT-113", "BAT-115"}
    # Nagpur: a discount clears the whole surplus and still makes money
    assert b["BAT-101"]["recommended"]["type"] == "DISCOUNT"
    assert b["BAT-101"]["recommended"]["units_still_left"] == 0
    assert b["BAT-101"]["recommended"]["extra_revenue_inr"] > 0
    # Gurugram, 9 days left: Nagpur can sell it, so moving beats discounting
    assert b["BAT-113"]["recommended"]["type"] == "TRANSFER"
    assert b["BAT-113"]["recommended"]["to_city"] == "Nagpur"
    assert {o["type"] for o in b["BAT-113"]["options"]} == {"TRANSFER", "DISCOUNT"}
    # Gurugram, 2 days left: too late to move; discount part, donate the rest
    assert all(o["type"] != "TRANSFER" for o in b["BAT-115"]["options"])
    assert b["BAT-115"]["then"]["type"] == "DONATE" and b["BAT-115"]["then"]["units"] >= 1


def test_every_option_beats_doing_nothing(conn):
    for b in _batches(clearance_plan(conn)).values():
        for o in b["options"]:
            assert o["extra_revenue_inr"] > 0 and o["units_cleared"] >= 1
        assert b["units_at_risk"] <= b["qty"]


def test_totals_add_up(conn):
    plan = clearance_plan(conn)
    b = _batches(plan).values()
    assert plan["totals"]["units_at_risk"] == sum(x["units_at_risk"] for x in b)
    assert plan["totals"]["recoverable_inr"] == sum(x["recommended"]["extra_revenue_inr"] for x in b)


def test_medicines_are_never_discounted_or_donated(conn):
    conn.execute("UPDATE inventory_batches SET expiry_date = ? WHERE batch_id = 'BAT-103'", ("2026-12-12",))
    conn.commit()
    plan = clearance_plan(conn, "SKU-PHARMA-09")
    batch = plan["products"][0]["batches_at_risk"][0]
    assert plan["products"][0]["is_medicine"]
    assert all(o["type"] == "TRANSFER" for o in batch["options"])
    kinds = {batch["recommended"]["type"], (batch["then"] or {}).get("type")}
    assert "DISCOUNT" not in kinds and "DONATE" not in kinds
    assert "SUPPLIER_RETURN" in kinds


def test_expired_stock_on_shelf_is_listed(conn):
    conn.execute("UPDATE inventory_batches SET expiry_date = '2026-12-08' WHERE batch_id = 'BAT-105'")
    conn.commit()
    plan = clearance_plan(conn, "SKU-SNACK-07")
    assert plan["products"][0]["expired_on_shelf"][0]["batch_id"] == "BAT-105"
    assert plan["totals"]["expired_units_on_shelf"] == 25


def test_settings_change_the_plan(conn):
    before = _batches(clearance_plan(conn))["BAT-101"]["recommended"]
    update_rules({"CLEARANCE_MAX_DISCOUNT_PCT": 10}, by="Arpit")
    after = _batches(clearance_plan(conn))["BAT-101"]["recommended"]
    assert config.CLEARANCE_MAX_DISCOUNT_PCT == 10
    assert before["discount_pct"] > 10
    assert after["type"] != "DISCOUNT" or after["discount_pct"] == 10


def test_unknown_sku(conn):
    with pytest.raises(OmniChainError, match="not found"):
        clearance_plan(conn, "SKU-NOPE")


def test_waste_alert_points_to_clearance(conn):
    from omnichain.services.alerts import control_tower_snapshot
    waste = [a for a in control_tower_snapshot(conn)["alerts"] if a["type"] == "PROJECTED_WASTE"]
    assert [a["ref"] for a in waste] == ["SKU-DAIRY-01"]
    assert waste[0]["severity"] == "HIGH"           # a batch expires in 2 days: act today
    assert "clearance plan recovers" in waste[0]["detail"]
