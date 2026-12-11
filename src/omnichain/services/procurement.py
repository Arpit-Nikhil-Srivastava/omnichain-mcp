"""Guarded purchase-order drafting (human in the loop).

The AI can only create a DRAFT file in drafts/. It cannot approve, send or
change a PO: approval happens outside the AI, with `omnichain-approve`.

Guardrails on every draft:
  * supplier and SKU must exist, and the supplier must be set up to sell that SKU
  * quantity between the supplier's MOQ and PO_MAX_UNITS
  * value at most PO_MAX_VALUE_INR
  * a written business reason (audit trail)
  * no second pending draft for the same supplier + SKU (stops duplicate spam)
Soft warnings (draft still created): quantity beyond what can sell before expiry.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from omnichain import config
from omnichain.forecasting.predict import forecast_demand
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

PENDING = "PENDING_APPROVAL"
APPROVED = "APPROVED"
REJECTED = "REJECTED"


def _read(file: Path) -> dict:
    return json.loads(file.read_text(encoding="utf-8"))


def _write_atomic(file: Path, data: dict) -> None:
    from omnichain.safe_io import write_json
    write_json(file, data)


def list_drafts(status: str | None = None, details: bool = False) -> list[dict]:
    """Drafts newest first. details=True adds reason, warnings and the approval record."""
    folder = config.drafts_dir()
    if not folder.exists():
        return []
    out = []
    for f in sorted(folder.glob("PO-*.json"), reverse=True):
        po = _read(f)
        if status is None or po["status"] == status:
            row = {
                "po_number": po["po_number"],
                "status": po["status"],
                "supplier_id": po["supplier"]["supplier_id"],
                "sku_id": po["line_item"]["sku_id"],
                "quantity": po["line_item"]["quantity"],
                "total_value_inr": po["line_item"]["total_value_inr"],
                "approval_level": po["approval"]["required_level"],
                "created_at": po["created_at"],
                "decided_by": po["approval"].get("decided_by"),
            }
            if details:
                row.update(
                    supplier_name=po["supplier"]["name"],
                    sku_name=po["line_item"]["sku_name"],
                    unit_cost_inr=po["line_item"]["unit_cost_inr"],
                    reason=po["reason"],
                    requested_by=po["requested_by"],
                    expected_delivery=po["expected_delivery"],
                    warnings=po.get("warnings", []),
                    decided_at=po["approval"].get("decided_at"),
                    comment=po["approval"].get("comment"),
                    original_quantity=po.get("original_quantity"),
                )
            out.append(row)
    return out


def open_purchase_orders(sku_id: str | None = None) -> list[dict]:
    """Approved POs not yet due: stock that is already on order."""
    today = config.today().isoformat()
    return [d for d in list_drafts(APPROVED, details=True)
            if d["expected_delivery"] >= today and (sku_id is None or d["sku_id"] == sku_id)]


AI_REQUESTER = "AI assistant via MCP"


def _check_line(conn: sqlite3.Connection, supplier_id: str, sku_id: str, quantity: int):
    """Guardrails that apply to any quantity on any PO, whoever asks. Returns (supplier, sku, line, value)."""
    if not isinstance(quantity, int) or isinstance(quantity, bool):
        raise OmniChainError("quantity must be a whole number of units.")
    sup = conn.execute("SELECT * FROM suppliers WHERE supplier_id = ?", (supplier_id,)).fetchone()
    if sup is None:
        raise OmniChainError(f"Supplier '{supplier_id}' not found.")
    sku = conn.execute("SELECT * FROM skus WHERE sku_id = ?", (sku_id,)).fetchone()
    if sku is None:
        raise OmniChainError(f"SKU '{sku_id}' not found.")
    line = conn.execute("SELECT * FROM supplier_catalogue WHERE supplier_id = ? AND sku_id = ?",
                        (supplier_id, sku_id)).fetchone()
    if line is None:
        allowed = [r[0] for r in conn.execute("SELECT supplier_id FROM supplier_catalogue WHERE sku_id = ?", (sku_id,))]
        raise OmniChainError(f"{supplier_id} is not an approved supplier for {sku_id}. Approved: {', '.join(allowed) or 'none'}.")

    if quantity < line["moq_units"]:
        raise OmniChainError(f"Quantity {quantity} is below {supplier_id}'s minimum order of {line['moq_units']} units.")
    if quantity > config.PO_MAX_UNITS:
        raise OmniChainError(f"Quantity {quantity} exceeds the {config.PO_MAX_UNITS:,}-unit limit for AI-drafted POs.")
    value = round(quantity * line["unit_cost_inr"], 2)
    if value > config.PO_MAX_VALUE_INR:
        raise OmniChainError(f"PO value Rs {value:,.0f} exceeds the Rs {config.PO_MAX_VALUE_INR:,} limit for AI-drafted POs.")
    return sup, sku, line, value


def _level(value: float) -> str:
    return "DIRECTOR" if value > config.PO_DIRECTOR_APPROVAL_INR else "MANAGER"


def draft_purchase_order(conn: sqlite3.Connection, supplier_id: str, sku_id: str, quantity: int, reason: str,
                         requested_by: str = AI_REQUESTER) -> dict:
    """Same guardrails whether the AI or a person asks; only a person can approve."""
    if not reason or len(reason.strip()) < 10:
        raise OmniChainError("A business reason of at least 10 characters is required for the audit trail.")
    requested_by = (requested_by or "").strip()
    if not requested_by:
        raise OmniChainError("Please enter your name: every order is recorded.")
    sup, sku, line, value = _check_line(conn, supplier_id, sku_id, quantity)

    for d in list_drafts(PENDING):
        if d["supplier_id"] == supplier_id and d["sku_id"] == sku_id:
            raise OmniChainError(f"A pending draft already exists for {supplier_id} / {sku_id}: {d['po_number']}. "
                                 "Ask the approver to decide on it first.")
    on_order = open_purchase_orders(sku_id)
    for d in on_order:
        if d["supplier_id"] == supplier_id:
            raise OmniChainError(f"{d['po_number']} for {d['quantity']} units of {sku_id} from {supplier_id} is already "
                                 f"approved and due on {d['expected_delivery']}. Ordering again would double the order. "
                                 "Check forecast_stockout_and_expiry, which counts approved POs as incoming stock.")

    warnings = [f"{d['quantity']} units of this SKU are already on order from {d['supplier_name']} ({d['po_number']})."
                for d in on_order]
    today = config.today()
    fc = forecast_demand(conn, sku_id, start=today + timedelta(days=line["lead_time_days"]),
                         days=sku["shelf_life_days"] if sku["shelf_life_days"] <= 120 else 28)
    if sku["shelf_life_days"] <= 120:
        sellable = sum(u for _, u in fc.daily)
        if quantity > sellable:
            warnings.append(f"Quantity is more than forecast demand over the {sku['shelf_life_days']}-day shelf life "
                            f"(~{sellable:.0f} units); part of it may expire unsold.")

    level = _level(value)
    now = datetime.now()
    po_number = f"PO-DRAFT-{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4].upper()}"
    po = {
        "po_number": po_number,
        "status": PENDING,
        "created_at": now.isoformat(timespec="seconds"),
        "requested_by": requested_by,
        "reason": reason.strip(),
        "supplier": dict(sup),
        "line_item": {
            "sku_id": sku_id,
            "sku_name": sku["sku_name"],
            "quantity": quantity,
            "unit_cost_inr": line["unit_cost_inr"],
            "total_value_inr": value,
        },
        "expected_delivery": (today + timedelta(days=line["lead_time_days"])).isoformat(),
        "approval": {"required_level": level, "decided_by": None, "decided_at": None, "comment": None},
        "warnings": warnings,
    }
    folder = config.drafts_dir()
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"{po_number}.json"
    _write_atomic(file, po)
    log_event("AI assistant" if requested_by == AI_REQUESTER else requested_by, "po_drafted",
              f"Drafted {po_number}: {quantity} x {sku['sku_name']} from {sup['name']} (Rs {value:,.0f}). Reason: {reason.strip()}",
              po_number)
    return {
        "message": f"Draft {po_number} saved. It has NOT been sent to the supplier; a {level.lower()} must approve it.",
        "draft_file": str(file),
        "how_to_approve": f"omnichain-approve approve {po_number} --by \"<name>\"",
        "po": po,
    }


def decide(po_number: str, approve: bool, by: str, comment: str = "", quantity: int | None = None,
           conn: sqlite3.Connection | None = None, approver_role: str | None = None) -> dict:
    """Used only by people (dashboard and CLI), never exposed as an MCP tool.

    An approver may change the quantity when approving; the new quantity passes the same
    guardrails (MOQ, unit and value limits) and the approval level is worked out again.
    """
    file = config.drafts_dir() / f"{po_number}.json"
    if not file.exists():
        raise OmniChainError(f"{po_number} not found in {config.drafts_dir()}")
    po = _read(file)
    if po["status"] != PENDING:
        raise OmniChainError(f"{po_number} is already {po['status']}.")
    if not by.strip():
        raise OmniChainError("Approver name is required.")
    item = po["line_item"]
    changed = ""
    if approve and quantity is not None and quantity != item["quantity"]:
        if conn is None:
            raise OmniChainError("Changing the quantity needs a database connection.")
        _, _, line, value = _check_line(conn, po["supplier"]["supplier_id"], item["sku_id"], quantity)
        changed = f" (quantity changed from {item['quantity']} to {quantity})"
        po["original_quantity"] = item["quantity"]
        item.update(quantity=quantity, total_value_inr=value)
        po["approval"]["required_level"] = _level(value)
    if approve and approver_role is not None and po["approval"]["required_level"] == "DIRECTOR" \
            and approver_role not in ("director", "admin"):
        raise OmniChainError(f"This order is above Rs {config.PO_DIRECTOR_APPROVAL_INR:,.0f}, so a director must approve it. "
                             "You can reject it or lower the quantity.")
    po["status"] = APPROVED if approve else REJECTED
    po["approval"].update(decided_by=by.strip(), decided_at=datetime.now().isoformat(timespec="seconds"),
                          comment=comment or None)
    _write_atomic(file, po)
    verb = "Approved" if approve else "Rejected"
    log_event(by.strip(), "po_approved" if approve else "po_rejected",
              f"{verb} {po_number}: {item['quantity']} x {item['sku_name']} (Rs {item['total_value_inr']:,.0f}){changed}"
              + (f". Comment: {comment}" if comment else ""), po_number)
    return po


def undo_decision(po_number: str, by: str) -> dict:
    """Let the person who just approved or rejected a draft take it back, for a short time only."""
    file = config.drafts_dir() / f"{po_number}.json"
    if not file.exists():
        raise OmniChainError(f"{po_number} not found.")
    po = _read(file)
    if po["status"] == PENDING:
        raise OmniChainError(f"{po_number} is already waiting for a decision.")
    appr = po["approval"]
    if (appr.get("decided_by") or "").strip().lower() != (by or "").strip().lower():
        raise OmniChainError(f"Only {appr.get('decided_by')} can undo this decision.")
    decided = datetime.fromisoformat(appr["decided_at"])
    if (datetime.now() - decided).total_seconds() > config.PO_UNDO_SECONDS:
        raise OmniChainError(f"Too late to undo: decisions can be undone for {config.PO_UNDO_SECONDS // 60} minutes.")
    old = po["status"]
    if "original_quantity" in po:  # undo also undoes a quantity change
        item = po["line_item"]
        item["quantity"] = po.pop("original_quantity")
        item["total_value_inr"] = round(item["quantity"] * item["unit_cost_inr"], 2)
        po["approval"]["required_level"] = _level(item["total_value_inr"])
    po["status"] = PENDING
    appr.update(decided_by=None, decided_at=None, comment=None)
    _write_atomic(file, po)
    log_event(by.strip(), "po_undone", f"Undid the {old.lower()} decision on {po_number}; it is waiting for approval again.",
              po_number)
    return po
