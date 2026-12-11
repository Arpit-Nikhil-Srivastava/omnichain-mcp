"""Batch picking: FEFO allocation across bins + walking-route optimisation.

Warehouse model: parallel aisles numbered 1..N, racks 1..R along each aisle,
cross-aisles at the front (rack 0) and back (rack R+1). The picker starts and
ends at the depot at the front of aisle 1. Moving between aisles means going
out through the front or the back, whichever is shorter.

Routing:
  * up to EXACT_ROUTE_MAX_STOPS stops: exact optimum (Held-Karp dynamic programming)
  * more stops: nearest neighbour + 2-opt improvement
  * cold_items_last=True: all ambient stops come before any cold-room stop,
    so chilled goods spend the least time out of the cold room
Every route is compared with the S-shape (serpentine) route most warehouses
use and with picking in the order the lines were listed.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from omnichain import config
from omnichain.services import OmniChainError

DEPOT = (1, 0)  # (aisle, rack): front cross-aisle at aisle 1


@dataclass
class Stop:
    bin_id: str
    aisle: int
    rack: int
    cold: bool
    picks: list[dict] = field(default_factory=list)

    @property
    def loc(self) -> tuple[int, int]:
        return (self.aisle, self.rack)


def walk_distance(a: tuple[int, int], b: tuple[int, int]) -> float:
    """Metres between two (aisle, rack) locations."""
    (a1, r1), (a2, r2) = a, b
    if a1 == a2:
        return abs(r1 - r2) * config.RACK_SPACING_M
    back = config.RACKS_PER_AISLE + 1
    vertical = min(r1 + r2, (back - r1) + (back - r2))
    return vertical * config.RACK_SPACING_M + abs(a1 - a2) * config.AISLE_SPACING_M


def route_length(locs: list[tuple[int, int]]) -> float:
    path = [DEPOT, *locs, DEPOT]
    return sum(walk_distance(path[i], path[i + 1]) for i in range(len(path) - 1))


def held_karp(locs: list[tuple[int, int]], cold: list[bool]) -> list[int]:
    """Exact shortest depot->all stops->depot tour; cold stops only after every ambient stop."""
    n = len(locs)
    if n == 0:
        return []
    ambient_mask = sum(1 << i for i in range(n) if not cold[i])
    INF = float("inf")
    dp = [[INF] * n for _ in range(1 << n)]
    parent = [[-1] * n for _ in range(1 << n)]

    def allowed(mask: int, j: int) -> bool:
        return not cold[j] or (mask & ambient_mask) == ambient_mask

    for j in range(n):
        if allowed(0, j):
            dp[1 << j][j] = walk_distance(DEPOT, locs[j])
    for mask in range(1 << n):
        for j in range(n):
            cost = dp[mask][j]
            if cost == INF:
                continue
            for k in range(n):
                if mask & (1 << k) or not allowed(mask, k):
                    continue
                nm = mask | (1 << k)
                c = cost + walk_distance(locs[j], locs[k])
                if c < dp[nm][k]:
                    dp[nm][k] = c
                    parent[nm][k] = j
    full = (1 << n) - 1
    last = min(range(n), key=lambda j: dp[full][j] + walk_distance(locs[j], DEPOT))
    order, mask = [], full
    while last != -1:
        order.append(last)
        prev = parent[mask][last]
        mask ^= 1 << last
        last = prev
    return order[::-1]


def _nn_two_opt(locs: list[tuple[int, int]], start: tuple[int, int]) -> list[int]:
    """Nearest neighbour from `start`, then 2-opt until no improvement."""
    left = set(range(len(locs)))
    order, cur = [], start
    while left:
        nxt = min(left, key=lambda i: walk_distance(cur, locs[i]))
        order.append(nxt)
        left.remove(nxt)
        cur = locs[nxt]

    def length(o: list[int]) -> float:
        path = [start, *[locs[i] for i in o], DEPOT]
        return sum(walk_distance(path[i], path[i + 1]) for i in range(len(path) - 1))

    improved = True
    while improved:
        improved = False
        for i in range(len(order) - 1):
            for j in range(i + 1, len(order)):
                cand = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                if length(cand) < length(order) - 1e-9:
                    order, improved = cand, True
    return order


def heuristic_route(locs: list[tuple[int, int]], cold: list[bool]) -> list[int]:
    amb = [i for i in range(len(locs)) if not cold[i]]
    col = [i for i in range(len(locs)) if cold[i]]
    amb_order = [amb[i] for i in _nn_two_opt([locs[i] for i in amb], DEPOT)]
    start = locs[amb_order[-1]] if amb_order else DEPOT
    col_order = [col[i] for i in _nn_two_opt([locs[i] for i in col], start)]
    return amb_order + col_order


def s_shape_order(stops: list[Stop]) -> list[Stop]:
    """Serpentine: aisles left to right, up one aisle and down the next."""
    by_aisle: dict[int, list[Stop]] = defaultdict(list)
    for s in stops:
        by_aisle[s.aisle].append(s)
    out = []
    for k, aisle in enumerate(sorted(by_aisle)):
        out += sorted(by_aisle[aisle], key=lambda s: s.rack, reverse=bool(k % 2))
    return out


def _allocate(conn: sqlite3.Connection, hub: str, lines: list[sqlite3.Row], today: date) -> tuple[dict[str, Stop], list[dict]]:
    """FEFO allocation of every order line to batches in this hub. Splits lines across batches."""
    remaining: dict[str, int] = {}
    stops: dict[str, Stop] = {}
    shortfalls = []
    for line in lines:
        need = line["quantity"]
        batches = conn.execute(
            """SELECT b.batch_id, b.bin_id, b.quantity_on_hand, b.expiry_date, w.aisle, w.rack, w.is_cold_storage
               FROM inventory_batches b JOIN warehouse_bins w USING (bin_id)
               WHERE b.sku_id = ? AND w.hub_name = ? AND b.expiry_date >= ? AND b.quantity_on_hand > 0
               ORDER BY b.expiry_date, b.batch_id""",
            (line["sku_id"], hub, today.isoformat()),
        ).fetchall()
        for b in batches:
            if need == 0:
                break
            left = remaining.setdefault(b["batch_id"], b["quantity_on_hand"])
            take = min(left, need)
            if take == 0:
                continue
            remaining[b["batch_id"]] -= take
            need -= take
            stop = stops.setdefault(b["bin_id"], Stop(b["bin_id"], b["aisle"], b["rack"], bool(b["is_cold_storage"])))
            stop.picks.append({"order_id": line["order_id"], "sku_id": line["sku_id"], "batch_id": b["batch_id"],
                               "qty": take, "expiry_date": b["expiry_date"]})
        if need:
            shortfalls.append({"order_id": line["order_id"], "sku_id": line["sku_id"],
                               "requested": line["quantity"], "short_by": need,
                               "note": "Not enough unexpired stock in this hub after earlier lines in the wave."})
    return stops, shortfalls


def list_pending_orders(conn: sqlite3.Connection, hub: str | None = None) -> dict:
    """Pending sales orders with their lines, optionally for one hub."""
    hubs = [r[0] for r in conn.execute("SELECT hub_name FROM hubs ORDER BY 1")]
    if hub is not None and hub not in hubs:
        raise OmniChainError(f"Hub '{hub}' not found. Hubs: {', '.join(hubs)}")
    rows = conn.execute(
        "SELECT * FROM sales_orders WHERE status = 'PENDING' AND (? IS NULL OR hub_name = ?) ORDER BY order_id",
        (hub, hub),
    ).fetchall()
    orders = []
    for o in rows:
        lines = conn.execute(
            """SELECT l.line_no, l.sku_id, s.sku_name, l.quantity FROM sales_order_lines l
               JOIN skus s USING (sku_id) WHERE l.order_id = ? ORDER BY l.line_no""",
            (o["order_id"],),
        ).fetchall()
        orders.append({"order_id": o["order_id"], "hub": o["hub_name"], "customer": o["customer"],
                       "created_on": o["created_on"], "lines": [dict(l) for l in lines]})
    return {"count": len(orders), "order_ids": [o["order_id"] for o in orders], "orders": orders}


def plan_pick_route(conn: sqlite3.Connection, order_ids: list[str] | None = None, cold_items_last: bool = True) -> dict:
    if not order_ids:  # nothing given: plan one wave for every pending order
        order_ids = list_pending_orders(conn)["order_ids"]
        if not order_ids:
            raise OmniChainError("There are no pending orders to pick.")
    order_ids = list(dict.fromkeys(order_ids))          # de-duplicate, keep given order
    marks = ",".join("?" for _ in order_ids)
    found = {r["order_id"]: r for r in conn.execute(f"SELECT * FROM sales_orders WHERE order_id IN ({marks})", order_ids)}
    not_found = [o for o in order_ids if o not in found]
    not_pending = [{"order_id": o, "status": found[o]["status"]} for o in order_ids if o in found and found[o]["status"] != "PENDING"]
    usable = [o for o in order_ids if o in found and found[o]["status"] == "PENDING"]
    if not usable:
        raise OmniChainError(f"No pending orders to pick. Not found: {not_found}; not pending: {not_pending}")

    today = config.today()
    by_hub: dict[str, list[str]] = defaultdict(list)
    for o in usable:
        by_hub[found[o]["hub_name"]].append(o)

    routes = []
    for hub, oids in by_hub.items():
        lines = []
        for o in oids:  # keep the caller's order sequence: earlier orders get first claim on stock
            lines += conn.execute("SELECT * FROM sales_order_lines WHERE order_id = ? ORDER BY line_no", (o,)).fetchall()
        stops_by_bin, shortfalls = _allocate(conn, hub, lines, today)
        stops = list(stops_by_bin.values())        # insertion order = "as listed"
        locs = [s.loc for s in stops]
        cold = [s.cold and cold_items_last for s in stops]

        if len(stops) <= config.EXACT_ROUTE_MAX_STOPS:
            order, algo = held_karp(locs, cold), "exact (Held-Karp dynamic programming)"
        else:
            order, algo = heuristic_route(locs, cold), "nearest neighbour + 2-opt"
        best = [stops[i] for i in order]
        best_m = route_length([s.loc for s in best])
        if cold_items_last:  # baseline obeys the same rule, so the comparison is fair
            s_shape = s_shape_order([s for s in stops if not s.cold]) + s_shape_order([s for s in stops if s.cold])
        else:
            s_shape = s_shape_order(stops)
        s_m = route_length([s.loc for s in s_shape])
        listed_m = route_length(locs)

        seq, walked, prev = [], 0.0, DEPOT
        for i, s in enumerate(best, 1):
            walked += walk_distance(prev, s.loc)
            seq.append({"step": i, "bin_id": s.bin_id, "aisle": s.aisle, "rack": s.rack,
                        "zone": "cold room" if s.cold else "ambient", "walked_m": round(walked, 1), "picks": s.picks})
            prev = s.loc
        routes.append({
            "hub": hub,
            "orders": oids,
            "total_stops": len(best),
            "route": seq,
            "distance_m": round(best_m, 1),
            "baseline_s_shape_m": round(s_m, 1),
            "baseline_as_listed_m": round(listed_m, 1),
            "saving_vs_s_shape_pct": round((s_m - best_m) / s_m * 100, 1) if s_m else 0.0,
            "algorithm": algo,
            "constraint": "ambient stops first, cold-room stops last" if cold_items_last else "none",
            "shortfalls": shortfalls,
        })
    return {
        "picking_date": today.isoformat(),
        "layout": (f"{config.RACKS_PER_AISLE} racks per aisle, {config.RACK_SPACING_M} m between racks, "
                   f"{config.AISLE_SPACING_M} m between aisles, start/end at front of aisle 1"),
        "routes": routes,
        "orders_not_found": not_found,
        "orders_not_pending": not_pending,
    }


def confirm_picked(conn: sqlite3.Connection, order_ids: list[str], by: str, cold_items_last: bool = True) -> dict:
    """A picker finished the wave: take the picked units out of their batches and mark the orders PICKED.

    Uses exactly the allocation the route shows (FEFO), so the shelf matches the screen.
    Orders with a shortfall are still marked PICKED; the shortfall is reported and logged.
    """
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every pick is recorded.")
    plan = plan_pick_route(conn, order_ids, cold_items_last)
    taken, done, shortfalls = 0, [], []
    for route in plan["routes"]:
        for stop in route["route"]:
            for p in stop["picks"]:
                cur = conn.execute("UPDATE inventory_batches SET quantity_on_hand = quantity_on_hand - ? "
                                   "WHERE batch_id = ? AND quantity_on_hand >= ?", (p["qty"], p["batch_id"], p["qty"]))
                if cur.rowcount != 1:
                    conn.rollback()
                    raise OmniChainError(f"Stock in {p['batch_id']} changed while picking; refresh and try again.")
                taken += p["qty"]
        done += route["orders"]
        shortfalls += route["shortfalls"]
    conn.executemany("UPDATE sales_orders SET status = 'PICKED' WHERE order_id = ?", [(o,) for o in done])
    from omnichain.services.custorders import set_picked_info
    set_picked_info(conn, done, by)
    conn.commit()
    from omnichain.services.activity import log_event
    short_txt = "; ".join(f"{s['order_id']} short {s['short_by']} x {s['sku_id']}" for s in shortfalls)
    log_event(by, "picked", f"Picked {len(done)} order(s) ({', '.join(done)}), {taken} units taken from stock"
              + (f". Short: {short_txt}" if short_txt else ""), ",".join(done))
    return {"picked_orders": done, "units_taken": taken, "shortfalls": shortfalls}
