"""Things people do on the dashboard: handle issues, receive shipments, order, approve with changes, pick."""

import pytest
from starlette.testclient import TestClient

from omnichain.dashboard.app import create_app
from omnichain.services import OmniChainError
from omnichain.services.activity import read_events
from omnichain.services.procurement import decide, draft_purchase_order, undo_decision
from omnichain.services.receiving import record_arrival
from omnichain.services.picking import confirm_picked, list_pending_orders
from omnichain.services import tasks


@pytest.fixture
def client():
    return TestClient(create_app())


# ---- handled / snoozed issues -------------------------------------------------
def test_handle_hides_issue_for_today_and_is_logged(client):
    cards = client.get("/api/overview").json()["cards"]
    key = next(c["key"] for c in cards if c["type"] == "SHIPMENT_OVERDUE")
    r = client.post("/api/handled", json={"key": key, "kind": "handled", "by": "Arpit", "note": "Called transporter",
                                          "title": "Yogurt late"})
    assert r.status_code == 200
    d = client.get("/api/overview").json()
    card = next(c for c in d["cards"] if c["key"] == key)
    assert card["handled"]["by"] == "Arpit"
    assert d["open_summary"]["HIGH"] == d["summary"]["HIGH"] - 1
    assert read_events(1)[0]["kind"] == "issue_handled"
    assert client.post("/api/handled/undo", json={"key": key, "by": "Arpit"}).status_code == 200
    assert not next(c for c in client.get("/api/overview").json()["cards"] if c["key"] == key)["handled"]


def test_snooze_rules(today):
    with pytest.raises(OmniChainError, match="between tomorrow"):
        tasks.mark("X:1", "snoozed", "Arpit", until=today.isoformat())
    with pytest.raises(OmniChainError, match="name"):
        tasks.mark("X:1", "handled", " ")
    tasks.mark("X:1", "snoozed", "Arpit", until="2026-12-12")
    assert "X:1" in tasks.active()


# ---- receiving ------------------------------------------------------------------
def test_receive_accept_puts_stock_in_a_cold_bin(conn):
    out = record_arrival(conn, "SHP-505", 118, "ACCEPT", "Ravi")
    assert out["short_by"] == 2 and out["batch"]["qty"] == 118
    b = conn.execute("SELECT b.*, w.is_cold_storage, w.hub_name FROM inventory_batches b JOIN warehouse_bins w USING (bin_id) "
                     "WHERE batch_id = ?", (out["batch"]["batch_id"],)).fetchone()
    assert b["is_cold_storage"] == 1 and b["hub_name"] == "Central-Hub"
    s = conn.execute("SELECT status, qty_received FROM shipments WHERE shipment_id = 'SHP-505'").fetchone()
    assert tuple(s) == ("DELIVERED", 118)
    with pytest.raises(OmniChainError, match="already received"):
        record_arrival(conn, "SHP-505", 1, "ACCEPT", "Ravi")


def test_spoiled_lot_needs_a_written_release_to_accept(conn):
    with pytest.raises(OmniChainError, match="QA"):
        record_arrival(conn, "SHP-501", 200, "ACCEPT", "Ravi")
    out = record_arrival(conn, "SHP-501", 200, "QUARANTINE", "Ravi")
    assert out["batch"] is None


def test_receive_validation(conn):
    with pytest.raises(OmniChainError, match="0 to"):
        record_arrival(conn, "SHP-505", 999, "ACCEPT", "Ravi")
    with pytest.raises(OmniChainError, match="accept"):
        record_arrival(conn, "SHP-505", 10, "MAYBE", "Ravi")


def test_receive_api(client):
    r = client.post("/api/shipments/SHP-502/receive", json={"qty": "30", "outcome": "ACCEPT", "by": "Meena"})
    assert r.status_code == 200 and r.json()["batch"]["batch_id"].startswith("BAT-")


# ---- purchasing by people ------------------------------------------------------
def test_person_can_draft_with_same_guardrails(conn, client):
    r = client.post("/api/purchase-orders", json={"supplier_id": "SUP-04", "sku_id": "SKU-PANEER-03", "quantity": 25,
                                                   "reason": "Paneer for Gurugram customers", "by": "Arpit"})
    assert r.status_code == 200 and r.json()["po"]["requested_by"] == "Arpit"
    assert read_events(1)[0]["actor"] == "Arpit"
    bad = client.post("/api/purchase-orders", json={"supplier_id": "SUP-04", "sku_id": "SKU-PANEER-03", "quantity": 5,
                                                     "reason": "Paneer for Gurugram customers", "by": "Arpit"})
    assert bad.status_code == 400 and "minimum order" in bad.json()["error"]
    opts = client.get("/api/suppliers-for/SKU-PANEER-03").json()["options"]
    assert {o["supplier_id"] for o in opts} == {"SUP-01", "SUP-04"}


def test_approver_changes_quantity_and_undo_restores_it(conn):
    po = draft_purchase_order(conn, "SUP-01", "SKU-DAIRY-01", 60, "Replace quarantined SHP-501 yogurt")["po"]
    assert po["approval"]["required_level"] == "MANAGER"
    with pytest.raises(OmniChainError, match="minimum order"):
        decide(po["po_number"], True, "Arpit", quantity=10, conn=conn)
    out = decide(po["po_number"], True, "Arpit", quantity=120, conn=conn)
    assert out["line_item"]["quantity"] == 120 and out["approval"]["required_level"] == "DIRECTOR"
    assert "quantity changed from 60 to 120" in read_events(1)[0]["summary"]
    back = undo_decision(po["po_number"], "Arpit")
    assert back["line_item"]["quantity"] == 60 and back["approval"]["required_level"] == "MANAGER"


def test_pending_po_shows_decision_context(conn, client):
    draft_purchase_order(conn, "SUP-03", "SKU-SNACK-07", 167, "Makhana runs out before any delivery")
    d = next(x for x in client.get("/api/purchase-orders").json()["drafts"] if x["sku_id"] == "SKU-SNACK-07")
    assert d["context"]["stockout_date"] == "2026-12-14" and d["context"]["arrives_after_stockout"] is True
    assert d["moq_units"] == 30


# ---- picking ------------------------------------------------------------------------
def test_confirm_picked_takes_stock_and_closes_orders(conn):
    before = conn.execute("SELECT SUM(quantity_on_hand) FROM inventory_batches").fetchone()[0]
    out = confirm_picked(conn, ["ORD-901"], "Suresh")
    after = conn.execute("SELECT SUM(quantity_on_hand) FROM inventory_batches").fetchone()[0]
    assert out["picked_orders"] == ["ORD-901"] and before - after == out["units_taken"] == 30
    assert "ORD-901" not in list_pending_orders(conn)["order_ids"]
    with pytest.raises(OmniChainError):
        confirm_picked(conn, ["ORD-901"], "Suresh")


def test_picked_api_needs_name(client):
    assert client.post("/api/warehouse/picked", json={"orders": ["ORD-902"], "by": ""}).status_code == 400
