"""Business rules people can change: safe ranges, live effect, audit trail."""

import pytest

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import read_events
from omnichain.services.procurement import draft_purchase_order
from omnichain.services.settings import current_rules, reset_rules, rules_summary, update_rules
from omnichain.services.shipments import cold_chain_status, shipment_row


def test_defaults_when_nothing_saved():
    rules = current_rules()
    assert rules["changed_count"] == 0
    flat = {r["key"]: r for g in rules["groups"] for r in g["rules"]}
    assert flat["PO_DIRECTOR_APPROVAL_INR"]["value"] == 100_000
    assert config.PO_MAX_UNITS == 10_000


def test_change_is_saved_logged_and_used_live(conn):
    out = update_rules({"PO_DIRECTOR_APPROVAL_INR": 50_000}, by="Arpit")
    assert out["changes"][0]["from"] == 100_000 and out["changes"][0]["to"] == 50_000
    assert config.PO_DIRECTOR_APPROVAL_INR == 50_000
    ev = read_events(5)[0]
    assert ev["actor"] == "Arpit" and ev["kind"] == "settings_changed" and "Rs 1,00,000" not in ev["summary"]
    assert "Director approval above" in ev["summary"]
    # a Rs 62,400 draft (60 x Rs 1,040) now needs a director
    po = draft_purchase_order(conn, "SUP-01", "SKU-DAIRY-01", 60, "Replace quarantined SHP-501 yogurt")["po"]
    assert 50_000 < po["line_item"]["total_value_inr"] < 100_000
    assert po["approval"]["required_level"] == "DIRECTOR"


def test_quarantine_rule_changes_the_verdict(conn):
    row = shipment_row(conn, "SHP-501")
    assert cold_chain_status(conn, row)["verdict"] == "QUARANTINE"
    update_rules({"EXCURSION_QUARANTINE_MINUTES": 240, "EXCURSION_QUARANTINE_DELTA_C": 5}, by="QA lead")
    assert cold_chain_status(conn, row)["verdict"] == "INSPECT"


@pytest.mark.parametrize("values, match", [
    ({"PO_MAX_VALUE_INR": 50_000_000}, "between"),
    ({"PO_MAX_UNITS": "lots"}, "must be a number"),
    ({"PO_MAX_UNITS": True}, "must be a number"),
    ({"NOT_A_RULE": 1}, "Unknown setting"),
    ({"PO_DIRECTOR_APPROVAL_INR": 3_000_000}, "cannot be higher"),
    ({"TRANSFER_TRIGGER_COVER_DAYS": 9}, "topped up to more days"),
    ({}, "Nothing to save"),
])
def test_unsafe_values_are_refused(values, match):
    with pytest.raises(OmniChainError, match=match):
        update_rules(values, by="Arpit")
    assert current_rules()["changed_count"] == 0


def test_name_is_required():
    with pytest.raises(OmniChainError, match="name"):
        update_rules({"PO_MAX_UNITS": 500}, by="  ")


def test_reset_and_ai_view():
    update_rules({"PO_MAX_UNITS": 500, "NEAR_EXPIRY_DAYS": 3}, by="Arpit")
    assert current_rules()["changed_count"] == 2
    view = {r["key"]: r for r in rules_summary()["rules"]}
    assert view["PO_MAX_UNITS"]["value"] == 500 and view["PO_MAX_UNITS"]["changed_by_people"]
    reset_rules("Arpit")
    assert current_rules()["changed_count"] == 0 and config.PO_MAX_UNITS == 10_000
    assert read_events(1)[0]["summary"] == "Put every rule back to its default."


def test_corrupt_settings_file_falls_back_to_defaults():
    config.settings_path().write_text("{not json", encoding="utf-8")
    assert config.PO_MAX_UNITS == 10_000
