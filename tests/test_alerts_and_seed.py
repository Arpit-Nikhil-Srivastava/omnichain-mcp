from omnichain.services.alerts import SEVERITY_ORDER, control_tower_snapshot


def test_alerts_sorted_and_contain_planted_issues(conn):
    snap = control_tower_snapshot(conn)
    sev = [SEVERITY_ORDER[a["severity"]] for a in snap["alerts"]]
    assert sev == sorted(sev)
    found = {(a["type"], a["ref"]) for a in snap["alerts"]}
    assert ("COLD_CHAIN_EXCURSION", "SHP-501") in found
    assert ("SHIPMENT_OVERDUE", "SHP-501") in found
    assert ("COLD_CHAIN_BLIP", "SHP-506") in found
    assert ("BELOW_SAFETY_STOCK", "SKU-PHARMA-09") in found
    assert ("PROJECTED_STOCKOUT", "SKU-SNACK-07") in found
    assert ("TRANSFER_SUGGESTED", "SKU-PANEER-03") in found
    assert ("NEAR_EXPIRY", "BAT-101") in found
    assert snap["pending_sales_orders_by_hub"] == {"Central-Hub": 4, "North-Hub": 1}


def test_seed_keeps_cold_products_in_cold_bins(conn):
    bad = conn.execute(
        """SELECT COUNT(*) FROM inventory_batches b JOIN skus s USING (sku_id) JOIN warehouse_bins w USING (bin_id)
           WHERE s.storage = 'COLD' AND w.is_cold_storage = 0"""
    ).fetchone()[0]
    assert bad == 0


def test_delivered_shipments_are_consistent(conn):
    rows = conn.execute("SELECT * FROM shipments WHERE status = 'DELIVERED'").fetchall()
    assert rows
    assert all(r["actual_arrival"] >= r["dispatched_on"] and r["qty_received"] <= r["qty_ordered"] for r in rows)
