"""Paths and business thresholds in one place.

Paths are read from environment variables on every call (not at import time),
so tests can point the whole app at a temporary folder.

    OMNICHAIN_HOME   folder holding data/, drafts/ and models/  (default: project root)
    OMNICHAIN_DB     full path to the SQLite file               (default: <home>/data/omnichain.db)
    OMNICHAIN_TODAY  freeze "today" as YYYY-MM-DD, for demos and tests (default: real date)
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def home_dir() -> Path:
    return Path(os.environ.get("OMNICHAIN_HOME", PROJECT_ROOT))


def db_path() -> Path:
    override = os.environ.get("OMNICHAIN_DB")
    return Path(override) if override else home_dir() / "data" / "omnichain.db"


def drafts_dir() -> Path:
    return home_dir() / "drafts"


def models_dir() -> Path:
    return home_dir() / "models"


def public_demo() -> bool:
    """True on the hosted public demo (OMNICHAIN_PUBLIC_DEMO=1): anyone can click around, so the few
    actions that reach outside the app or lock others out are turned off (see dashboard.app.DEMO_BLOCKED)."""
    return os.environ.get("OMNICHAIN_PUBLIC_DEMO") == "1"


def today() -> date:
    """Business date. Uses local date so it matches what an Indian ops team sees."""
    frozen = os.environ.get("OMNICHAIN_TODAY")
    return date.fromisoformat(frozen) if frozen else date.today()


# --- Fixed technical settings ---------------------------------------------
TELEMETRY_INTERVAL_MINUTES = 30        # logger reading frequency in seed data
FORECAST_HORIZON_DAYS = 28             # the model forecasts this many days directly
MIN_TRANSFER_UNITS = 5
DEFAULT_HUB_SHARE = {"Central-Hub": 0.7, "North-Hub": 0.3}
WEATHER_HIGH_WIND_KMH = 50.0
PO_UNDO_SECONDS = 120                  # a person can undo their own approve/reject this long

# --- Warehouse layout (parallel aisles, cross-aisle at front and back) ------
RACKS_PER_AISLE = 10
RACK_SPACING_M = 2.0                   # walking distance between neighbouring racks
AISLE_SPACING_M = 4.0                  # walking distance between neighbouring aisles
EXACT_ROUTE_MAX_STOPS = 10             # exact optimisation up to this many stops

# --- Business rules a person can change on the dashboard's Settings page --
# Defaults live here. Overrides are saved in <home>/data/settings.json and are
# picked up by every process (dashboard, MCP server, CLI) the next time a rule
# is read, so nobody needs to restart anything. The AI has no tool to change them.
RULE_DEFAULTS: dict[str, float | int] = {
    # Purchase orders
    "PO_DIRECTOR_APPROVAL_INR": 100_000,   # above this a draft needs a director, not a manager
    "PO_MAX_VALUE_INR": 2_500_000,         # hard stop: above this the AI cannot draft at all
    "PO_MAX_UNITS": 10_000,
    # Cold chain (a short blip at a handover is normal; beyond these the product is compromised)
    "EXCURSION_QUARANTINE_MINUTES": 60,    # cumulative minutes outside the safe range
    "EXCURSION_QUARANTINE_DELTA_C": 2.0,   # degrees beyond the limit at peak
    # Stock and expiry
    "REVIEW_PERIOD_DAYS": 7,               # how often planners place orders
    "NEAR_EXPIRY_DAYS": 7,
    "SERVICE_LEVEL_PCT": 95,               # target share of order cycles without running out (buffer advice)
    "USE_CLASS_SERVICE_LEVELS": 1,         # 1: A products get a higher target, C products a lower one (ABC-XYZ)
    "CLASS_A_EXTRA_PCT": 3.0,              # A products: target + this
    "CLASS_C_LESS_PCT": 5.0,               # C products: target - this
    "PLAN_WITH_REAL_LEAD_TIMES": 1,        # 1: buffers also cover how late each supplier's trucks really are
    "GROSS_MARGIN_PCT": 25,                # selling price = cost x (1 + margin); used to value clearance
    "CLEARANCE_MAX_DISCOUNT_PCT": 40,
    "CLEARANCE_PRICE_ELASTICITY": 2.0,     # 2.0 means 10% off sells 20% more
    # Transfers between hubs
    "HUB_TRANSFER_DAYS": 2,                # Gurugram <-> Nagpur by truck (~1,050 km)
    "TRANSFER_TRIGGER_COVER_DAYS": 4,      # a hub with less cover than this asks for stock
    "TRANSFER_TARGET_COVER_DAYS": 7,       # top the receiving hub up to this many days
    "DONOR_KEEP_COVER_DAYS": 7,            # a donor hub never drops below this many days
    # Day-to-day operations
    "WEEKLY_BUDGET_INR": 1_500_000,        # weekly purchase plan: most to spend in one week
    "COUNT_AUTO_ACCEPT_INR": 2_000,        # stock counts: differences worth less than this are corrected at once
    "WRITEOFF_APPROVAL_INR": 10_000,       # write-offs above this need a manager
    "LATE_PENALTY_PCT_PER_DAY": 1.0,       # supplier claims: penalty per day late (share of the delivery's value)
    "UNUSUAL_SALES_Z": 4.0,                # unusual sales: how far from normal a day must be (robust z-score)
    # Route weather (checked at origin, midpoint and destination)
    "WEATHER_HOT_C": 35.0,                 # ambient heat stresses reefer units
    "WEATHER_HEAVY_RAIN_MM": 7.5,          # mm in the current hour
}


def settings_path() -> Path:
    return home_dir() / "data" / "settings.json"


_RULES_CACHE: dict = {"key": None, "values": {}, "checked": 0.0, "path": None}
RULES_RECHECK_SECONDS = 0.5   # look at the settings file at most twice a second (rules are read thousands of times)


def rule_overrides() -> dict:
    """Saved overrides, re-read only when the file changes. Bad entries are ignored."""
    return dict(_overrides())


def _overrides() -> dict:
    import time
    now = time.monotonic()
    where = os.environ.get("OMNICHAIN_HOME")
    if _RULES_CACHE["path"] == where and now - _RULES_CACHE["checked"] < RULES_RECHECK_SECONDS:
        return _RULES_CACHE["values"] if _RULES_CACHE["key"] else {}
    path = settings_path()
    _RULES_CACHE.update(checked=now, path=where)
    try:
        stat = path.stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size)
    except OSError:
        _RULES_CACHE.update(key=None, values={})
        return {}
    if _RULES_CACHE["key"] != key:
        values = {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            for name, value in (raw.get("values") or {}).items():
                default = RULE_DEFAULTS.get(name)
                if default is None or isinstance(value, bool) or not isinstance(value, (int, float)):
                    continue
                values[name] = type(default)(value)
        except (OSError, ValueError, AttributeError):
            values = {}
        _RULES_CACHE.update(key=key, values=values)
    return _RULES_CACHE["values"]


def forget_rules_cache() -> None:
    """Called after this process changes the settings file, so the change is seen at once."""
    _RULES_CACHE["checked"] = 0.0


def rule(name: str):
    return _overrides().get(name, RULE_DEFAULTS[name])


def __getattr__(name: str):
    # config.PO_MAX_UNITS etc. always return the current rule (default or saved override)
    if name in RULE_DEFAULTS:
        return rule(name)
    raise AttributeError(f"module 'omnichain.config' has no attribute '{name}'")
