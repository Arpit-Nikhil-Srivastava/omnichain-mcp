"""Reset everything to a clean demo state, in one command.

    python -m omnichain.reset                  # small demo: 5 products, 2 hubs
    python -m omnichain.reset --size medium    # 60 products, 5 hubs
    python -m omnichain.reset --size large     # 200 products, 10 hubs (training takes a few minutes)

0. Makes a backup of the current state (python -m omnichain.backup list), so a reset can be undone
1. Moves all PO drafts, the activity log and any changed rules (Settings page)
   into drafts/archive/<timestamp>/ (nothing is deleted), so every rule is back to its default
2. Regenerates the database relative to today (fresh dates for every scenario)
3. Retrains the demand model and refreshes models/backtest.png

Safe to run while the dashboard or Claude Desktop is open: both pick up the
new data on their next request (press Refresh on the dashboard).
"""

from __future__ import annotations

import shutil
from datetime import datetime

from omnichain import config


def archive_drafts() -> int:
    folder = config.drafts_dir()
    files = sorted(folder.glob("PO-*.json")) if folder.exists() else []
    if not files:
        return 0
    target = folder / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S")
    target.mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.move(str(f), target / f.name)
    return len(files)


def archive_activity() -> bool:
    from omnichain.services.activity import activity_file
    f = activity_file()
    if not f.exists():
        return False
    target = config.drafts_dir() / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S")
    target.mkdir(parents=True, exist_ok=True)
    shutil.move(str(f), target / "activity.jsonl")
    return True


def archive_settings() -> bool:
    """Changed rules and the list of handled/snoozed issues go to the archive too."""
    moved = False
    target = config.drafts_dir() / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S")
    for f in (config.settings_path(), config.home_dir() / "data" / "handled.json", config.home_dir() / "data" / "notify_state.json"):
        if f.exists():
            target.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), target / f.name)
            moved = moved or f.name == "settings.json"
    return moved


def main() -> None:
    import argparse
    import time

    from omnichain.forecasting.train import train
    from omnichain.seed import seed_data

    parser = argparse.ArgumentParser(description="Reset OmniChain to a clean demo state.")
    parser.add_argument("--size", choices=["small", "medium", "large"], default="small",
                        help="small: 5 products, 2 hubs (default); medium: 60 products, 5 hubs; large: 200 products, 10 hubs")
    args = parser.parse_args()

    from omnichain.backup import make_backup
    if config.db_path().exists():
        b = make_backup("before reset")
        print(f"0/3  Backed up the current state as {b['name']} (undo with: python -m omnichain.backup restore {b['name']})")
    moved = archive_drafts()
    archive_activity()
    rules = archive_settings()
    print(f"1/3  Archived {moved} purchase order draft(s), the activity log"
          f"{' and your changed rules' if rules else ''} into drafts\\archive")
    counts = seed_data(size=args.size)
    print(f"2/3  Fresh {args.size} demo data for {config.today():%d %b %Y}: {counts['skus']} products, {counts['hubs']} hubs, "
          f"{counts['daily_sales']:,} days of product sales")
    if args.size != "small":
        print("     Training on the bigger data uses the scalable mode; this takes a few minutes...")
    started = time.perf_counter()
    m = train(plot=True)
    print(f"3/3  Model retrained in {time.perf_counter() - started:.0f}s ({m['training_rows']:,} rows): "
          f"{m['wape_improvement_vs_moving_avg_pct']}% more accurate than a 28-day average")
    from omnichain.services.activity import log_event
    log_event("System", "reset", f"Demo data reset ({args.size}): fresh data for today, model retrained")
    print("\nDone. Press Refresh on the dashboard to see the clean data.")


if __name__ == "__main__":
    main()
