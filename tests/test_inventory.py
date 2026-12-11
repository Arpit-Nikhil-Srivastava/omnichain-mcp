import pytest

from omnichain.services import OmniChainError
from omnichain.services.inventory import forecast_stockout_and_expiry


def test_fefo_sequence_is_sorted_by_expiry(conn):
    res = forecast_stockout_and_expiry(conn, "SKU-DAIRY-01")
    expiries = [b["expiry_date"] for b in res["fefo_sequence"]]
    assert expiries == sorted(expiries)
    assert res["fefo_sequence"][0]["lot"] == "BAT-107"


def test_near_expiry_batch_projects_waste(conn):
    res = forecast_stockout_and_expiry(conn, "SKU-DAIRY-01")
    bat101 = next(b for b in res["fefo_sequence"] if b["lot"] == "BAT-101")
    assert bat101["spoilage_risk"] is True
    assert 0 < bat101["projected_waste_units"] < bat101["qty"]
    assert bat101["projected_sold"] + bat101["projected_waste_units"] == pytest.approx(bat101["qty"])


def test_quarantined_inbound_is_excluded_clean_inbound_counted(conn):
    res = forecast_stockout_and_expiry(conn, "SKU-DAIRY-01")
    assert [x["shipment_id"] for x in res["stock"]["inbound_excluded"]] == ["SHP-501"]
    assert [x["shipment"] for x in res["stock"]["inbound_counted"]] == ["SHP-505"]


def test_ignoring_inbound_brings_stockout_forward(conn):
    with_in = forecast_stockout_and_expiry(conn, "SKU-PHARMA-09")["projection"]["days_until_stockout"]
    without = forecast_stockout_and_expiry(conn, "SKU-PHARMA-09", include_inbound=False)["projection"]["days_until_stockout"]
    assert without < with_in


def test_higher_demand_never_delays_stockout(conn):
    base = forecast_stockout_and_expiry(conn, "SKU-DAIRY-01")["projection"]["days_until_stockout"]
    surge = forecast_stockout_and_expiry(conn, "SKU-DAIRY-01", demand_multiplier=2.0)["projection"]["days_until_stockout"]
    assert surge <= base


def test_snack_is_critical_with_order_at_least_moq(conn):
    res = forecast_stockout_and_expiry(conn, "SKU-SNACK-07")
    r = res["replenishment"]
    assert r["urgency"] == "CRITICAL"
    assert r["suggested_order_qty"] >= r["recommended_supplier"]["moq_units"]


def test_uses_trained_model(conn):
    assert forecast_stockout_and_expiry(conn, "SKU-GRAIN-04")["demand_forecast"]["method"] == "ml_model"


@pytest.mark.parametrize("mult", [0, -1, 6])
def test_invalid_multiplier(conn, mult):
    with pytest.raises(OmniChainError):
        forecast_stockout_and_expiry(conn, "SKU-DAIRY-01", demand_multiplier=mult)


def test_unknown_sku(conn):
    with pytest.raises(OmniChainError, match="Known SKUs"):
        forecast_stockout_and_expiry(conn, "SKU-NOPE")
