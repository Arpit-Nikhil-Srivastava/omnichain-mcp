"""Indian festival dates that drive demand spikes.

Used in two places:
  * seed.py generates synthetic sales with festival uplift.
  * forecasting/features.py gives the model "days until festival" features.
Festival dates are known months in advance, so using them as model inputs is
not leakage. Dates are approximate (lunar calendar); extend the lists as needed.
"""

from __future__ import annotations

from datetime import date

DIWALI = [date(2024, 11, 1), date(2025, 10, 20), date(2026, 11, 8), date(2027, 10, 29), date(2028, 10, 17)]
HOLI = [date(2024, 3, 25), date(2025, 3, 14), date(2026, 3, 4), date(2027, 3, 22), date(2028, 3, 11)]
NAVRATRI_START = [date(2024, 10, 3), date(2025, 9, 22), date(2026, 10, 11), date(2027, 9, 30), date(2028, 9, 19)]

FESTIVALS: dict[str, list[date]] = {
    "diwali": DIWALI,
    "holi": HOLI,
    "navratri": NAVRATRI_START,
}

# Shopping window around each festival: (days before, days after)
WINDOWS: dict[str, tuple[int, int]] = {
    "diwali": (10, 1),
    "holi": (3, 0),
    "navratri": (0, 8),
}


def days_until(festival: str, d: date) -> int:
    """Days until the next occurrence (0 on the day). 400 if none is listed."""
    upcoming = [(f - d).days for f in FESTIVALS[festival] if (f - d).days >= 0]
    return min(upcoming) if upcoming else 400


def in_window(festival: str, d: date) -> bool:
    before, after = WINDOWS[festival]
    return any(-after <= (f - d).days <= before for f in FESTIVALS[festival])
