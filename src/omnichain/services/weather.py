"""Live route weather from Open-Meteo (free, no API key).

Checks three points on the lane: origin, midpoint and destination hub.
Set OMNICHAIN_OFFLINE=1 to skip network calls (demos without internet).
"""

from __future__ import annotations

import asyncio
import os

import httpx

from omnichain import config

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


async def fetch_current(client: httpx.AsyncClient, lat: float, lon: float) -> dict:
    resp = await client.get(
        OPEN_METEO_URL,
        params={"latitude": lat, "longitude": lon, "current": "temperature_2m,precipitation,wind_speed_10m",
                "timezone": "Asia/Kolkata"},
    )
    resp.raise_for_status()
    cur = resp.json().get("current", {})
    return {
        "observed_at": cur.get("time"),
        "temp_c": cur.get("temperature_2m"),
        "precip_mm": cur.get("precipitation"),
        "wind_kmh": cur.get("wind_speed_10m"),
    }


def risk_flags(obs: dict) -> list[str]:
    flags = []
    if (obs.get("temp_c") or -99) >= config.WEATHER_HOT_C:
        flags.append(f"heat {obs['temp_c']} C: reefer under stress")
    if (obs.get("precip_mm") or 0) >= config.WEATHER_HEAVY_RAIN_MM:
        flags.append(f"heavy rain {obs['precip_mm']} mm: delay risk")
    if (obs.get("wind_kmh") or 0) >= config.WEATHER_HIGH_WIND_KMH:
        flags.append(f"wind {obs['wind_kmh']} km/h: delay risk")
    return flags


async def route_weather(origin: tuple[str, float, float], destination: tuple[str, float, float]) -> dict:
    """origin/destination = (label, lat, lon). Never raises: failures are reported in the result."""
    (o_name, o_lat, o_lon), (d_name, d_lat, d_lon) = origin, destination
    points = [
        (f"origin ({o_name})", o_lat, o_lon),
        ("midpoint", round((o_lat + d_lat) / 2, 4), round((o_lon + d_lon) / 2, 4)),
        (f"destination ({d_name})", d_lat, d_lon),
    ]
    if os.environ.get("OMNICHAIN_OFFLINE") == "1":
        return {"available": False, "reason": "Offline mode (OMNICHAIN_OFFLINE=1)"}
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            results = await asyncio.gather(*(fetch_current(client, lat, lon) for _, lat, lon in points))
    except Exception as exc:  # network down, timeout, API change: weather is optional context
        return {"available": False, "reason": f"Weather service unreachable: {type(exc).__name__}"}

    checkpoints = []
    for (label, lat, lon), obs in zip(points, results):
        checkpoints.append({"point": label, "lat": lat, "lon": lon, **obs, "risks": risk_flags(obs)})
    all_risks = [f"{c['point']}: {r}" for c in checkpoints for r in c["risks"]]
    return {
        "available": True,
        "source": "Open-Meteo current conditions",
        "checkpoints": checkpoints,
        "route_risk": "ELEVATED" if all_risks else "NORMAL",
        "risks": all_risks,
    }
