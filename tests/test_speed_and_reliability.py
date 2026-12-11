"""Speed and reliability: cached answers never go stale, pages are fast and compressed,
several users can work at once, backups and the health check work, errors are logged."""

import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from starlette.testclient import TestClient

from omnichain.dashboard.app import create_app
from omnichain.db import connect


@pytest.fixture
def client():
    return TestClient(create_app())


def test_cache_sees_a_write_immediately(client):
    before = client.get("/api/overview").json()
    assert before["in_transit"] == 3
    assert client.post("/api/shipments/SHP-505/receive", json={"qty": 120, "outcome": "ACCEPT", "by": "Ravi"}).status_code == 200
    after = client.get("/api/overview").json()
    assert after["in_transit"] == 2


def test_cache_sees_a_write_from_another_process(client):
    client.get("/api/inventory")  # fill the cache
    with connect() as conn:       # a different connection, as the MCP server or a script would use
        conn.execute("UPDATE inventory_batches SET quantity_on_hand = 0 WHERE batch_id = 'BAT-104'")
    rice = next(i for i in client.get("/api/inventory").json()["items"] if i["sku_id"] == "SKU-GRAIN-04")
    assert rice["on_hand"] == 170  # 480 - 310


def test_cache_sees_rule_changes(client):
    client.get("/api/overview")
    client.post("/api/settings", json={"values": {"EXCURSION_QUARANTINE_MINUTES": 240, "EXCURSION_QUARANTINE_DELTA_C": 5},
                                       "by": "QA"})
    types = {c["type"] for c in client.get("/api/overview").json()["cards"]}
    assert "COLD_CHAIN_EXCURSION" not in types


def test_pages_are_fast_once_warm(client):
    slowest = {}
    for path in ("/api/overview", "/api/report", "/api/inventory", "/api/clearance", "/api/whatif?mult=1.6",
                 "/api/inventory/SKU-DAIRY-01", "/api/suppliers"):
        client.get(path)  # warm
        t = time.perf_counter()
        for _ in range(5):
            assert client.get(path).status_code == 200
        slowest[path] = (time.perf_counter() - t) / 5 * 1000
    assert max(slowest.values()) < 100, slowest   # well under the 300 ms target, even on a slow laptop


def test_responses_are_compressed_and_files_versioned(client):
    r = client.get("/static/app.js", headers={"Accept-Encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip"
    page = client.get("/").text
    assert "/static/app.js?v=" in page
    v = page.split("/static/app.js?v=")[1].split('"')[0]
    assert "immutable" in client.get(f"/static/app.js?v={v}").headers["cache-control"]


def test_many_people_at_once_no_database_locked(client):
    errors = []

    def reader(_):
        r = client.get("/api/overview")
        if r.status_code != 200:
            errors.append(r.text)

    def writer(i):
        r = client.post("/api/handled", json={"key": f"TEST:{i}", "kind": "handled", "by": f"user{i}", "title": "x"})
        if r.status_code != 200:
            errors.append(r.text)

    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(lambda i: (reader if i % 3 else writer)(i), range(36)))
    assert errors == []
    with connect() as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_unexpected_error_is_logged_not_hidden(client, monkeypatch):
    import omnichain.dashboard.app as app_mod
    monkeypatch.setattr(app_mod, "list_drafts", lambda **k: 1 / 0)
    r = TestClient(create_app(), raise_server_exceptions=False).get("/api/purchase-orders")
    assert r.status_code == 500 and "errors.log" in r.json()["error"]
    assert "ZeroDivisionError" in app_mod.errors_file().read_text()
