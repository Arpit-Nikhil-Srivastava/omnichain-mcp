"""Audit trail: what the AI did and what people decided.

Events are appended to data/activity.jsonl, one JSON object per line:
    {"at": "...", "actor": "AI assistant" | "<person>", "kind": "ai_tool" | "po_drafted" |
     "po_approved" | "po_rejected" | "reset", "summary": "...", "ref": "...", "ok": true}
Logging never breaks the action it records.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from omnichain import config


def activity_file() -> Path:
    return config.home_dir() / "data" / "activity.jsonl"


def log_event(actor: str, kind: str, summary: str, ref: str | None = None, ok: bool = True) -> None:
    try:
        f = activity_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        event = {"at": datetime.now().isoformat(timespec="seconds"), "actor": actor, "kind": kind,
                 "summary": summary, "ref": ref, "ok": ok}
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        pass


def read_events(limit: int = 300) -> list[dict]:
    f = activity_file()
    if not f.exists():
        return []
    events = []
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return list(reversed(events[-limit:]))


def count_events() -> int:
    f = activity_file()
    if not f.exists():
        return 0
    with f.open(encoding="utf-8") as fh:
        return sum(1 for _ in fh)
