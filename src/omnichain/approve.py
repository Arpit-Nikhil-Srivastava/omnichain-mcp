"""Human approval CLI for AI-drafted purchase orders. Not reachable by the AI.

    omnichain-approve list [--status PENDING_APPROVAL]
    omnichain-approve show    PO-DRAFT-...
    omnichain-approve approve PO-DRAFT-... --by "Priya Sharma" [--comment "..."]
    omnichain-approve reject  PO-DRAFT-... --by "Priya Sharma" --comment "Use SUP-04 instead"
"""

from __future__ import annotations

import argparse
import sys

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.procurement import decide, list_drafts


def main() -> None:
    p = argparse.ArgumentParser(description="Review AI-drafted purchase orders.")
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--status", choices=["PENDING_APPROVAL", "APPROVED", "REJECTED"])
    show = sub.add_parser("show")
    show.add_argument("po_number")
    for name in ("approve", "reject"):
        sp = sub.add_parser(name)
        sp.add_argument("po_number")
        sp.add_argument("--by", required=True, help="Your name (recorded on the PO)")
        sp.add_argument("--comment", default="")
    args = p.parse_args()

    try:
        if args.cmd == "list":
            rows = list_drafts(args.status)
            if not rows:
                print("No drafts.")
            for r in rows:
                print(f"{r['po_number']}  {r['status']:<17} {r['supplier_id']}  {r['sku_id']:<14} "
                      f"{r['quantity']:>6} units  Rs {r['total_value_inr']:>12,.0f}  needs {r['approval_level']}")
        elif args.cmd == "show":
            print((config.drafts_dir() / f"{args.po_number}.json").read_text(encoding="utf-8"))
        else:
            po = decide(args.po_number, args.cmd == "approve", args.by, args.comment)
            print(f"{po['po_number']} -> {po['status']} by {po['approval']['decided_by']}")
            if po["warnings"]:
                print("Warnings on this PO:\n  " + "\n  ".join(po["warnings"]))
    except (OmniChainError, FileNotFoundError) as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
