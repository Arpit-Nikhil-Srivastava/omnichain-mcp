"""What people have already dealt with: handled or snoozed issues, finished clearance actions.

Stored in data/handled.json as {key: record}. A key is "<ALERT_TYPE>:<ref>" for an
issue on Today, or "CLEARANCE:<batch>" for a clearance action.

  handled  -> hidden for the rest of that day (it comes back tomorrow if the
              problem is still there, so nothing is silently forgotten)
  snoozed  -> hidden until the chosen date
  done     -> clearance action carried out (kept for the record)

Every change is written to the activity log with the person's name.
"""

from __future__ import annotations

import json
from datetime import date, datetime

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

KINDS = ("handled", "snoozed", "done")


def _file():
    return config.home_dir() / "data" / "handled.json"


def _read() -> dict:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(data: dict) -> None:
    f = _file()
    from omnichain.safe_io import write_json
    write_json(f, data)


def is_active(rec: dict, today: date | None = None) -> bool:
    today = today or config.today()
    if rec["kind"] == "snoozed":
        return date.fromisoformat(rec["until"]) > today
    if rec["kind"] == "handled":
        return rec["on"] == today.isoformat()
    return True  # done stays done


def active() -> dict:
    """Records that currently hide an issue or mark a clearance action as done."""
    today = config.today()
    return {k: v for k, v in _read().items() if is_active(v, today)}


def mark(key: str, kind: str, by: str, note: str = "", until: str | None = None, title: str = "") -> dict:
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every action is recorded.")
    if kind not in KINDS:
        raise OmniChainError(f"kind must be one of {', '.join(KINDS)}.")
    if not key or ":" not in key:
        raise OmniChainError("Unknown item.")
    today = config.today()
    rec = {"kind": kind, "by": by, "note": (note or "").strip()[:300], "on": today.isoformat(),
           "at": datetime.now().isoformat(timespec="seconds"), "title": (title or "")[:200]}
    if kind == "snoozed":
        try:
            u = date.fromisoformat(until or "")
        except ValueError:
            raise OmniChainError("Pick the date to bring it back.") from None
        if u <= today or (u - today).days > 30:
            raise OmniChainError("Snooze until a date between tomorrow and 30 days from now.")
        rec["until"] = u.isoformat()
    from omnichain.safe_io import LOCK
    with LOCK:   # two people clicking at once must not lose each other's change
        data = _read()
        data[key] = rec
        _write(data)
    what = {"handled": "Marked as handled", "snoozed": f"Snoozed until {rec.get('until')}", "done": "Marked as done"}[kind]
    log_event(by, f"issue_{kind}", f"{what}: {title or key}" + (f". Note: {rec['note']}" if rec["note"] else ""), key)
    return rec


def unmark(key: str, by: str) -> None:
    from omnichain.safe_io import LOCK
    with LOCK:
        data = _read()
        if key not in data:
            raise OmniChainError("Nothing to undo.")
        rec = data.pop(key)
        _write(data)
    log_event((by or "").strip() or "Someone", "issue_reopened", f"Reopened: {rec.get('title') or key}", key)
