import json
from pathlib import Path

import pytest

from omnichain.services import OmniChainError
from omnichain.services.procurement import decide, draft_purchase_order, list_drafts

REASON = "Replace quarantined SHP-501 yogurt"


@pytest.mark.parametrize(
    "supplier, sku, qty, reason, match",
    [
        ("SUP-03", "SKU-PHARMA-09", 50, REASON, "not an approved supplier"),
        ("SUP-01", "SKU-DAIRY-01", 10, REASON, "minimum order"),
        ("SUP-01", "SKU-DAIRY-01", 50_000, REASON, "10,000-unit limit"),
        ("SUP-02", "SKU-PHARMA-09", 400, REASON, "exceeds the Rs"),            # Rs 28 lakh
        ("SUP-04", "SKU-DAIRY-01", 100, "x", "business reason"),
        ("SUP-99", "SKU-DAIRY-01", 100, REASON, "Supplier 'SUP-99' not found"),
        ("SUP-04", "SKU-NOPE", 100, REASON, "SKU 'SKU-NOPE' not found"),
    ],
)
def test_guardrails_refuse(conn, supplier, sku, qty, reason, match):
    with pytest.raises(OmniChainError, match=match):
        draft_purchase_order(conn, supplier, sku, qty, reason)
    assert list_drafts() == []


def test_valid_draft_is_written_pending_with_director_level(conn):
    res = draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 200, REASON)
    po = json.loads(Path(res["draft_file"]).read_text(encoding="utf-8"))
    assert po["status"] == "PENDING_APPROVAL"
    assert po["line_item"]["total_value_inr"] == 200 * 1090.0
    assert po["approval"]["required_level"] == "DIRECTOR"
    assert "NOT been sent" in res["message"]


def test_small_draft_needs_only_manager(conn):
    res = draft_purchase_order(conn, "SUP-03", "SKU-SNACK-07", 30, "Makhana below safety stock")
    assert res["po"]["approval"]["required_level"] == "MANAGER"


def test_duplicate_pending_draft_refused(conn):
    draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 200, REASON)
    with pytest.raises(OmniChainError, match="pending draft already exists"):
        draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 100, REASON)


def test_overbuying_perishables_warns(conn):
    res = draft_purchase_order(conn, "SUP-04", "SKU-PANEER-03", 400, "Stock up for wedding season")
    assert res["po"]["warnings"]


def test_human_approval_flow(conn):
    po_no = draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 200, REASON)["po"]["po_number"]
    decided = decide(po_no, approve=True, by="Priya Sharma", comment="ok")
    assert decided["status"] == "APPROVED"
    assert decided["approval"]["decided_by"] == "Priya Sharma"
    assert list_drafts("PENDING_APPROVAL") == []
    with pytest.raises(OmniChainError, match="already APPROVED"):
        decide(po_no, approve=False, by="Someone")
    # an approved PO is on order: drafting the same supplier + SKU again is refused
    with pytest.raises(OmniChainError, match="already approved"):
        draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 100, REASON)
    # a different supplier is allowed, with a warning that stock is already on order
    other = draft_purchase_order(conn, "SUP-01", "SKU-DAIRY-01", 100, REASON)
    assert any("already on order" in w for w in other["po"]["warnings"])


def test_rejected_draft_frees_the_pair(conn):
    po_no = draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 200, REASON)["po"]["po_number"]
    decide(po_no, approve=False, by="Priya Sharma")
    draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 100, REASON)


def test_approved_po_counts_as_incoming_stock(conn):
    from omnichain.services.inventory import forecast_stockout_and_expiry
    before = forecast_stockout_and_expiry(conn, "SKU-SNACK-07")
    qty = before["replenishment"]["suggested_order_qty"]
    po_no = draft_purchase_order(conn, "SUP-03", "SKU-SNACK-07", qty, "Makhana stockout")["po"]["po_number"]
    assert forecast_stockout_and_expiry(conn, "SKU-SNACK-07")["stock"]["on_order"] == []   # pending: not counted yet
    decide(po_no, approve=True, by="Arpit")
    after = forecast_stockout_and_expiry(conn, "SKU-SNACK-07")
    assert [o["po_number"] for o in after["stock"]["on_order"]] == [po_no]
    assert after["replenishment"]["suggested_order_qty"] < qty


def test_reset_archives_drafts_without_deleting(conn, isolated_env):
    from omnichain.reset import archive_drafts
    draft_purchase_order(conn, "SUP-04", "SKU-DAIRY-01", 200, REASON)
    assert archive_drafts() == 1
    assert list_drafts() == []
    assert len(list((isolated_env / "drafts" / "archive").rglob("PO-*.json"))) == 1


def test_reset_archives_activity_log(isolated_env):
    from omnichain.reset import archive_activity
    from omnichain.services.activity import log_event, read_events
    log_event("Arpit", "po_approved", "test")
    assert archive_activity() is True
    assert read_events() == []
    assert list((isolated_env / "drafts" / "archive").rglob("activity.jsonl"))
