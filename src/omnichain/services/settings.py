"""Business rules that a person can change on the dashboard's Settings page.

Every rule has a safe range, so a typo cannot switch a guardrail off (for
example, the AI's purchase-order limit can never be set above Rs 1 crore).
Changes are saved to data/settings.json, written to the activity log with the
person's name, and read live by the MCP server and the dashboard.
The AI has no tool that changes rules: it can only read them.
"""

from __future__ import annotations

import json
from datetime import datetime

from omnichain import config
from omnichain.services import OmniChainError
from omnichain.services.activity import log_event

# key, group, unit, min, max, step
SPEC: list[tuple[str, str, str, float, float, float]] = [
    ("PO_DIRECTOR_APPROVAL_INR", "orders", "inr", 10_000, 5_000_000, 5_000),
    ("PO_MAX_VALUE_INR", "orders", "inr", 50_000, 10_000_000, 50_000),
    ("PO_MAX_UNITS", "orders", "units", 100, 100_000, 100),
    ("EXCURSION_QUARANTINE_MINUTES", "cold", "min", 15, 240, 5),
    ("EXCURSION_QUARANTINE_DELTA_C", "cold", "c", 0.5, 5, 0.5),
    ("REVIEW_PERIOD_DAYS", "stock", "days", 1, 30, 1),
    ("NEAR_EXPIRY_DAYS", "stock", "days", 1, 30, 1),
    ("SERVICE_LEVEL_PCT", "stock", "pct", 80, 99.5, 0.5),
    ("USE_CLASS_SERVICE_LEVELS", "stock", "onoff", 0, 1, 1),
    ("CLASS_A_EXTRA_PCT", "stock", "pct", 0, 5, 0.5),
    ("CLASS_C_LESS_PCT", "stock", "pct", 0, 15, 0.5),
    ("PLAN_WITH_REAL_LEAD_TIMES", "stock", "onoff", 0, 1, 1),
    ("GROSS_MARGIN_PCT", "stock", "pct", 0, 200, 1),
    ("CLEARANCE_MAX_DISCOUNT_PCT", "stock", "pct", 10, 70, 10),
    ("CLEARANCE_PRICE_ELASTICITY", "stock", "x", 0.5, 5, 0.1),
    ("HUB_TRANSFER_DAYS", "transfers", "days", 1, 7, 1),
    ("TRANSFER_TRIGGER_COVER_DAYS", "transfers", "days", 1, 14, 1),
    ("TRANSFER_TARGET_COVER_DAYS", "transfers", "days", 2, 30, 1),
    ("DONOR_KEEP_COVER_DAYS", "transfers", "days", 1, 30, 1),
    ("WEEKLY_BUDGET_INR", "operations", "inr", 50_000, 50_000_000, 50_000),
    ("COUNT_AUTO_ACCEPT_INR", "operations", "inr", 0, 100_000, 500),
    ("WRITEOFF_APPROVAL_INR", "operations", "inr", 0, 500_000, 1_000),
    ("LATE_PENALTY_PCT_PER_DAY", "operations", "pct", 0, 5, 0.5),
    ("UNUSUAL_SALES_Z", "operations", "x", 2.5, 8, 0.5),
    ("WEATHER_HOT_C", "weather", "c", 25, 50, 0.5),
    ("WEATHER_HEAVY_RAIN_MM", "weather", "mm", 1, 50, 0.5),
]
GROUPS = ["orders", "cold", "stock", "operations", "transfers", "weather"]
_BY_KEY = {s[0]: s for s in SPEC}

# Plain-English names, used in the activity log and in error messages
LABELS = {
    "PO_DIRECTOR_APPROVAL_INR": "Director approval above",
    "PO_MAX_VALUE_INR": "Largest order the AI may draft",
    "PO_MAX_UNITS": "Most units the AI may order at once",
    "EXCURSION_QUARANTINE_MINUTES": "Quarantine after minutes outside the safe range",
    "EXCURSION_QUARANTINE_DELTA_C": "Quarantine when this many degrees too warm",
    "REVIEW_PERIOD_DAYS": "Days between ordering rounds",
    "NEAR_EXPIRY_DAYS": "Warn this many days before expiry",
    "SERVICE_LEVEL_PCT": "Target in-stock rate for buffer advice",
    "USE_CLASS_SERVICE_LEVELS": "Different targets for A, B and C products",
    "CLASS_A_EXTRA_PCT": "A products: raise the target by",
    "CLASS_C_LESS_PCT": "C products: lower the target by",
    "PLAN_WITH_REAL_LEAD_TIMES": "Buffers also cover late trucks",
    "WEEKLY_BUDGET_INR": "Weekly purchase budget",
    "COUNT_AUTO_ACCEPT_INR": "Stock count differences corrected at once below",
    "WRITEOFF_APPROVAL_INR": "Write-offs need a manager above",
    "LATE_PENALTY_PCT_PER_DAY": "Late-delivery penalty per day",
    "UNUSUAL_SALES_Z": "Unusual sales sensitivity",
    "GROSS_MARGIN_PCT": "Selling price above cost",
    "CLEARANCE_MAX_DISCOUNT_PCT": "Biggest clearance discount",
    "CLEARANCE_PRICE_ELASTICITY": "Extra sales per discount",
    "HUB_TRANSFER_DAYS": "Truck time between hubs",
    "TRANSFER_TRIGGER_COVER_DAYS": "Ask for a transfer below this many days of stock",
    "TRANSFER_TARGET_COVER_DAYS": "Top a hub up to this many days of stock",
    "DONOR_KEEP_COVER_DAYS": "A sending hub keeps at least this many days",
    "WEATHER_HOT_C": "Heat warning from",
    "WEATHER_HEAVY_RAIN_MM": "Heavy rain warning from",
}


def _fmt(key: str, value) -> str:
    unit = _BY_KEY[key][2]
    if unit == "inr":
        return f"Rs {value:,.0f}"
    if unit == "pct":
        return f"{value:g}%"
    if unit == "c":
        return f"{value:g} C"
    if unit == "x":
        return f"{value:g}x"
    if unit == "onoff":
        return "on" if value else "off"
    return f"{value:g} {unit}"


def current_rules() -> dict:
    """All rules with their current value, default and safe range, grouped for display."""
    overrides = config.rule_overrides()
    saved = _read_file()
    groups = []
    for g in GROUPS:
        items = []
        for key, group, unit, lo, hi, step in SPEC:
            if group != g:
                continue
            default = config.RULE_DEFAULTS[key]
            value = overrides.get(key, default)
            items.append({"key": key, "label": LABELS[key], "unit": unit, "value": value, "default": default,
                          "min": lo, "max": hi, "step": step, "changed": value != default,
                          "integer": isinstance(default, int)})
        groups.append({"group": g, "rules": items})
    return {"groups": groups, "updated_at": saved.get("updated_at"), "updated_by": saved.get("updated_by"),
            "changed_count": sum(r["changed"] for g in groups for r in g["rules"])}


def rules_summary() -> dict:
    """Flat {label: value} view for the AI (read-only)."""
    return {
        "rules": [{"name": LABELS[k], "key": k, "value": config.rule(k), "default": config.RULE_DEFAULTS[k],
                   "changed_by_people": config.rule(k) != config.RULE_DEFAULTS[k]} for k, *_ in SPEC],
        "note": "These rules are set by people on the dashboard's Settings page. The AI can read them but cannot change them.",
    }


def _read_file() -> dict:
    try:
        return json.loads(config.settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _validate(values: dict) -> dict:
    clean = {}
    for key, raw in values.items():
        if key not in _BY_KEY:
            raise OmniChainError(f"Unknown setting '{key}'.")
        _, _, unit, lo, hi, _ = _BY_KEY[key]
        default = config.RULE_DEFAULTS[key]
        try:
            if isinstance(raw, bool):
                raise ValueError
            num = float(raw)
        except (TypeError, ValueError):
            raise OmniChainError(f"'{LABELS[key]}' must be a number.") from None
        if num != num or not lo <= num <= hi:
            raise OmniChainError(f"'{LABELS[key]}' must be between {_fmt(key, lo)} and {_fmt(key, hi)}.")
        clean[key] = int(round(num)) if isinstance(default, int) else round(num, 2)
    return clean


def _check_together(rules: dict) -> None:
    if rules["PO_DIRECTOR_APPROVAL_INR"] > rules["PO_MAX_VALUE_INR"]:
        raise OmniChainError("'Director approval above' cannot be higher than 'Largest order the AI may draft'.")
    if rules["TRANSFER_TRIGGER_COVER_DAYS"] >= rules["TRANSFER_TARGET_COVER_DAYS"]:
        raise OmniChainError("A hub must be topped up to more days than the level that triggers a transfer.")


def update_rules(values: dict, by: str) -> dict:
    """Save changed rules. Returns what changed. Raises OmniChainError on any invalid value."""
    by = (by or "").strip()
    if not by:
        raise OmniChainError("Please enter your name: every rule change is recorded.")
    if not isinstance(values, dict) or not values:
        raise OmniChainError("Nothing to save.")
    clean = _validate(values)
    current = {k: config.rule(k) for k in config.RULE_DEFAULTS}
    merged = {**current, **clean}
    _check_together(merged)
    changes = [{"key": k, "label": LABELS[k], "from": current[k], "to": v} for k, v in clean.items() if v != current[k]]
    if not changes:
        return {"changes": [], "rules": current_rules()}
    overrides = {k: v for k, v in merged.items() if v != config.RULE_DEFAULTS[k]}
    _write(overrides, by)
    summary = "; ".join(f"{c['label']}: {_fmt(c['key'], c['from'])} -> {_fmt(c['key'], c['to'])}" for c in changes)
    log_event(by, "settings_changed", f"Changed rules. {summary}", ref="settings")
    return {"changes": changes, "rules": current_rules()}


def reset_rules(by: str, log: bool = True) -> dict:
    by = (by or "").strip() or "System"
    had = bool(config.rule_overrides())
    path = config.settings_path()
    if path.exists():
        path.unlink()
    config.forget_rules_cache()
    if had and log:
        log_event(by, "settings_changed", "Put every rule back to its default.", ref="settings")
    return current_rules()


def _write(overrides: dict, by: str) -> None:
    path = config.settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"values": overrides, "updated_by": by, "updated_at": datetime.now().isoformat(timespec="seconds")}
    from omnichain.safe_io import write_json
    write_json(path, data)
    config.forget_rules_cache()
