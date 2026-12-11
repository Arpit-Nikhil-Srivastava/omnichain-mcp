import pytest

from omnichain.services import OmniChainError
from omnichain.services.suppliers import compare_suppliers, supplier_scorecard


def test_unreliable_supplier_gets_low_grade_and_lists_failures(conn):
    card = supplier_scorecard(conn, "SUP-01")
    assert card["grade"] == "C"
    assert card["otif_pct"] < card["on_time_pct"] or card["otif_pct"] < card["in_full_pct"]
    shp504 = next(f for f in card["recent_failures"] if f["shipment_id"] == "SHP-504")
    assert any("late" in i for i in shp504["issues"])
    assert any("short 20 units" in i for i in shp504["issues"])


def test_otif_requires_both_on_time_and_in_full(conn):
    card = supplier_scorecard(conn, "SUP-03")  # profile: often short-ships
    assert card["otif_pct"] <= min(card["on_time_pct"], card["in_full_pct"])
    assert card["in_full_pct"] < card["on_time_pct"]
    assert card["cold_chain_compliance_pct"] is None  # ambient-only supplier


def test_reliable_supplier_grade_a(conn):
    assert supplier_scorecard(conn, "SUP-02")["grade"] == "A"


def test_in_transit_shipments_are_open_not_scored(conn):
    card = supplier_scorecard(conn, "SUP-01")
    open_ids = [s["shipment_id"] for s in card["open_shipments"]]
    assert "SHP-501" in open_ids
    assert all(f["shipment_id"] != "SHP-501" for f in card["recent_failures"])


def test_unknown_supplier_raises(conn):
    with pytest.raises(OmniChainError, match="not found"):
        supplier_scorecard(conn, "SUP-99")


def test_compare_prefers_reliable_dairy_supplier_over_cheaper_one(conn):
    res = compare_suppliers(conn, "SKU-DAIRY-01")
    assert res["recommended_supplier_id"] == "SUP-04"
    cheapest = min(res["options"], key=lambda o: o["unit_cost_inr"])
    assert cheapest["supplier_id"] == "SUP-01"
