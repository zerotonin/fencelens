# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — measures.calendar                                   ║
# ║  « farms live by the local clock »                               ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Local midnights, day lengths at clock changes,                  ║
# ║  dates as text.                                                  ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Local calendar days: farms live by the local clock, data are stored in UTC.

A day is keyed by its local date (a naive midnight timestamp). Its start in
UTC is the first instant of that date: where a clock change skips local
midnight (Chile, Cuba, Lebanon) the day starts at the first existing time.
Days at the clock changes last 23 or 25 hours, or half an hour less or more
on Lord Howe Island.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fencelens.constants import SECONDS_PER_HOUR

HOUR = pd.Timedelta(hours=1)


def find_local_days(times: pd.Series, zone: str) -> pd.Series:
    """Local date (naive midnight) of each UTC time."""
    return times.dt.tz_convert(zone).dt.tz_localize(None).dt.normalize()


def list_local_days(first: pd.Timestamp, last: pd.Timestamp) -> pd.DatetimeIndex:
    """Every local date from ``first`` to ``last`` (naive midnights)."""
    return pd.date_range(first, last, freq="D")


def compute_day_starts(days: pd.Series, zone: str) -> pd.Series:
    """First instant (UTC) of each local date."""
    first_of_two = np.ones(len(days), dtype=bool)
    local = days.dt.tz_localize(zone, ambiguous=first_of_two, nonexistent="shift_forward")
    return local.dt.tz_convert("UTC")


def compute_day_hours(days: pd.Series, zone: str) -> pd.Series:
    """Length in hours of each local date (23, 24 or 25 at most places)."""
    following = compute_day_starts(days + pd.Timedelta(days=1), zone)
    return (following - compute_day_starts(days, zone)).dt.total_seconds() / SECONDS_PER_HOUR


def count_hour_starts(days: pd.Series, zone: str) -> pd.Series:
    """Number of whole UTC hours starting within each local date."""
    starts = compute_day_starts(days, zone)
    following = compute_day_starts(days + pd.Timedelta(days=1), zone)
    return np.ceil((following - starts.dt.ceil("h")) / HOUR).astype(int)


def format_days(days: pd.Series) -> pd.Series:
    """Local dates as ``YYYY-MM-DD`` text."""
    return days.dt.strftime("%Y-%m-%d")
