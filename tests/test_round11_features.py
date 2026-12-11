"""Per-hub forecasts, order promising, forecast accuracy over time, supplier trends and
reviews, phone receiving with QR codes, and WhatsApp alerts (with a fake WhatsApp server)."""

import json
from datetime import datetime

import pytest
from starlette.testclient import TestClient

from omnichain.dashboard.app import create_app
from omnichain.services import OmniChainError
from omnichain.services.activity import read_events

HUBS = ["Central-Hub", "North-Hub"]


@pytest.fixture
def client():
    return TestClient(create_app())


# ---------------------------------------------------------------- per-hub forecasts
def test_hub_share_is_learned_from_each_hubs_sales(conn):
    from omnichain.forecasting.hubs import _plan, hub_shares, share_backtest
    shares, source = hub_shares(conn, "SKU-PHARMA-09", HUBS)
    assert source == "learned" and abs(sum(shares.values()) - 1) < 1e-9
    # Gurugram's insulin demand grew past the plan's 65%; the learned split sees it and is more accurate
    assert shares["North-Hub"] > _plan(conn, "SKU-PHARMA-09", HUBS)["North-Hub"] + 0.05
    bt = share_backtest(conn, "SKU-PHARMA-09", HUBS)
    assert bt["learned_wape_pct"] < bt["plan_wape_pct"]


def test_plan_shares_are_the_fallback_without_hub_sales(conn):
    from omnichain.forecasting.hubs import hub_shares
    conn.execute("DELETE FROM hub_daily_sales")
    shares, source = hub_shares(conn, "SKU-PHARMA-09", HUBS)
    assert source == "plan" and shares == {"Central-Hub": 0.35, "North-Hub": 0.65}


def test_stock_page_has_a_forecast_per_hub(client):
    d = client.get("/api/inventory/SKU-PHARMA-09").json()
    assert set(d["hub_view"]) == set(HUBS) and d["hub_mix"]["source"] == "learned"
    total = sum(x["u"] for x in d["forecast"][:7])
    split = sum(x["u"] for h in HUBS for x in d["hub_view"][h]["forecast"][:7])
    assert abs(total - split) < 0.5          # the hub forecasts add up to the network forecast
    assert all(h["plan_share"] is not None for h in d["hubs"])


# ---------------------------------------------------------------- order promising
def test_promise_from_stock_with_a_transfer(conn):
    from omnichain.services.promise import promise_order
    r = promise_order(conn, "SKU-GRAIN-04", 100, "North-Hub", "2026-12-14")
    assert r["status"] == "YES_WITH_TRANSFER"
    assert r["plan"]["from_stock"] + r["plan"]["transfer"] == 100 and r["plan"]["transfer_from"] == "Central-Hub"
    small = promise_order(conn, "SKU-GRAIN-04", 20, "North-Hub", "2026-12-14")
    assert small["status"] == "YES" and small["plan"]["transfer"] == 0


def test_promise_counts_open_orders_and_falls_back_to_a_new_order(conn):
    from omnichain.services.promise import promise_order
    r = promise_order(conn, "SKU-SNACK-07", 50, "Central-Hub", "2026-12-12")
    assert r["hub_position"]["committed"] > 0                 # pending orders already hold makhana
    assert r["status"] in ("NO", "PARTIAL") and r["earliest_full_date"]["how"] == "new_order"
    big = promise_order(conn, "SKU-GRAIN-04", 300, "North-Hub", "2026-12-14")
    assert big["status"] == "PARTIAL" and big["plan"]["short"] > 0 and big["earliest_full_date"]["date"] > "2026-12-14"


@pytest.mark.parametrize("args,msg", [
    (("SKU-GRAIN-04", 10, "Mars-Hub", "2026-12-14"), "Hub"),
    (("SKU-GRAIN-04", 0, "North-Hub", "2026-12-14"), "whole number"),
    (("SKU-GRAIN-04", 10, "North-Hub", "2026-12-01"), "passed"),
    (("SKU-GRAIN-04", 10, "North-Hub", "2027-06-01"), "45 days"),
    (("SKU-NOPE", 10, "North-Hub", "2026-12-14"), "not found"),
])
def test_promise_checks_its_inputs(conn, args, msg):
    from omnichain.services.promise import promise_order
    with pytest.raises(OmniChainError, match=msg):
        promise_order(conn, *args)


def test_saving_a_promise_reserves_the_stock(client):
    q = "/api/promise?sku=SKU-GRAIN-04&qty=30&hub=North-Hub&by=2026-12-14"
    before = client.get(q).json()["free_to_promise_at_hub"]
    r = client.post("/api/promise", json={"sku": "SKU-GRAIN-04", "qty": 30, "hub": "North-Hub", "by_date": "2026-12-14",
                                          "customer": "Fresh Basket Mart", "by": "Meera"})
    assert r.status_code == 200
    order = r.json()["order_id"]
    assert client.get(q).json()["free_to_promise_at_hub"] == before - 30
    assert any(o["order_id"] == order for o in client.get("/api/warehouse").json()["pending"]["orders"])
    assert any(e["kind"] == "order_promised" for e in read_events(5))
    bad = client.post("/api/promise", json={"sku": "SKU-SNACK-07", "qty": 500, "hub": "Central-Hub", "by_date": "2026-12-12",
                                            "customer": "X Ltd", "by": "Meera"})
    assert bad.status_code == 400 and "earliest" in bad.json()["error"]
    assert client.post("/api/promise", json={"sku": "SKU-GRAIN-04", "qty": 5, "hub": "North-Hub", "by_date": "2026-12-14",
                                             "customer": "Shop", "by": ""}).status_code == 400


async def test_promise_tool_for_the_ai():
    from mcp import Client

    from omnichain.server import mcp
    async with Client(mcp) as c:
        res = await c.call_tool("check_order_promise", {"sku_id": "SKU-GRAIN-04", "quantity": 100, "hub": "North-Hub",
                                                        "need_by": "2026-12-14"})
    data = json.loads(res.content[0].text)
    assert data["status"] == "YES_WITH_TRANSFER" and data["explanation"]


# ---------------------------------------------------------------- forecast accuracy
def test_weekly_backtest_is_saved_and_summarised():
    from omnichain.forecasting.accuracy import backtest_weeks, trust_level
    b = backtest_weeks()
    assert len(b["weeks"]) == 8                               # 2 folds x 4 weeks in the test model
    assert b["model_err_pct"] < b["avg_err_pct"]
    assert set(b["per_sku"]) == {"SKU-DAIRY-01", "SKU-GRAIN-04", "SKU-PANEER-03", "SKU-PHARMA-09", "SKU-SNACK-07"}
    assert trust_level(10) == "high" and trust_level(20) == "medium" and trust_level(40) == "low"


def test_live_tracking_compares_saved_forecasts_with_sales(conn):
    from omnichain.forecasting.accuracy import live_tracking, log_file, snapshot_forecasts
    assert snapshot_forecasts(conn) == 5 * 7
    assert snapshot_forecasts(conn) == 0                      # once a day
    # A forecast saved a week ago for days that have now sold
    lines = [json.dumps({"made_on": "2026-12-01", "sku_id": "SKU-GRAIN-04", "date": d, "units": 20.0, "method": "ml_model"})
             for d in ("2026-12-02", "2026-12-03", "2026-12-04")]
    with log_file().open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    live = live_tracking(conn)
    assert live["started_on"] == "2026-12-01" and live["per_sku"]["SKU-GRAIN-04"]["forecast"] == 60.0
    assert live["weeks"][0]["actual"] > 0


def test_accuracy_page_and_stock_trust_badge(client):
    d = client.get("/api/accuracy").json()
    assert d["backtest"]["weeks"] and d["names"]["SKU-DAIRY-01"].startswith("Organic")
    acc = client.get("/api/inventory/SKU-SNACK-07").json()["accuracy"]
    assert acc["trust"] in ("high", "medium", "low") and acc["model_err_pct"] > 0


# ---------------------------------------------------------------- supplier trends and review
def test_supplier_trend_by_month(conn):
    from omnichain.services.suppliers import supplier_trend
    t = supplier_trend(conn, "SUP-01")
    assert len(t["months"]) == 7 and t["months"][-1]["partial"] and t["months"][-1]["month"] == "2026-12"
    assert t["direction"] in ("better", "worse", "steady", "not_enough_data")
    with pytest.raises(OmniChainError):
        supplier_trend(conn, "SUP-99")


def test_monthly_review(client):
    r = client.get("/api/suppliers/SUP-01/review").json()
    assert r["month"] == "2026-11" and r["previous_month"] == "2026-10"
    assert r["this_month"]["delivered"] > 0 and "late" in r["asks"]
    assert client.get("/api/suppliers/SUP-01/review?month=2026-1").status_code == 404
    assert all("trend" in s for s in client.get("/api/suppliers").json()["suppliers"])


# ---------------------------------------------------------------- phone receiving and QR codes
def test_scanned_codes_are_resolved(client):
    assert client.get("/api/scan?code=OMNI:SHP:SHP-505").json() == {"kind": "shipment", "id": "SHP-505"}
    assert client.get("/api/scan?code=shp-505").json()["id"] == "SHP-505"
    bin_id = client.get("/api/bins?hub=North-Hub").json()["bins"][0]["bin_id"]
    assert client.get(f"/api/scan?code=OMNI:BIN:{bin_id}").json() == {"kind": "bin", "id": bin_id}
    assert client.get("/api/scan?code=OMNI:SHP:NOPE").status_code == 404


def test_receive_into_a_scanned_bin(client):
    pre = client.get("/api/receive/SHP-505").json()
    assert pre["status"] == "IN_TRANSIT" and pre["suggested_bin"] and pre["cold_chain"]["verdict"]
    bins = client.get("/api/bins?hub=Central-Hub").json()["bins"]
    cold_empty = [b["bin_id"] for b in bins if b["is_cold_storage"] and not b["batch"]]
    ambient = next(b["bin_id"] for b in bins if not b["is_cold_storage"])
    north = client.get("/api/bins?hub=North-Hub").json()["bins"][0]["bin_id"]
    full = next(b["bin_id"] for b in bins if b["batch"])
    for bad, msg in ((ambient, "cold-room"), (north, "this truck is for"), (full, "already holds stock")):
        r = client.post("/api/shipments/SHP-505/receive", json={"qty": 120, "outcome": "ACCEPT", "by": "Ravi", "bin": bad})
        assert r.status_code == 400 and msg in r.json()["error"]
    target = cold_empty[-1]
    r = client.post("/api/shipments/SHP-505/receive", json={"qty": 118, "outcome": "ACCEPT", "by": "Ravi", "bin": target}).json()
    assert r["batch"]["bin_id"] == target and r["short_by"] == 2


def test_lan_info(client):
    d = client.get("/api/lan").json()
    assert d["on"] is False and "--lan" in d["how"]


def test_vendor_scripts_are_served(client):
    for f in ("jsQR.js", "qrcode.js"):
        assert client.get(f"/static/vendor/{f}").status_code == 200


# ---------------------------------------------------------------- WhatsApp
class FakeWA:
    calls: list = []
    fail = False


@pytest.fixture
def wa(monkeypatch):
    from omnichain.services import whatsapp
    FakeWA.calls, FakeWA.fail = [], False

    def fake_post(url, data=None, headers=None):
        if FakeWA.fail:
            raise OSError("401 Unauthorized: invalid token")
        FakeWA.calls.append({"url": url, "data": json.loads(data) if data else None, "headers": headers or {}})
        return "Message queued" if "callmebot" in url else '{"messages":[{"id":"x"}]}'
    monkeypatch.setattr(whatsapp, "_post", fake_post)
    monkeypatch.setenv("OMNICHAIN_OFFLINE", "0")
    return FakeWA


META = {"enabled": True, "provider": "meta", "phone_number_id": "123456789012345", "token": "EAAG-secret",
        "recipients": "98765 43210, +44 7700 900123", "daily_time": "08:30", "instant_critical": True}


def test_phone_numbers_are_normalised():
    from omnichain.services.whatsapp import normalize_phone
    assert normalize_phone("98765 43210") == "+919876543210"
    assert normalize_phone("0091 98765-43210") == "+919876543210"
    assert normalize_phone("+44 7700 900123") == "+447700900123"
    with pytest.raises(OmniChainError):
        normalize_phone("12345")


def test_token_never_goes_back_to_the_browser(client):
    r = client.post("/api/whatsapp", json={"values": META, "by": "Meera"}).json()
    assert r["has_token"] and "token" not in r and r["recipients"][0]["phone"] == "+919876543210"
    assert "EAAG-secret" not in client.get("/api/whatsapp").text
    assert not any("EAAG" in e["summary"] for e in read_events(20))


def test_whatsapp_settings_are_checked():
    from omnichain.services.whatsapp import save_whatsapp_settings
    with pytest.raises(OmniChainError, match="phone number ID"):
        save_whatsapp_settings({**META, "phone_number_id": ""}, "Meera")
    with pytest.raises(OmniChainError, match="digits only"):
        save_whatsapp_settings({**META, "phone_number_id": "abc"}, "Meera")
    with pytest.raises(OmniChainError, match="API key"):
        save_whatsapp_settings({"enabled": True, "provider": "callmebot", "recipients": "9876543210"}, "Meera")


def test_meta_and_callmebot_sending(wa, client):
    from omnichain.services.whatsapp import save_whatsapp_settings, send_whatsapp
    save_whatsapp_settings(META, "Meera")
    assert client.post("/api/whatsapp/test", json={"by": "Meera"}).json()["sent"] == 2
    c = wa.calls[0]
    assert c["url"].endswith("/123456789012345/messages") and c["headers"]["Authorization"] == "Bearer EAAG-secret"
    assert c["data"]["to"] == "919876543210" and c["data"]["type"] == "text"
    save_whatsapp_settings({**META, "template": "omnichain_alert"}, "Meera")
    send_whatsapp("Line one\nLine two")
    assert wa.calls[-1]["data"]["template"]["name"] == "omnichain_alert"
    save_whatsapp_settings({"enabled": True, "provider": "callmebot", "recipients": "9876543210, 777111"}, "Meera")
    send_whatsapp("hello")
    assert "api.callmebot.com" in wa.calls[-1]["url"] and "apikey=777111" in wa.calls[-1]["url"]
    # a blank key keeps the saved one
    save_whatsapp_settings({"enabled": True, "provider": "callmebot", "recipients": "9876543210"}, "Meera")
    send_whatsapp("again")
    assert "apikey=777111" in wa.calls[-1]["url"]


def test_whatsapp_failure_is_reported(wa, client):
    from omnichain.services.whatsapp import save_whatsapp_settings
    save_whatsapp_settings(META, "Meera")
    wa.fail = True
    r = client.post("/api/whatsapp/test", json={"by": "Meera"})
    assert r.status_code == 400 and "invalid token" in r.json()["error"]
    health = next(c for c in client.get("/api/health").json()["checks"] if c["name"] == "whatsapp")
    assert health["status"] == "warn"


def test_whatsapp_scheduler_sends_each_issue_once(wa):
    from omnichain.services.whatsapp import check_and_send, save_whatsapp_settings
    save_whatsapp_settings({**META, "recipients": "9876543210"}, "Meera")
    first = check_and_send(datetime(2026, 12, 10, 7, 0))
    assert first and "urgent" in first[0]
    assert check_and_send(datetime(2026, 12, 10, 7, 30)) == []
    assert check_and_send(datetime(2026, 12, 10, 8, 31)) == ["daily summary to 1 phone(s)"]
    assert check_and_send(datetime(2026, 12, 10, 9, 0)) == []


def test_offline_mode_sends_nothing(monkeypatch):
    from omnichain.services.whatsapp import save_whatsapp_settings, send_whatsapp
    save_whatsapp_settings(META, "Meera")
    with pytest.raises(OmniChainError, match="Offline"):
        send_whatsapp("hi")
