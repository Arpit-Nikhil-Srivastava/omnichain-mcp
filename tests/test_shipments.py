import httpx
import pytest

from omnichain.services import OmniChainError, weather
from omnichain.services.shipments import analyse_telemetry, audit_shipment


def _readings(temps):
    return [(f"2026-12-01T{i // 2:02d}:{(i % 2) * 30:02d}", t) for i, t in enumerate(temps)]


@pytest.mark.parametrize(
    "temps, verdict",
    [
        ([4.0] * 10, "OK"),
        ([4.0, 6.5, 4.0], "INSPECT"),                 # 30 min outside
        ([4.0, 6.5, 6.5, 4.0], "INSPECT"),            # exactly 60 min: not above the limit
        ([4.0, 6.5, 6.5, 6.5, 4.0], "QUARANTINE"),    # 90 min outside
        ([4.0, 8.5, 4.0], "QUARANTINE"),              # 2.5 C beyond max
        ([4.0, -0.5, 4.0], "QUARANTINE"),             # freezing is an excursion too
    ],
)
def test_telemetry_verdicts(temps, verdict):
    assert analyse_telemetry(_readings(temps), 2.0, 6.0)["verdict"] == verdict


def test_telemetry_counts_longest_run():
    res = analyse_telemetry(_readings([4, 7, 7, 4, 7, 4]), 2.0, 6.0)
    assert res["minutes_outside_range"] == 90
    assert res["longest_excursion_minutes"] == 60


def test_no_logger_data():
    assert analyse_telemetry([], 2.0, 6.0)["verdict"] == "NO_LOGGER_DATA"


async def test_planted_excursion_is_quarantined_and_overdue(conn):
    res = await audit_shipment(conn, "SHP-501")
    assert res["cold_chain"]["verdict"] == "QUARANTINE"
    assert res["cold_chain"]["peak_c"] == pytest.approx(8.4, abs=0.05)
    assert res["cold_chain"]["minutes_outside_range"] == 150
    assert res["timing"]["overdue_days"] == 1
    assert any("Quarantine" in a for a in res["recommended_actions"])


async def test_short_blip_only_needs_inspection(conn):
    res = await audit_shipment(conn, "SHP-506")
    assert res["cold_chain"]["verdict"] == "INSPECT"


async def test_ambient_and_short_shipment(conn):
    res = await audit_shipment(conn, "SHP-504")
    assert res["cold_chain"]["verdict"] == "NOT_COLD_CHAIN"
    assert res["timing"]["in_full"] is False
    assert any("Short-shipped by 20" in a for a in res["recommended_actions"])


async def test_unknown_shipment(conn):
    with pytest.raises(OmniChainError):
        await audit_shipment(conn, "SHP-000")


async def test_route_weather_flags_heat(conn, monkeypatch):
    monkeypatch.delenv("OMNICHAIN_OFFLINE")

    async def fake(client, lat, lon):
        return {"observed_at": "now", "temp_c": 41.0, "precip_mm": 0.0, "wind_kmh": 10.0}

    monkeypatch.setattr(weather, "fetch_current", fake)
    res = await audit_shipment(conn, "SHP-502")
    w = res["route_weather"]
    assert w["available"] and w["route_risk"] == "ELEVATED"
    assert len(w["checkpoints"]) == 3


async def test_weather_failure_does_not_break_audit(conn, monkeypatch):
    monkeypatch.delenv("OMNICHAIN_OFFLINE")

    async def boom(client, lat, lon):
        raise httpx.ConnectTimeout("timeout")

    monkeypatch.setattr(weather, "fetch_current", boom)
    res = await audit_shipment(conn, "SHP-502")
    assert res["route_weather"]["available"] is False
    assert res["cold_chain"]["verdict"] == "OK"
