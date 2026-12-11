from omnichain import config
from omnichain.services.transfers import hub_position, suggest_transfers


def _find(res, sku):
    return next(s for s in res["suggestions"] if s["sku_id"] == sku)


def test_paneer_moves_to_the_hub_that_has_none(conn):
    t = _find(suggest_transfers(conn), "SKU-PANEER-03")
    assert (t["from_hub"], t["to_hub"]) == ("Central-Hub", "North-Hub")
    assert t["receiver_cover_days_now"] == 0 and t["urgency"] == "HIGH"
    assert t["needs_refrigerated_truck"] is True
    # freshest batch is sent; the donor keeps the batch that expires first (FEFO)
    assert [b["batch_id"] for b in t["batches"]] == ["BAT-109"]


def test_donor_keeps_enough_for_itself(conn):
    res = suggest_transfers(conn)
    for t in res["suggestions"]:
        assert t["donor_cover_days_after"] >= config.DONOR_KEEP_COVER_DAYS - 0.1
        assert t["receiver_cover_days_after"] > t["receiver_cover_days_now"]
        assert t["qty"] == sum(b["qty"] for b in t["batches"])


def test_makhana_comes_from_gurugram(conn):
    t = _find(suggest_transfers(conn), "SKU-SNACK-07")
    assert (t["from_hub"], t["to_hub"]) == ("North-Hub", "Central-Hub")


def test_no_transfer_when_no_hub_can_spare(conn):
    # Central has no insulin, but North needs its stock for itself
    res = suggest_transfers(conn, "SKU-PHARMA-09")
    assert res["suggestions"] == []
    hubs = {h["hub"]: h for h in res["hub_positions"][0]["hubs"]}
    assert hubs["Central-Hub"]["on_hand"] == 0 and hubs["North-Hub"]["inbound_soon"] == 100


def test_shares_sum_to_one(conn):
    pos = hub_position(conn, "SKU-DAIRY-01")
    assert abs(sum(h["demand_share"] for h in pos["hubs"].values()) - 1) < 0.01
