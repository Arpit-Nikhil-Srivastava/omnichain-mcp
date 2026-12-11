"""Round 13: bigger demo data, training at scale, and the day-to-day operations features."""

import json
from datetime import timedelta

import pytest
from mcp import Client
from starlette.testclient import TestClient

from omnichain import config
from omnichain.dashboard.app import create_app
from omnichain.services import OmniChainError
from omnichain.services.activity import read_events


@pytest.fixture
def client():
    return TestClient(create_app())


def stock(conn, sku, hub):
    return conn.execute("""SELECT COALESCE(SUM(b.quantity_on_hand), 0) FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                           WHERE b.sku_id = ? AND w.hub_name = ?""", (sku, hub)).fetchone()[0]


# ---------------------------------------------------------------- scale
def test_bigger_demo_sizes_keep_the_small_scenarios(tmp_path, monkeypatch):
    from omnichain.seed import demo_size, seed_data
    from omnichain.db import connect
    monkeypatch.setenv("OMNICHAIN_HOME", str(tmp_path))
    counts = seed_data(size="medium")
    assert counts["skus"] == 60 and counts["hubs"] == 5 and counts["suppliers"] == 8
    with connect() as c:
        assert demo_size(c) == "medium"
        # every hand-made scenario is still there, unchanged
        assert c.execute("SELECT quantity_on_hand FROM inventory_batches WHERE batch_id = 'BAT-101'").fetchone()[0] == 60
        assert c.execute("SELECT status FROM shipments WHERE shipment_id = 'SHP-501'").fetchone()[0] == "IN_TRANSIT"
        # cold products always sit in cold rooms, every new hub has bins and customers
        assert c.execute("""SELECT COUNT(*) FROM inventory_batches b JOIN skus s USING (sku_id) JOIN warehouse_bins w USING (bin_id)
                            WHERE s.storage = 'COLD' AND w.is_cold_storage = 0""").fetchone()[0] == 0
        assert c.execute("SELECT COUNT(DISTINCT hub_name) FROM customers").fetchone()[0] == 5
        assert c.execute("SELECT COUNT(*) FROM new_products").fetchone()[0] == 2
    with pytest.raises(ValueError):
        seed_data(size="huge")


def test_scalable_training_mode_uses_successive_halving(isolated_env, monkeypatch):
    from omnichain.forecasting import models
    from omnichain.forecasting.train import train
    monkeypatch.setattr(models, "SCALE_ROWS", 1000)            # pretend the 5-product data is big
    m = train(folds=1)
    sc = m["tournament"]["scale"]
    assert sc["mode"] == "scalable" and "successive halving of the boosted-tree settings" in sc["methods"]
    assert len(sc["halving"]["first_round"]) == 6 and len(sc["halving"]["kept"]) == 3
    assert m["overall"]["model"]["wape"] < m["overall"]["moving_avg_28"]["wape"]
    assert models.is_big(30_000) and not models.is_big(None)


def test_forecasts_for_all_products_in_one_pass(conn):
    from omnichain.forecasting.predict import forecast_all, forecast_demand
    all_fc = forecast_all(conn)
    assert set(all_fc) == {r[0] for r in conn.execute("SELECT sku_id FROM skus")}
    assert all(v["method"] == "ml_model" and len(v["pred"]) == 28 for v in all_fc.values())
    fc = forecast_demand(conn, "SKU-DAIRY-01")
    assert fc.method == "ml_model" and len(fc.daily) == 28 and fc.low and fc.high


def test_a_bill_only_recalculates_the_products_on_it(conn):
    from omnichain.cache import sku_state_key
    from omnichain.forecasting.predict import sales_key
    from omnichain.services.pos import record_bill
    before_rice, before_milk, sk = sku_state_key(conn, "SKU-GRAIN-04"), sku_state_key(conn, "SKU-DAIRY-01"), sales_key(conn)
    record_bill(conn, "Central-Hub", [{"sku_id": "SKU-GRAIN-04", "qty": 2}], bill_id="T-1")
    assert sku_state_key(conn, "SKU-GRAIN-04") != before_rice
    assert sku_state_key(conn, "SKU-DAIRY-01") == before_milk    # untouched product: cached projection is reused
    assert sales_key(conn) == sk                                  # today's partial sales don't change the forecast


# ---------------------------------------------------------------- live sales
def test_live_bill_takes_stock_fefo_and_counts_once(conn, today):
    from omnichain.services.pos import live_today, record_bill
    first = conn.execute("""SELECT b.batch_id, b.quantity_on_hand FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
                            WHERE b.sku_id = 'SKU-GRAIN-04' AND w.hub_name = 'Central-Hub' AND b.quantity_on_hand > 0
                            ORDER BY b.expiry_date LIMIT 1""").fetchone()
    r = record_bill(conn, "Central-Hub", [{"sku_id": "SKU-GRAIN-04", "qty": 3}], bill_id="NGP-1")
    assert r["lines"][0]["sold"] == 3
    assert conn.execute("SELECT quantity_on_hand FROM inventory_batches WHERE batch_id = ?", (first[0],)).fetchone()[0] == first[1] - 3
    assert conn.execute("SELECT units FROM daily_sales WHERE sku_id = 'SKU-GRAIN-04' AND sale_date = ?",
                        (today.isoformat(),)).fetchone()[0] == 3
    again = record_bill(conn, "Central-Hub", [{"sku_id": "SKU-GRAIN-04", "qty": 3}], bill_id="NGP-1")
    assert again["duplicates"] == ["SKU-GRAIN-04"]
    short = record_bill(conn, "North-Hub", [{"sku_id": "SKU-PANEER-03", "qty": 5}], bill_id="GGN-1")   # Gurugram has no paneer
    assert short["short_units"] == 5
    live = live_today(conn)
    assert live["bills"] == 2 and live["short_units"] == 5
    with pytest.raises(OmniChainError):
        record_bill(conn, "Central-Hub", [{"sku_id": "SKU-GRAIN-04", "qty": 1}], sold_at="2026-01-01T10:00:00")


def test_billing_systems_need_an_api_key(client):
    body = {"bill_id": "API-1", "hub": "Central-Hub", "lines": [{"sku_id": "SKU-SNACK-07", "qty": 1}]}
    assert client.post("/api/v1/sales", json=body).status_code == 401
    key = client.post("/api/live/keys", json={"name": "Nagpur shop", "by": "Arpit"}).json()
    assert key["key"].startswith("oc_live_") and "hash" not in key
    r = client.post("/api/v1/sales", json=body, headers={"Authorization": f"Bearer {key['key']}"})
    assert r.status_code == 200 and r.json()["accepted"] == 1
    listed = client.get("/api/live/keys").json()["keys"][0]
    assert listed["bills"] == 1 and "hash" not in listed
    client.post(f"/api/live/keys/{key['id']}/off", json={"by": "Arpit"})
    assert client.post("/api/v1/sales", json=body, headers={"X-API-Key": key["key"]}).status_code == 401


# ---------------------------------------------------------------- customer orders and returns
def test_order_lifecycle_take_pick_dispatch(conn):
    from omnichain.services.custorders import create_order, dispatch_order, list_orders
    from omnichain.services.picking import confirm_picked
    o = create_order(conn, "Green Leaf Grocers", "Central-Hub", [{"sku_id": "SKU-GRAIN-04", "qty": 10}], "2026-12-14", "Asha")
    assert o["checks"][0]["ok"] and conn.execute("SELECT 1 FROM customers WHERE name = 'Green Leaf Grocers'").fetchone()
    with pytest.raises(OmniChainError, match="back-order"):
        create_order(conn, "Hotel Raj Palace", "Central-Hub", [{"sku_id": "SKU-SNACK-07", "qty": 5000}], "2026-12-12", "Asha")
    bo = create_order(conn, "Hotel Raj Palace", "Central-Hub", [{"sku_id": "SKU-SNACK-07", "qty": 5000}], "2026-12-12", "Asha",
                      allow_backorder=True)
    assert bo["backorder"]
    with pytest.raises(OmniChainError, match="only picked"):
        dispatch_order(conn, o["order_id"], "Ravi")
    confirm_picked(conn, [o["order_id"]], "Ravi")
    dispatch_order(conn, o["order_id"], "Ravi", "mh31ab1234")
    row = next(x for x in list_orders(conn)["orders"] if x["order_id"] == o["order_id"])
    assert row["status"] == "SHIPPED" and row["picked_by"] == "Ravi" and row["vehicle"] == "MH31AB1234"


def test_cancel_only_open_orders(conn):
    from omnichain.services.custorders import cancel_order
    cancel_order(conn, "ORD-901", "Asha", "customer called")
    assert conn.execute("SELECT 1 FROM sales_orders WHERE order_id = 'ORD-901'").fetchone() is None
    with pytest.raises(OmniChainError):
        cancel_order(conn, "ORD-902", "Asha", "")


def test_returns_go_back_on_the_shelf_or_are_written_off(conn):
    from omnichain.services.returns import record_return
    before = stock(conn, "SKU-GRAIN-04", "Central-Hub")
    r = record_return(conn, "Fresh Basket Mart", "Central-Hub", "SKU-GRAIN-04", 4, "not_needed", "resell", "Asha")
    assert r["batch_id"] and stock(conn, "SKU-GRAIN-04", "Central-Hub") == before + 4 and r["credit_inr"] > 0
    w = record_return(conn, "Fresh Basket Mart", "Central-Hub", "SKU-DAIRY-01", 2, "temperature", "write_off", "Asha")
    assert w["batch_id"] is None
    assert conn.execute("SELECT reason FROM writeoffs WHERE batch_id = ?", (w["return_id"],)).fetchone()[0] == "RETURNED"


# ---------------------------------------------------------------- warehouse
def test_transfer_send_track_receive(conn):
    from omnichain.services.inventory import forecast_stockout_and_expiry
    from omnichain.services.transfer_runs import receive_transfer, send_transfer
    from omnichain.services.transfers import hub_position
    src_before = stock(conn, "SKU-PANEER-03", "Central-Hub")
    t = send_transfer(conn, "SKU-PANEER-03", "Central-Hub", "North-Hub", 20, "Meera")
    assert t["refrigerated"] and stock(conn, "SKU-PANEER-03", "Central-Hub") == src_before - 20
    between = forecast_stockout_and_expiry(conn, "SKU-PANEER-03")["stock"]["between_hubs"]
    assert between and between[0]["qty"] == 20                      # still counted as network stock
    assert hub_position(conn, "SKU-PANEER-03")["hubs"]["North-Hub"]["inbound_soon"] >= 20
    r = receive_transfer(conn, t["transfer_id"], 18, "Ravi")
    assert r["missing"] == 2 and stock(conn, "SKU-PANEER-03", "North-Hub") == 18
    sent_expiry = {b["expiry_date"] for b in t["batches"]}
    assert {b["expiry_date"] for b in r["batches"]} <= sent_expiry   # original expiry dates travel with the stock
    assert conn.execute("SELECT reason FROM writeoffs WHERE batch_id = ?", (t["transfer_id"],)).fetchone()[0] == "LOST"
    with pytest.raises(OmniChainError):
        receive_transfer(conn, t["transfer_id"], 18, "Ravi")


def test_stock_count_with_approval_for_big_differences(conn):
    from omnichain.services.counts import close_count, create_count, decide_line, record_count
    c = create_count(conn, "Central-Hub", "all", "Ravi")
    lines = {ln["batch_id"]: ln for ln in c["lines"]}
    assert "BAT-104" in lines and "BAT-108" in lines
    assert record_count(conn, c["count_id"], "BAT-104", lines["BAT-104"]["system_qty"], "Ravi")["status"] == "MATCH"
    small = record_count(conn, c["count_id"], "BAT-105", lines["BAT-105"]["system_qty"] - 1, "Ravi")   # 1 makhana box
    assert small["status"] == "ADJUSTED"
    big = record_count(conn, c["count_id"], "BAT-108", lines["BAT-108"]["system_qty"] - 10, "Ravi")    # 10 paneer cases
    assert big["status"] == "NEEDS_APPROVAL"
    with pytest.raises(OmniChainError, match="different person"):
        decide_line(conn, c["count_id"], "BAT-108", True, "Ravi")
    decide_line(conn, c["count_id"], "BAT-108", True, "Meera")
    assert conn.execute("SELECT quantity_on_hand FROM inventory_batches WHERE batch_id = 'BAT-108'").fetchone()[0] == 50
    with pytest.raises(OmniChainError, match="already has an open count"):
        create_count(conn, "Central-Hub", "A", "Ravi")
    assert close_count(conn, c["count_id"], "Ravi")["status"] == "CLOSED"


def test_write_offs_small_at_once_big_needs_a_manager(conn):
    from omnichain.services.writeoffs import decide_writeoff, list_writeoffs, request_writeoff, write_off_expired
    small = request_writeoff(conn, "BAT-104", 1, "damaged", "Ravi")
    assert small["status"] == "DONE"
    big = request_writeoff(conn, "BAT-103", 10, "temperature", "Ravi")      # 10 insulin boxes = Rs 70,000
    assert big["status"] == "PENDING" and big["needs_manager"]
    assert conn.execute("SELECT quantity_on_hand FROM inventory_batches WHERE batch_id = 'BAT-103'").fetchone()[0] == 30
    with pytest.raises(OmniChainError):
        decide_writeoff(conn, big["writeoff_id"], True, "Ravi")
    decide_writeoff(conn, big["writeoff_id"], True, "Meera")
    assert conn.execute("SELECT quantity_on_hand FROM inventory_batches WHERE batch_id = 'BAT-103'").fetchone()[0] == 20
    conn.execute("UPDATE inventory_batches SET expiry_date = '2026-12-01', received_date = '2026-11-01' WHERE batch_id = 'BAT-105'")
    conn.commit()
    done = write_off_expired(conn, "Meera")
    assert done["written_off"] == 1
    lw = list_writeoffs(conn)
    assert lw["month_value_inr"] > 0 and "EXPIRED" in lw["month_by_reason"]


# ---------------------------------------------------------------- buying
def test_weekly_plan_respects_the_budget(conn):
    from omnichain.services.weekly_plan import create_plan_drafts, weekly_plan
    full = weekly_plan(conn, 50_000_000)
    assert full["lines"] >= 1 and not full["deferred"] and full["planned_inr"] <= 50_000_000
    tight = weekly_plan(conn, 60_000)
    assert tight["planned_inr"] <= 60_000 and tight["deferred"]
    made = create_plan_drafts(conn, "Meera", 50_000_000)
    assert len(made["drafts"]) == full["lines"]
    again = weekly_plan(conn, 50_000_000)
    assert again["lines"] == 0 and len(again["skipped"]) == full["lines"]     # already waiting for approval


def test_supplier_claims_from_short_deliveries(conn):
    from omnichain.services.claims import list_claims, raise_claim, update_claim
    sug = list_claims(conn)["suggestions"]
    short = next(s for s in sug if s["shipment_id"] == "SHP-504" and s["kind"] == "SHORT")
    assert short["units"] == 20 and short["amount_inr"] == 20 * 2300
    c = raise_claim(conn, "SHP-504", "SHORT", "Meera")
    assert c["status"] == "OPEN" and "Rs 46,000" in c["email"]
    with pytest.raises(OmniChainError):
        raise_claim(conn, "SHP-504", "SHORT", "Meera")
    update_claim(conn, c["claim_id"], "sent", "Meera")
    done = update_claim(conn, c["claim_id"], "settled", "Meera", settled_inr=40000)
    assert done["status"] == "SETTLED" and list_claims(conn)["recovered_year_inr"] == 40000


def test_learned_delivery_times_and_late_truck_buffers(conn):
    from omnichain.services.inventory import recommended_buffer
    from omnichain.services.leadtimes import delivery_times, for_line
    from omnichain.services.settings import update_rules
    d = {s["supplier_id"]: s for s in delivery_times(conn)["suppliers"]}
    assert d["SUP-01"]["late_pct"] > d["SUP-02"]["late_pct"]               # the unreliable supplier shows up
    assert d["SUP-01"]["average_days"] > d["SUP-01"]["promised_days"]
    assert for_line(conn, "SUP-04", "SKU-PANEER-03")["deliveries"] >= 3
    with_lt = recommended_buffer("SKU-PANEER-03", 9, 40, conn=conn, supplier_id="SUP-01", daily=14)
    update_rules({"PLAN_WITH_REAL_LEAD_TIMES": 0}, "Meera")
    without = recommended_buffer("SKU-PANEER-03", 9, 40, conn=conn, supplier_id="SUP-01", daily=14)
    assert with_lt["lead_time_sd_days"] > 0 and without["lead_time_sd_days"] == 0 and with_lt["units"] > without["units"]


# ---------------------------------------------------------------- planning
def test_abc_xyz_classes_and_class_targets(conn):
    from omnichain.services.classes import class_of, product_classes
    from omnichain.services.settings import update_rules
    d = product_classes(conn)
    assert len(d["products"]) == 5 and sum(m["products"] for m in d["matrix"].values()) == 5
    insulin = class_of(conn, "SKU-PHARMA-09")
    assert insulin["abc"] == "A" and insulin["service_level_pct"] == 98
    assert any(p["abc"] == "C" and p["service_level_pct"] == 90 for p in d["products"])
    update_rules({"USE_CLASS_SERVICE_LEVELS": 0}, "Meera")
    assert class_of(conn, "SKU-PHARMA-09")["service_level_pct"] == 95


def test_unusual_sales_spike_and_one_off(conn, today):
    from omnichain.forecasting.predict import sales_key
    from omnichain.services.anomalies import mark_one_off, unusual_sales
    day = (today - timedelta(days=2)).isoformat()
    conn.execute("UPDATE daily_sales SET units = 400 WHERE sku_id = 'SKU-GRAIN-04' AND sale_date = ?", (day,))
    conn.commit()
    u = unusual_sales(conn)
    spike = next(i for i in u["items"] if i["sku_id"] == "SKU-GRAIN-04" and i["date"] == day)
    assert spike["kind"] == "spike" and spike["z"] >= 4 and spike["times_normal"] > 5
    key = sales_key(conn)
    mark_one_off(conn, "SKU-GRAIN-04", day, "Meera")
    assert sales_key(conn) != key                                        # the forecast is rebuilt without the spike
    from omnichain.forecasting.train import load_sales
    df = load_sales()
    assert float(df[(df.sku_id == "SKU-GRAIN-04") & (df.sale_date == day)].units.iloc[0]) < 60
    assert conn.execute("SELECT units FROM daily_sales WHERE sku_id = 'SKU-GRAIN-04' AND sale_date = ?", (day,)).fetchone()[0] == 400


def test_new_product_borrows_a_similar_products_forecast(conn):
    from omnichain.forecasting.predict import forecast_demand
    from omnichain.services.inventory import forecast_stockout_and_expiry
    from omnichain.services.newproducts import add_product, list_new_products
    add_product(conn, {"sku_id": "SKU-GHEE-11", "sku_name": "Desi Ghee 1L (Case of 12)", "category": "dairy", "storage": "AMBIENT",
                       "shelf_life_days": 270, "safety_stock": 10, "supplier_id": "SUP-04", "unit_cost_inr": 6500,
                       "moq_units": 10, "lead_time_days": 3, "like_sku_id": "SKU-PANEER-03", "scale": 0.5}, "Meera")
    fc = forecast_demand(conn, "SKU-GHEE-11")
    base = forecast_demand(conn, "SKU-PANEER-03")
    assert fc.method == "like_product" and fc.like["scale_source"] == "set"
    assert abs(fc.daily[0][1] - base.daily[0][1] * 0.5) < 1e-6
    assert forecast_stockout_and_expiry(conn, "SKU-GHEE-11")["replenishment"]["reorder_needed"]   # no stock yet: order
    assert any(p["sku_id"] == "SKU-GHEE-11" for p in list_new_products(conn)["products"])
    with pytest.raises(OmniChainError):
        add_product(conn, {"sku_id": "SKU-GHEE-11", "sku_name": "again"}, "Meera")


# ---------------------------------------------------------------- dashboard and AI
def test_every_operations_page_answers(client):
    for path in ["/api/orders", "/api/returns", "/api/live", "/api/counts", "/api/transfers", "/api/writeoffs", "/api/plan",
                 "/api/claims", "/api/delivery-times", "/api/classes", "/api/unusual", "/api/new-products", "/api/ops-summary",
                 "/api/batch/BAT-101", "/api/bin/CEN-A1-R02"]:
        r = client.get(path)
        assert r.status_code == 200, (path, r.text[:200])
    page = client.get("/").text
    assert "/static/ops.js" in page and 'data-tab="custorders"' in page


def test_roles_for_operations(client):
    client.post("/api/auth/setup", json={"username": "arpit", "name": "Arpit", "password": "s3cret-pass"})
    for u, role in (("ravi", "picker"), ("asha", "sales")):
        client.post("/api/users", json={"username": u, "name": u.title(), "role": role, "password": "s3cret-pass"})
    picker, sales = TestClient(create_app()), TestClient(create_app())
    picker.post("/api/auth/login", json={"username": "ravi", "password": "s3cret-pass"})
    sales.post("/api/auth/login", json={"username": "asha", "password": "s3cret-pass"})
    send = {"sku_id": "SKU-PANEER-03", "from_hub": "Central-Hub", "to_hub": "North-Hub", "qty": 5}
    assert picker.post("/api/transfers/send", json=send).status_code == 403
    assert picker.post("/api/counts", json={"hub": "North-Hub", "scope": "all"}).status_code == 200
    order = {"customer": "Cyber Hub Cafes", "hub": "North-Hub", "need_by": "2026-12-15", "lines": [{"sku_id": "SKU-PHARMA-09", "qty": 2}]}
    assert picker.post("/api/orders", json=order).status_code == 403
    r = sales.post("/api/orders", json=order)
    assert r.status_code == 200, r.text
    assert any(e["kind"] == "order_created" and e["actor"] == "Asha" for e in read_events(5))
    # billing systems use API keys, not a sign-in
    assert TestClient(create_app()).post("/api/v1/sales", json={}).status_code == 401


async def test_operations_tools_for_the_ai():
    from omnichain.server import mcp
    async with Client(mcp) as c:
        plan = json.loads((await c.call_tool("get_weekly_purchase_plan", {})).content[0].text)
        assert plan["budget_inr"] == config.rule("WEEKLY_BUDGET_INR")
        classes = json.loads((await c.call_tool("get_product_classes", {"class_filter": "A"})).content[0].text)
        assert classes["products"] and all(p["abc"] == "A" for p in classes["products"])
        times = json.loads((await c.call_tool("get_supplier_delivery_times", {"supplier_id": "SUP-01"})).content[0].text)
        assert times["suppliers"][0]["supplier_id"] == "SUP-01" and times["lines"]
        orders = json.loads((await c.call_tool("list_customer_orders", {"status": "PENDING"})).content[0].text)
        assert orders["counts"]["PENDING"] == 5
        for name in ("find_unusual_sales", "get_live_sales_today"):
            assert not (await c.call_tool(name, {})).is_error
        info = json.loads((await c.call_tool("get_forecast_model_info", {})).content[0].text)
        assert info["leaderboard"] and info["training_mode"] in ("full", "scalable")


def test_per_product_routes_apply_to_a_single_model_blend():
    import pandas as pd
    from omnichain.forecasting.train import _apply
    test = pd.DataFrame({"sku_id": ["A", "A", "B"], "gbm#0": [1.0, 2.0, 3.0], "glm": [9.0, 9.0, 9.0]})
    out = _apply(test, {"blend": ["gbm#0"], "routes": {"B": "glm"}})
    assert list(out) == [1.0, 2.0, 9.0]


def test_new_user_guide_is_served(client):
    page = client.get("/").text
    assert page.index("/static/ops.js") < page.index("/static/guide.js")      # the guide builds on the operations pages
    js = client.get("/static/guide.js")
    assert js.status_code == 200
    for needed in ("renderStart", "showWelcome", "drawGuide", "applyMenu", '"nav.start"'):
        assert needed in js.text
