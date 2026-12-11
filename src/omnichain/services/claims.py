"""Supplier claims: getting money back for deliveries that weren't right.

Suggested automatically from deliveries in the last 90 days:

    SHORT        fewer units arrived than were ordered:   missing units x unit cost
    TEMPERATURE  the logger says the lot got too warm (quarantine): units received x unit cost
    LATE         the truck came after the promised date:  LATE_PENALTY_PCT_PER_DAY x days late
                 x the delivery's value (capped at 10%), as most supply contracts allow

A person raises the claim (OPEN), sends it to the supplier (SENT, with a ready
email), and records the outcome: SETTLED with the amount credited, or
REJECTED. Money recovered and claims still open are tracked per supplier and
feed the monthly supplier review.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event
from omnichain.services.common import next_id, who

KINDS = ("SHORT", "TEMPERATURE", "LATE", "DAMAGED")
WINDOW_DAYS = 90
LATE_CAP_PCT = 10.0


def suggestions(conn: sqlite3.Connection) -> list[dict]:
    from omnichain.cache import memo, state_key
    return memo("claim_suggestions", state_key(), lambda: _suggestions(conn))


def _suggestions(conn: sqlite3.Connection) -> list[dict]:
    from omnichain.services.shipments import VERDICT_QUARANTINE, cold_chain_status
    since = (config.today() - timedelta(days=WINDOW_DAYS)).isoformat()
    claimed = {(r[0], r[1]) for r in conn.execute("SELECT shipment_id, kind FROM supplier_claims WHERE shipment_id IS NOT NULL")}
    names = {r[0]: r[1] for r in conn.execute("SELECT supplier_id, name FROM suppliers")}
    skus = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT sku_id, sku_name, storage FROM skus")}
    pen = float(config.rule("LATE_PENALTY_PCT_PER_DAY"))
    out = []
    for s in conn.execute(
            """SELECT s.*, c.unit_cost_inr, k.storage, k.min_temp_c, k.max_temp_c
               FROM shipments s JOIN supplier_catalogue c USING (supplier_id, sku_id) JOIN skus k ON k.sku_id = s.sku_id
               WHERE s.status = 'DELIVERED' AND s.actual_arrival >= ?""", (since,)):
        cost = s["unit_cost_inr"]
        base = {"shipment_id": s["shipment_id"], "supplier_id": s["supplier_id"], "supplier_name": names.get(s["supplier_id"]),
                "sku_id": s["sku_id"], "sku_name": skus.get(s["sku_id"], ("?", ""))[0], "arrived": s["actual_arrival"]}
        short = s["qty_ordered"] - s["qty_received"]
        if short > 0 and (s["shipment_id"], "SHORT") not in claimed:
            out.append({**base, "kind": "SHORT", "units": short, "ordered": s["qty_ordered"], "amount_inr": round(short * cost),
                        "why": f"{short} of {s['qty_ordered']} units missing"})
        if skus.get(s["sku_id"], ("", ""))[1] == "COLD" and (s["shipment_id"], "TEMPERATURE") not in claimed:
            if cold_chain_status(conn, s)["verdict"] == VERDICT_QUARANTINE:
                out.append({**base, "kind": "TEMPERATURE", "units": s["qty_received"],
                            "amount_inr": round(s["qty_received"] * cost), "why": "logger shows the lot got too warm"})
        late = (date.fromisoformat(s["actual_arrival"]) - date.fromisoformat(s["expected_arrival"])).days
        if late > 0 and pen > 0 and (s["shipment_id"], "LATE") not in claimed:
            pct = min(LATE_CAP_PCT, pen * late)
            out.append({**base, "kind": "LATE", "units": 0, "late_days": late, "penalty_pct": pct,
                        "amount_inr": round(s["qty_received"] * cost * pct / 100),
                        "why": f"{late} day(s) late: {pct:g}% of the delivery's value"})
    out.sort(key=lambda c: -c["amount_inr"])
    return out


def raise_claim(conn: sqlite3.Connection, shipment_id: str, kind: str, by: str, amount_inr: float | None = None,
                note: str = "") -> dict:
    by = who(by)
    kind = (kind or "").upper()
    if kind not in KINDS:
        raise OmniChainError(f"Kind must be one of {', '.join(KINDS)}.")
    s = conn.execute("SELECT * FROM shipments WHERE shipment_id = ?", (shipment_id,)).fetchone()
    if s is None:
        raise OmniChainError(f"Shipment {shipment_id} not found.")
    if conn.execute("SELECT 1 FROM supplier_claims WHERE shipment_id = ? AND kind = ?", (shipment_id, kind)).fetchone():
        raise OmniChainError(f"A {kind.lower()} claim for {shipment_id} already exists.")
    sug = next((c for c in suggestions(conn) if c["shipment_id"] == shipment_id and c["kind"] == kind), None)
    amount = float(amount_inr) if amount_inr is not None else (sug["amount_inr"] if sug else None)
    if amount is None or amount < 0:
        raise OmniChainError("Enter the amount to claim.")
    cid = next_id(conn, "supplier_claims", "claim_id", "CLM", 101)
    conn.execute("INSERT INTO supplier_claims VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (cid, s["supplier_id"], shipment_id, s["sku_id"], kind, (sug or {}).get("units", 0), round(amount, 2), "OPEN",
                  config.today().isoformat(), by, None, None, None, (note or (sug or {}).get("why") or "").strip()[:300] or None))
    conn.commit()
    log_event(by, "claim_raised", f"Raised claim {cid} with {s['supplier_id']} for {shipment_id} ({kind.lower()}): Rs {amount:,.0f}", cid)
    return get_claim(conn, cid)


def get_claim(conn: sqlite3.Connection, claim_id: str) -> dict:
    c = conn.execute("""SELECT c.*, s.name AS supplier_name, k.sku_name FROM supplier_claims c
                        JOIN suppliers s USING (supplier_id) LEFT JOIN skus k USING (sku_id) WHERE claim_id = ?""",
                     (claim_id,)).fetchone()
    if c is None:
        raise OmniChainError(f"Claim {claim_id} not found.")
    d = dict(c)
    d["email"] = (f"Subject: Claim {d['claim_id']} for delivery {d['shipment_id']}\n\n"
                  f"Dear {d['supplier_name']} team,\n\nFor delivery {d['shipment_id']} ({d['sku_name']}), we are claiming "
                  f"Rs {d['amount_inr']:,.0f}: {d['note'] or d['kind'].lower()}.\nPlease issue a credit note against our next "
                  f"invoice, or reply with your view by {(config.today() + timedelta(days=7)):%d %b %Y}.\n\nRegards,\n"
                  "OmniChain Foods Pvt. Ltd.")
    return d


def update_claim(conn: sqlite3.Connection, claim_id: str, action: str, by: str, settled_inr: float | None = None,
                 note: str = "") -> dict:
    by = who(by)
    c = get_claim(conn, claim_id)
    action = (action or "").lower()
    today = config.today().isoformat()
    if action == "sent":
        if c["status"] != "OPEN":
            raise OmniChainError(f"{claim_id} is {c['status'].lower()}.")
        conn.execute("UPDATE supplier_claims SET status = 'SENT', sent_on = ? WHERE claim_id = ?", (today, claim_id))
        text = f"Sent claim {claim_id} to {c['supplier_name']}"
    elif action in ("settled", "rejected"):
        if c["status"] not in ("OPEN", "SENT"):
            raise OmniChainError(f"{claim_id} is already {c['status'].lower()}.")
        amount = None
        if action == "settled":
            try:
                amount = float(settled_inr)
            except (TypeError, ValueError):
                raise OmniChainError("Enter the amount the supplier credited.") from None
            if not 0 <= amount <= c["amount_inr"] * 1.5:
                raise OmniChainError("The credited amount looks wrong.")
        conn.execute("UPDATE supplier_claims SET status = ?, closed_on = ?, settled_inr = ?, "
                     "note = COALESCE(note || ' | ', '') || ? WHERE claim_id = ?",
                     (action.upper(), today, amount, (note or action).strip()[:200], claim_id))
        text = (f"Claim {claim_id}: {c['supplier_name']} credited Rs {amount:,.0f} of Rs {c['amount_inr']:,.0f}"
                if action == "settled" else f"Claim {claim_id} rejected by {c['supplier_name']}")
    else:
        raise OmniChainError("Action must be sent, settled or rejected.")
    conn.commit()
    log_event(by, f"claim_{action}", text + (f". {note.strip()}" if note and note.strip() else ""), claim_id)
    return get_claim(conn, claim_id)


def list_claims(conn: sqlite3.Connection) -> dict:
    rows = [dict(r) for r in conn.execute(
        """SELECT c.*, s.name AS supplier_name, k.sku_name FROM supplier_claims c JOIN suppliers s USING (supplier_id)
           LEFT JOIN skus k USING (sku_id) ORDER BY c.created_on DESC, c.claim_id DESC""")]
    sug = suggestions(conn)
    year = config.today().strftime("%Y")
    by_sup: dict[str, dict] = {}
    for r in rows:
        b = by_sup.setdefault(r["supplier_id"], {"supplier_id": r["supplier_id"], "supplier_name": r["supplier_name"],
                                                "open_inr": 0.0, "recovered_inr": 0.0, "claims": 0})
        b["claims"] += 1
        if r["status"] in ("OPEN", "SENT"):
            b["open_inr"] += r["amount_inr"]
        if r["status"] == "SETTLED":
            b["recovered_inr"] += r["settled_inr"] or 0
    return {"claims": rows, "suggestions": sug[:60], "suggestions_total": len(sug),
            "suggested_inr": round(sum(c["amount_inr"] for c in sug)),
            "open_inr": round(sum(r["amount_inr"] for r in rows if r["status"] in ("OPEN", "SENT"))),
            "recovered_year_inr": round(sum(r["settled_inr"] or 0 for r in rows if r["status"] == "SETTLED"
                                            and (r["closed_on"] or "").startswith(year))),
            "by_supplier": sorted(by_sup.values(), key=lambda b: -b["open_inr"]),
            "penalty_pct_per_day": config.rule("LATE_PENALTY_PCT_PER_DAY"), "window_days": WINDOW_DAYS}
