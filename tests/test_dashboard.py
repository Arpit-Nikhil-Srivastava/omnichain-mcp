"""Dashboard API: every page loads, alerts read as plain English, approvals work."""

import pytest
from starlette.testclient import TestClient

from omnichain.dashboard.app import create_app
from omnichain.services.procurement import draft_purchase_order


@pytest.fixture
def client():
    return TestClient(create_app())


def test_page_and_static_files_load(client):
    assert "OmniChain" in client.get("/").text
    for f in ("app.js", "styles.css"):
        assert client.get(f"/static/{f}").status_code == 200


def test_overview_has_plain_english_cards(client):
    d = client.get("/api/overview").json()
    titles = [c["title"] for c in d["cards"]]
    assert "Organic Greek Yogurt shipment got too warm" in titles
    assert any(t.startswith("Roasted Makhana Bulk Box will run out on") for t in titles)
    assert all("SKU-" not in t for t in titles)              # no raw IDs in headlines
    assert d["cards"][0]["level"] == "Act now"
    assert d["in_transit"] == 3


@pytest.mark.parametrize("url", ["/api/shipments", "/api/inventory", "/api/warehouse", "/api/suppliers", "/api/purchase-orders"])
def test_list_endpoints(client, url):
    assert client.get(url).status_code == 200


def test_shipment_detail_has_temperature_series(client):
    d = client.get("/api/shipments/SHP-501").json()
    assert d["cold_chain"]["verdict"] == "QUARANTINE"
    assert max(r["c"] for r in d["readings"]) == pytest.approx(8.4, abs=0.05)
    assert client.get("/api/shipments/SHP-000").status_code == 404


def test_inventory_detail_has_history_and_forecast(client):
    d = client.get("/api/inventory/SKU-SNACK-07").json()
    assert len(d["history"]) >= 50 and len(d["forecast"]) == 28
    assert client.get("/api/inventory/SKU-NOPE").status_code == 404


def test_warehouse_filters_orders(client):
    all_orders = client.get("/api/warehouse").json()
    assert {r["hub"] for r in all_orders["plan"]["routes"]} == {"Central-Hub", "North-Hub"}
    one = client.get("/api/warehouse?orders=ORD-901").json()
    assert one["plan"]["routes"][0]["orders"] == ["ORD-901"]
    assert one["layout"]["Central-Hub"]["cold_aisles"] == [1, 2]


def test_approve_and_reject_from_dashboard(client, conn):
    po = draft_purchase_order(conn, "SUP-02", "SKU-PHARMA-09", 49, "Insulin below safety stock")["po"]["po_number"]
    assert client.post(f"/api/purchase-orders/{po}/decision", json={"decision": "approve", "by": ""}).status_code == 400
    ok = client.post(f"/api/purchase-orders/{po}/decision", json={"decision": "approve", "by": "Arpit", "comment": "urgent"})
    assert ok.status_code == 200 and ok.json()["po"]["status"] == "APPROVED"
    again = client.post(f"/api/purchase-orders/{po}/decision", json={"decision": "reject", "by": "Arpit",
                                                                                  "comment": "changed mind"})
    assert again.status_code == 400 and "already APPROVED" in again.json()["error"]
    listed = client.get("/api/purchase-orders").json()["drafts"][0]
    assert listed["comment"] == "urgent" and listed["sku_name"].startswith("Insulin")


def test_bad_decision_value(client, conn):
    po = draft_purchase_order(conn, "SUP-02", "SKU-PHARMA-09", 49, "Insulin below safety stock")["po"]["po_number"]
    assert client.post(f"/api/purchase-orders/{po}/decision", json={"decision": "maybe", "by": "A"}).status_code == 400


def test_hindi_cards(client):
    cards = client.get("/api/overview?lang=hi").json()["cards"]
    assert cards[0]["level"] == "अभी करें"
    assert any("भेजें" in c["title"] for c in cards)                 # transfer suggestion in Hindi
    assert all("SKU-" not in c["title"] for c in cards)


def test_shipment_actions_translate(client):
    acts = client.get("/api/shipments/SHP-501?lang=hi").json()["recommended_actions"]
    assert any("क्वारंटीन" in a for a in acts)
    acts_en = client.get("/api/shipments/SHP-501").json()["recommended_actions"]
    assert not any("day(s)" in a for a in acts_en)


def test_whatif_more_demand_means_more_risk(client):
    base = client.get("/api/whatif?mult=1").json()["totals"]
    rush = client.get("/api/whatif?mult=1.6").json()["totals"]
    assert rush["at_risk"] >= base["at_risk"] and rush["scenario_order_value"] >= base["scenario_order_value"]
    one = client.get("/api/whatif?mult=2&sku=SKU-GRAIN-04").json()
    assert {r["sku_id"]: r["multiplier"] for r in one["rows"]}["SKU-DAIRY-01"] == 1.0
    assert client.get("/api/whatif?mult=abc").status_code == 400


def test_routes_and_weather(client):
    d = client.get("/api/routes").json()
    assert len(d["hubs"]) == 2 and d["shipments"]
    assert all(0 < s["progress"] <= 1 for s in d["shipments"])
    assert "SHP-502" in client.get("/api/routes/weather").json()


def test_inventory_detail_has_hub_balance(client):
    d = client.get("/api/inventory/SKU-PANEER-03").json()
    assert {h["hub"] for h in d["hubs"]} == {"Central-Hub", "North-Hub"}
    assert d["transfers"][0]["to_hub"] == "North-Hub"


def test_activity_report_and_pulse(client, conn):
    p1 = client.get("/api/pulse").json()
    po = draft_purchase_order(conn, "SUP-02", "SKU-PHARMA-09", 49, "Insulin below safety stock")["po"]["po_number"]
    p2 = client.get("/api/pulse").json()
    assert p2["fingerprint"] != p1["fingerprint"] and p2["pending_pos"] == p1["pending_pos"] + 1
    client.post(f"/api/purchase-orders/{po}/decision", json={"decision": "approve", "by": "Arpit"})
    events = client.get("/api/activity").json()["events"]
    assert events[0]["actor"] == "Arpit" and events[0]["kind"] == "po_approved"
    assert events[1]["kind"] == "po_drafted"
    rep = client.get("/api/report").json()
    assert rep["people_decisions_today"] == 1 and rep["decided_today"][0]["po_number"] == po


def test_reject_needs_a_reason_and_undo_works(client, conn):
    po = draft_purchase_order(conn, "SUP-04", "SKU-PANEER-03", 20, "Paneer for Gurugram hub")["po"]["po_number"]
    url = f"/api/purchase-orders/{po}"
    r = client.post(f"{url}/decision", json={"decision": "reject", "by": "Arpit", "comment": ""})
    assert r.status_code == 400 and "why" in r.json()["error"]
    assert client.post(f"{url}/decision", json={"decision": "approve", "by": "Arpit"}).json()["po"]["status"] == "APPROVED"
    other = client.post(f"{url}/undo", json={"by": "Someone else"})
    assert other.status_code == 400 and "Only Arpit" in other.json()["error"]
    back = client.post(f"{url}/undo", json={"by": "arpit"})
    assert back.status_code == 200 and back.json()["po"]["status"] == "PENDING_APPROVAL"
    assert client.post(f"{url}/undo", json={"by": "Arpit"}).status_code == 400
    kinds = [e["kind"] for e in client.get("/api/activity").json()["events"][:2]]
    assert kinds == ["po_undone", "po_approved"]


def test_settings_api_round_trip(client):
    g = client.get("/api/settings").json()
    assert [x["group"] for x in g["groups"]] == ["orders", "cold", "stock", "operations", "transfers", "weather"]
    bad = client.post("/api/settings", json={"values": {"PO_MAX_UNITS": 5}, "by": "Arpit"})
    assert bad.status_code == 400 and "between" in bad.json()["error"]
    assert client.post("/api/settings", json={"values": {"PO_MAX_UNITS": 500}, "by": ""}).status_code == 400
    ok = client.post("/api/settings", json={"values": {"PO_MAX_UNITS": 500}, "by": "Arpit"}).json()
    assert ok["changes"][0]["to"] == 500 and ok["rules"]["changed_count"] == 1
    assert client.post("/api/settings/reset", json={"by": "Arpit"}).json()["rules"]["changed_count"] == 0


def test_clearance_page_and_waste_card(client):
    d = client.get("/api/clearance").json()
    assert d["totals"]["batches_at_risk"] == 3 and d["totals"]["recoverable_inr"] > 0
    card = next(c for c in client.get("/api/overview").json()["cards"] if c["type"] == "PROJECTED_WASTE")
    assert card["link"] == {"tab": "clearance", "id": "SKU-DAIRY-01"}
    n = d["totals"]["units_at_risk"]
    assert 50 <= n <= 70  # the hub split is learned from (random) hub sales, so allow a few units either way
    assert card["title"].startswith(f"{n} units of Organic Greek Yogurt") and "saves" in card["text"]
    hi = next(c for c in client.get("/api/overview?lang=hi").json()["cards"] if c["type"] == "PROJECTED_WASTE")
    assert "क्लियरेंस" in hi["text"]
    stock = client.get("/api/inventory/SKU-DAIRY-01").json()
    b101 = next(b for b in stock["fefo_sequence"] if b["lot"] == "BAT-101")
    assert 28 <= b101["hub_waste_units"] <= 38 and stock["clearance"]["units_at_risk"] == n


def test_search_index_covers_everything(client):
    kinds = {i["kind"] for i in client.get("/api/search-index").json()["items"]}
    assert kinds >= {"product", "shipment", "supplier", "batch", "order", "rule"}


def test_report_includes_clearance(client):
    assert client.get("/api/report").json()["clearance"]["units_at_risk"] == client.get("/api/clearance").json()["totals"]["units_at_risk"]


def test_public_demo_turns_off_outside_actions_only(client, monkeypatch):
    monkeypatch.setenv("OMNICHAIN_PUBLIC_DEMO", "1")
    assert client.get("/api/auth/me").json()["public_demo"] is True
    for url in ("/api/email/test", "/api/whatsapp", "/api/auth/setup", "/api/users", "/api/import/apply", "/api/backup",
                "/api/model/retrain"):
        r = client.post(url, json={})
        assert r.status_code == 403 and r.json()["demo"] is True, url
    # Normal work still goes through
    assert client.post("/api/settings", json={"values": {}, "by": "Visitor"}).status_code != 403
    monkeypatch.delenv("OMNICHAIN_PUBLIC_DEMO")
    assert client.get("/api/auth/me").json()["public_demo"] is False
