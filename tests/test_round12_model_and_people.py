"""The model tournament, forecast ranges and buffer advice; sign-in with roles."""


import pytest
from starlette.testclient import TestClient

from omnichain import config
from omnichain.dashboard.app import create_app
from omnichain.services import OmniChainError
from omnichain.services.activity import read_events


@pytest.fixture
def client():
    return TestClient(create_app())


# ---------------------------------------------------------------- forecasting
def test_tournament_chooses_on_earlier_weeks_and_reports_on_later_ones(isolated_env):
    from omnichain.forecasting.train import train
    m = train(folds=1)                                   # small but complete tournament
    t = m["tournament"]
    assert t["candidates_tried"] == 9 and not t["quick"]
    fams = {r["family"] for r in t["leaderboard"]}
    assert {"gbm", "forest", "extra_trees", "glm", "chosen", "baseline"} <= fams
    test_weeks = {w["week"] for w in m["weekly"]}
    assert min(test_weeks) > max(t["validation_windows"])          # never chosen on the weeks it is judged on
    assert m["overall"]["model"]["wape"] < m["overall"]["moving_avg_28"]["wape"]
    assert 50 <= m["interval"]["coverage_pct"] <= 100
    assert set(m["uncertainty"]) == {"SKU-DAIRY-01", "SKU-GRAIN-04", "SKU-PANEER-03", "SKU-PHARMA-09", "SKU-SNACK-07"}


def test_forecast_has_a_likely_range(conn, today):
    from omnichain.forecasting.predict import forecast_demand
    fc = forecast_demand(conn, "SKU-SNACK-07", start=today)
    assert len(fc.low) == len(fc.daily) == len(fc.high)
    assert all(lo <= u <= hi for lo, (_, u), hi in zip(fc.low, fc.daily, fc.high))
    assert any(hi > lo for lo, hi in zip(fc.low, fc.high))


def test_buffer_advice_follows_the_target_in_stock_rate(conn, client):
    from omnichain.services.inventory import forecast_stockout_and_expiry
    from omnichain.services.settings import update_rules
    update_rules({"USE_CLASS_SERVICE_LEVELS": 0}, "Meera")      # one target for every product
    b95 = forecast_stockout_and_expiry(conn, "SKU-PANEER-03")["replenishment"]["recommended_buffer"]
    assert b95["units"] > 0 and b95["service_level_pct"] == 95 and b95["current"] == 40
    update_rules({"SERVICE_LEVEL_PCT": 99}, "Meera")
    b99 = forecast_stockout_and_expiry(conn, "SKU-PANEER-03")["replenishment"]["recommended_buffer"]
    assert b99["units"] > b95["units"]
    r = client.post("/api/sku/SKU-PANEER-03/buffer", json={"units": b99["units"], "by": "Meera"})
    assert r.status_code == 200 and r.json()["from"] == 40
    assert conn.execute("SELECT safety_stock FROM skus WHERE sku_id='SKU-PANEER-03'").fetchone()[0] == b99["units"]
    assert client.post("/api/sku/SKU-PANEER-03/buffer", json={"units": -1, "by": "Meera"}).status_code == 400
    assert any(e["kind"] == "buffer_changed" for e in read_events(5))


def test_auto_retrain_only_when_there_are_new_sales(conn):
    from omnichain.forecasting import auto
    assert auto.needs_retrain() is None                  # model is trained through yesterday
    last = conn.execute("SELECT MAX(sale_date) FROM daily_sales").fetchone()[0]
    from datetime import date, timedelta
    d0 = date.fromisoformat(last)
    conn.executemany("INSERT INTO daily_sales VALUES (?,?,?)",
                     [("SKU-SNACK-07", (d0 + timedelta(days=i)).isoformat(), 20) for i in range(1, 9)])
    conn.commit()
    assert "8 days of new sales" in auto.needs_retrain()


def test_model_page(client):
    d = client.get("/api/model").json()
    assert d["tournament"]["leaderboard"] and d["status"]["running"] is False


# ---------------------------------------------------------------- sign-in and roles
def _setup(client, user="meera", name="Meera Iyer", pw="strong-pass-1"):
    r = client.post("/api/auth/setup", json={"username": user, "name": name, "password": pw})
    assert r.status_code == 200, r.text
    return r


def test_open_until_the_first_admin_is_made(client):
    me = client.get("/api/auth/me").json()
    assert me["enabled"] is False and me["user"] is None
    assert client.get("/api/overview").status_code == 200
    assert client.post("/api/auth/setup", json={"username": "x", "name": "X", "password": "short"}).status_code == 400
    _setup(client)                                       # also signs this browser in
    assert client.get("/api/auth/me").json()["user"]["role"] == "admin"
    other = TestClient(create_app())
    r = other.get("/api/overview")
    assert r.status_code == 401 and r.json()["auth"] == "required"
    assert other.get("/").status_code == 200             # the page itself loads, then asks to sign in
    assert client.post("/api/auth/setup", json={"username": "b", "name": "B", "password": "another-pass"}).status_code == 400


def test_passwords_are_hashed_and_wrong_ones_lock_out(client):
    _setup(client)
    raw = (config.home_dir() / "data" / "users.json").read_text()
    assert "strong-pass-1" not in raw and "pbkdf2_sha256$" in raw
    c = TestClient(create_app())
    for _ in range(5):
        assert c.post("/api/auth/login", json={"username": "meera", "password": "nope"}).status_code == 401
    r = c.post("/api/auth/login", json={"username": "meera", "password": "strong-pass-1"})
    assert r.status_code == 401 and "Too many" in r.json()["error"]


def test_roles_limit_what_each_person_can_do(client):
    _setup(client)
    assert client.post("/api/users", json={"username": "ravi", "name": "Ravi", "role": "picker", "password": "picker-pass-1"}).status_code == 200
    assert client.post("/api/users", json={"username": "neha", "name": "Neha", "role": "manager", "password": "manager-pass-1"}).status_code == 200
    ravi = TestClient(create_app())
    assert ravi.post("/api/auth/login", json={"username": "ravi", "password": "picker-pass-1"}).status_code == 200
    # a picker can receive a truck, and it is recorded under his name whatever name is sent
    r = ravi.post("/api/shipments/SHP-505/receive", json={"qty": 120, "outcome": "ACCEPT", "by": "Somebody Else"})
    assert r.status_code == 200
    assert read_events(5)[0]["actor"] == "Ravi"
    # but cannot change rules or approve orders, or see the people list
    r = ravi.post("/api/settings", json={"values": {"NEAR_EXPIRY_DAYS": 3}, "by": "Ravi"})
    assert r.status_code == 403 and "Admin" in r.json()["error"]
    assert ravi.post("/api/purchase-orders/PO-X/decision", json={"decision": "approve"}).status_code == 403
    assert ravi.get("/api/users").status_code == 403
    # a manager can't approve a director-level order
    from omnichain.db import connect
    from omnichain.services.procurement import draft_purchase_order
    with connect() as conn:
        po = draft_purchase_order(conn, "SUP-02", "SKU-PHARMA-09", 49, "Insulin below safety stock")["po"]["po_number"]
    neha = TestClient(create_app())
    neha.post("/api/auth/login", json={"username": "neha", "password": "manager-pass-1"})
    r = neha.post(f"/api/purchase-orders/{po}/decision", json={"decision": "approve"})
    assert r.status_code == 400 and "director must approve" in r.json()["error"]
    assert client.post(f"/api/purchase-orders/{po}/decision", json={"decision": "approve"}).status_code == 200  # admin


def test_deactivating_ends_the_session_and_one_admin_must_stay(client):
    _setup(client)
    client.post("/api/users", json={"username": "ravi", "name": "Ravi", "role": "picker", "password": "picker-pass-1"})
    ravi = TestClient(create_app())
    ravi.post("/api/auth/login", json={"username": "ravi", "password": "picker-pass-1"})
    assert ravi.get("/api/overview").status_code == 200
    assert client.post("/api/users/ravi", json={"active": False}).status_code == 200
    assert ravi.get("/api/overview").status_code == 401
    r = client.post("/api/users/meera", json={"role": "manager"})
    assert r.status_code == 400 and "admin" in r.json()["error"]


def test_forged_or_expired_cookie_is_refused(client):
    _setup(client)
    from omnichain.services import users
    tok = users.make_token("meera")
    name, exp, sig = tok.split("|")
    assert users.read_token(f"{name}|{int(exp) + 999}|{sig}") is None     # changed expiry
    assert users.read_token(f"{name}|1|{sig}") is None
    assert users.read_token(tok)["username"] == "meera"


def test_change_own_password_and_cli_recovery(client):
    _setup(client)
    assert client.post("/api/auth/password", json={"old": "wrong", "new": "another-pass-2"}).status_code == 400
    assert client.post("/api/auth/password", json={"old": "strong-pass-1", "new": "another-pass-2"}).status_code == 200
    from omnichain.services import users
    users.update_user("meera", "command line", password="recovered-pass")
    assert users.authenticate("meera", "recovered-pass")["name"] == "Meera Iyer"
    with pytest.raises(OmniChainError):
        users.add_user("bad name!", "X", "picker", "whatever-123", "t")


# ---------------------------------------------------------------- importing your own data
import base64
import io
import zipfile


def _up(kind, text, name="data.csv"):
    return {"kind": kind, "filename": name, "content_b64": base64.b64encode(text.encode()).decode(), "by": "Meera"}


def _xlsx(rows):
    """A tiny real .xlsx (shared strings + numbers) to prove Excel files are read."""
    strings, cells = [], []
    for r, row in enumerate(rows, start=1):
        cs = []
        for c, v in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if isinstance(v, (int, float)):
                cs.append(f'<c r="{ref}"><v>{v}</v></c>')
            else:
                strings.append(v)
                cs.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
        cells.append(f'<row r="{r}">{"".join(cs)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{"".join(cells)}</sheetData></worksheet>')
    return buf.getvalue()


def test_import_products_with_loose_headers_and_preview(client):
    csv_text = "Product Code,Product Name,Category,Storage,Min Temp,Max Temp,Shelf Life,Buffer\n" \
               "SKU-GHEE-11,Desi Ghee 1L Tin,Dairy,ambient,,,270,40\n" \
               "SKU-CURD-12,Curd 400g,Dairy,Chilled,2,6,14,30\n" \
               "SKU-BAD-13,Bad Curd,Dairy,COLD,,,14,30\n"
    p = client.post("/api/import/preview", json=_up("products", csv_text)).json()
    assert p["valid"] == 2 and p["error_count"] == 1 and p["errors"][0]["row"] == 4
    assert p["matched"]["sku_id"] == "Product Code"
    r = client.post("/api/import/apply", json=_up("products", csv_text))
    assert r.status_code == 400 and "need fixing" not in r.json()["error"] and "row(s)" in r.json()["error"]
    good = "\n".join(csv_text.splitlines()[:3]) + "\n"
    r = client.post("/api/import/apply", json=_up("products", good)).json()
    assert r["imported"] == 2 and r["new"] == 2 and r["backup"] and r["retraining"] in (True, False)
    from omnichain.db import connect
    with connect() as conn:
        assert conn.execute("SELECT storage, min_temp_c FROM skus WHERE sku_id='SKU-CURD-12'").fetchone()[:] == ("COLD", 2.0)


def test_import_prices_stock_and_sales_from_excel(client):
    client.post("/api/import/apply", json=_up("products", "sku_id,sku_name,shelf_life_days,storage\nSKU-GHEE-11,Desi Ghee,270,AMBIENT\n"))
    client.post("/api/import/apply", json=_up("suppliers", "supplier_id,name,origin_city,lat,lon\nSUP-11,Shree Dairy,Anand,22.56,72.93\n"))
    x = _xlsx([["Vendor Code", "SKU", "Rate", "MOQ", "Lead Time"], ["SUP-11", "SKU-GHEE-11", "₹5,400", 10, 4]])
    p = client.post("/api/import/apply", json={"kind": "prices", "filename": "prices.xlsx", "content_b64": base64.b64encode(x).decode(), "by": "M"}).json()
    assert p["imported"] == 1
    stock = "batch,sku,hub,qty,expiry\nLOT-1,SKU-GHEE-11,Central-Hub,60,31/08/2027\n"
    assert client.post("/api/import/apply", json=_up("stock", stock)).json()["imported"] == 1
    sales = "date,sku,qty,hub\n2026-12-01,SKU-GHEE-11,14,Central-Hub\n2026-12-01,SKU-GHEE-11,6,North-Hub\n2026-12-02,SKU-GHEE-11,9,Central-Hub\n"
    assert client.post("/api/import/apply", json=_up("sales", sales)).json()["imported"] == 3
    from omnichain.db import connect
    with connect() as conn:
        assert conn.execute("SELECT units FROM daily_sales WHERE sku_id='SKU-GHEE-11' AND sale_date='2026-12-01'").fetchone()[0] == 20
        assert conn.execute("SELECT COUNT(*) FROM hub_daily_sales WHERE sku_id='SKU-GHEE-11'").fetchone()[0] == 3
        b = conn.execute("SELECT bin_id, expiry_date FROM inventory_batches WHERE batch_id='LOT-1'").fetchone()
        assert b[0].startswith("CEN") and b[1] == "2027-08-31"
    assert "SKU-GHEE-11" in client.get("/api/import/export/products").text
    assert client.get("/api/import/template/sales").text.lstrip("﻿").startswith("sku_id,sale_date,units,hub_name")


def test_import_refuses_bad_references_and_missing_columns(client):
    r = client.post("/api/import/preview", json=_up("prices", "supplier_id,sku_id,unit_cost_inr,lead_time_days\nSUP-99,SKU-NOPE,10,2\n")).json()
    assert r["error_count"] == 1 and "doesn't exist" in r["errors"][0]["problems"][0]
    r = client.post("/api/import/preview", json=_up("sales", "foo,bar\n1,2\n"))
    assert r.status_code == 400 and "missing" in r.json()["error"]
    r = client.post("/api/import/preview", json=_up("sales", "sku_id,sale_date,units\nSKU-SNACK-07,2099-01-01,5\n")).json()
    assert "future" in r["errors"][0]["problems"][0]


# ---------------------------------------------------------------- management view
def test_management_view(client):
    d = client.get("/api/management").json()
    k = d["kpis"]
    assert k["stock_value"] > 0 and k["sales_30d"] > 0 and k["products"] == 5
    assert len(d["revenue_by_month"]) == 13 and d["revenue_by_month"][-1]["partial"]
    assert d["otif_by_month"] and all(p["stock_value"] >= 0 for p in d["products"])
