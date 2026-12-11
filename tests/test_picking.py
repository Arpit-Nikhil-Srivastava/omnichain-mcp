import itertools
import random

import pytest

from omnichain.services import OmniChainError
from omnichain.services.picking import (
    DEPOT,
    held_karp,
    heuristic_route,
    list_pending_orders,
    plan_pick_route,
    route_length,
    walk_distance,
)


def test_walk_distance():
    assert walk_distance((1, 2), (1, 8)) == 12.0                    # same aisle: 6 racks x 2 m
    assert walk_distance((1, 2), (3, 2)) == 2 * 2 * 2 + 2 * 4       # out the front and back in
    assert walk_distance((1, 9), (2, 9)) == 2 * 2 * 2 + 4           # out the back is shorter
    assert walk_distance((2, 5), (4, 7)) == walk_distance((4, 7), (2, 5))


def _brute(locs, cold):
    best = None
    for perm in itertools.permutations(range(len(locs))):
        seen_cold = False
        ok = True
        for i in perm:
            if cold[i]:
                seen_cold = True
            elif seen_cold:
                ok = False
                break
        if ok:
            d = route_length([locs[i] for i in perm])
            best = d if best is None else min(best, d)
    return best


@pytest.mark.parametrize("seed", range(8))
def test_held_karp_is_optimal(seed):
    rng = random.Random(seed)
    n = rng.randint(2, 7)
    locs = [(rng.randint(1, 6), rng.randint(1, 10)) for _ in range(n)]
    cold = [rng.random() < 0.4 for _ in range(n)]
    order = held_karp(locs, cold)
    assert sorted(order) == list(range(n))
    assert route_length([locs[i] for i in order]) == pytest.approx(_brute(locs, cold))


def test_heuristic_visits_everything_and_respects_cold_last():
    rng = random.Random(1)
    locs = [(rng.randint(1, 8), rng.randint(1, 10)) for _ in range(15)]
    cold = [i % 3 == 0 for i in range(15)]
    order = heuristic_route(locs, cold)
    assert sorted(order) == list(range(15))
    first_cold = next(k for k, i in enumerate(order) if cold[i])
    assert all(cold[i] for i in order[first_cold:])


def test_wave_splits_batches_reports_shortfall_and_beats_s_shape(conn):
    res = plan_pick_route(conn, ["ORD-901", "ORD-902", "ORD-903", "ORD-904"])
    route = res["routes"][0]
    assert route["hub"] == "Central-Hub"
    assert route["distance_m"] <= route["baseline_s_shape_m"]
    picks = [p for stop in route["route"] for p in stop["picks"]]
    ord903_dairy = [p for p in picks if p["order_id"] == "ORD-903" and p["sku_id"] == "SKU-DAIRY-01"]
    assert {p["batch_id"] for p in ord903_dairy} == {"BAT-107", "BAT-101"}   # FEFO split
    assert sum(p["qty"] for p in ord903_dairy) == 50
    assert route["shortfalls"] == [
        {"order_id": "ORD-904", "sku_id": "SKU-SNACK-07", "requested": 30, "short_by": 7,
         "note": "Not enough unexpired stock in this hub after earlier lines in the wave."}
    ]


def test_cold_stops_come_last(conn):
    route = plan_pick_route(conn, ["ORD-901", "ORD-902", "ORD-903", "ORD-904"])["routes"][0]["route"]
    zones = [s["zone"] for s in route]
    assert zones == sorted(zones, key=lambda z: z == "cold room")


def test_orders_grouped_by_hub_and_unknowns_reported(conn):
    res = plan_pick_route(conn, ["ORD-905", "ORD-901", "ORD-999"])
    assert {r["hub"] for r in res["routes"]} == {"Central-Hub", "North-Hub"}
    assert res["orders_not_found"] == ["ORD-999"]


def test_no_valid_orders_raises(conn):
    with pytest.raises(OmniChainError):
        plan_pick_route(conn, ["ORD-999"])


def test_empty_order_list_plans_all_pending(conn):
    res = plan_pick_route(conn, [])
    planned = sorted(o for r in res["routes"] for o in r["orders"])
    assert planned == ["ORD-901", "ORD-902", "ORD-903", "ORD-904", "ORD-905"]


def test_list_pending_orders(conn):
    res = list_pending_orders(conn)
    assert res["count"] == 5
    assert res["orders"][0]["lines"][0]["sku_id"] == "SKU-DAIRY-01"
    assert list_pending_orders(conn, "North-Hub")["order_ids"] == ["ORD-905"]
    with pytest.raises(OmniChainError, match="Hub"):
        list_pending_orders(conn, "South-Hub")


def test_depot_is_front_of_aisle_one():
    assert DEPOT == (1, 0)
