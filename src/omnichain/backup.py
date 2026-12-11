"""Backups of everything a person would hate to lose.

    python -m omnichain.backup            # make a backup now
    python -m omnichain.backup list       # show backups
    python -m omnichain.backup restore 2026-12-10_083000

A backup is a folder in <home>/backups/ holding a consistent copy of the database
(SQLite's own backup API, safe while the dashboard and Claude are using it), the
purchase-order drafts, the activity log, the business rules, the handled list and
the email settings. The dashboard makes one automatically every day and keeps the
last KEEP folders. Restoring first backs up the current state, so it can be undone.
The activity log is never rolled back: it is the record of who did what, including the restore.
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

KEEP = 14
COMPRESS_ABOVE_MB = 20      # big databases (medium/large demo data) are stored gzipped: about 4x smaller
FILES = ["data/activity.jsonl", "data/settings.json", "data/handled.json", "data/email.json", "data/notify_state.json",
         "models/metrics.json"]


def backups_dir() -> Path:
    return config.home_dir() / "backups"


def _size(folder: Path) -> int:
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def make_backup(reason: str = "manual", by: str = "System") -> dict:
    home = config.home_dir()
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    target = backups_dir() / stamp
    if target.exists():
        target = backups_dir() / f"{stamp}_{datetime.now().microsecond:06d}"
    target.mkdir(parents=True)
    db = config.db_path()
    if db.exists():
        src = sqlite3.connect(db, timeout=10)
        dst = sqlite3.connect(target / "omnichain.db")
        try:
            src.backup(dst)   # consistent snapshot even while others read and write
        finally:
            dst.close(); src.close()
        raw = target / "omnichain.db"
        if raw.stat().st_size > COMPRESS_ABOVE_MB * 1024 * 1024:
            import gzip
            with raw.open("rb") as fin, gzip.open(target / "omnichain.db.gz", "wb", compresslevel=6) as fout:
                shutil.copyfileobj(fin, fout, 1024 * 1024)
            raw.unlink()
    for rel in FILES:
        f = home / rel
        if f.exists():
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target / rel)
    drafts = config.drafts_dir()
    if drafts.exists():
        (target / "drafts").mkdir(exist_ok=True)
        for f in drafts.glob("PO-*.json"):
            shutil.copy2(f, target / "drafts" / f.name)
    (target / "REASON.txt").write_text(f"{reason} by {by} at {datetime.now().isoformat(timespec='seconds')}\n", encoding="utf-8")
    removed = prune()
    info = {"name": target.name, "size_kb": round(_size(target) / 1024), "reason": reason, "removed_old": removed}
    log_event(by, "backup", f"Backup {target.name} made ({info['size_kb']} KB, {reason}).", target.name)
    return info


def prune(keep: int = KEEP) -> int:
    folders = sorted((p for p in backups_dir().glob("20*") if p.is_dir()), key=lambda p: p.name)
    old = folders[:-keep] if len(folders) > keep else []
    for p in old:
        shutil.rmtree(p, ignore_errors=True)
    return len(old)


def list_backups() -> list[dict]:
    if not backups_dir().exists():
        return []
    out = []
    for p in sorted((p for p in backups_dir().glob("20*") if p.is_dir()), key=lambda p: p.name, reverse=True):
        reason = (p / "REASON.txt").read_text(encoding="utf-8").strip() if (p / "REASON.txt").exists() else ""
        out.append({"name": p.name, "size_kb": round(_size(p) / 1024), "reason": reason,
                    "at": datetime.strptime(p.name[:17], "%Y-%m-%d_%H%M%S").isoformat(timespec="seconds")})
    return out


def ensure_daily_backup() -> dict | None:
    """Make today's automatic backup if there isn't one yet."""
    today = datetime.now().strftime("%Y-%m-%d")
    if any(b["name"].startswith(today) for b in list_backups()):
        return None
    return make_backup("daily automatic backup")


def restore(name: str, by: str = "System") -> dict:
    src = backups_dir() / name
    packed = src / "omnichain.db.gz"
    if not src.is_dir() or not ((src / "omnichain.db").exists() or packed.exists()):
        raise OmniChainError(f"Backup '{name}' not found.")
    safety = make_backup(f"before restoring {name}", by)
    home = config.home_dir()
    db_file = src / "omnichain.db"
    if not db_file.exists():
        import gzip
        import tempfile
        tmp = Path(tempfile.mkdtemp()) / "omnichain.db"
        with gzip.open(packed, "rb") as fin, tmp.open("wb") as fout:
            shutil.copyfileobj(fin, fout, 1024 * 1024)
        db_file = tmp
    with sqlite3.connect(db_file) as s, sqlite3.connect(config.db_path(), timeout=10) as d:
        s.backup(d)
    for rel in FILES:
        if rel != "data/activity.jsonl" and (src / rel).exists():
            (home / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / rel, home / rel)
    drafts = config.drafts_dir()
    drafts.mkdir(parents=True, exist_ok=True)
    for f in drafts.glob("PO-*.json"):
        f.unlink()
    for f in (src / "drafts").glob("PO-*.json") if (src / "drafts").exists() else []:
        shutil.copy2(f, drafts / f.name)
    log_event(by, "restore", f"Restored backup {name} (current state saved first as {safety['name']}).", name)
    return {"restored": name, "safety_backup": safety["name"]}


def main() -> None:
    ap = argparse.ArgumentParser(description="Back up or restore OmniChain data.")
    ap.add_argument("action", nargs="?", default="make", choices=["make", "list", "restore"])
    ap.add_argument("name", nargs="?")
    a = ap.parse_args()
    if a.action == "make":
        info = make_backup("manual (command line)")
        print(f"Backup saved: {backups_dir() / info['name']} ({info['size_kb']} KB)")
    elif a.action == "list":
        for b in list_backups():
            print(f"{b['name']}  {b['size_kb']:>6} KB  {b['reason']}")
    else:
        if not a.name:
            raise SystemExit("Give the backup name, e.g. python -m omnichain.backup restore 2026-12-10_083000")
        out = restore(a.name, "command line")
        print(f"Restored {out['restored']}. The state before restoring is saved as {out['safety_backup']}.")


if __name__ == "__main__":
    main()
