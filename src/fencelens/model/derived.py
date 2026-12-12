# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — model.derived                                       ║
# ║  « measured from the data, never imported »                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Fence periods, escape episodes and daily                        ║
# ║  measures, and the site inputs they come from.                   ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Derived tables: fence periods, escape episodes and daily measures.

They are computed from the stored data by :mod:`fencelens.measures` and
replaced as a whole per site whenever measures are derived again. Adding
or changing weather does not touch them: derive again afterwards. Times
are UTC, as everywhere in the project; ``day`` is the calendar date in the
site's time zone.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from fencelens.model.report import ImportReport
from fencelens.model.site import SiteInfo

PERIOD_COLUMNS: tuple[str, ...] = (
    "start_time",
    "end_time",
    "status",
    "fence_name",
    "fence_id",
    "candidates",
    "n_events",
)
EPISODE_COLUMNS: tuple[str, ...] = (
    "animal_id",
    "start_time",
    "end_time",
    "n_fixes",
    "max_depth_m",
    "fence_id",
)
# Daily measures per animal: name → SQL type. Counts are REAL because a day
# without a single position leaves them missing, not zero.
DAILY_COLUMNS: dict[str, str] = {
    "n_fixes": "INTEGER NOT NULL",
    "fix_coverage": "REAL NOT NULL",
    "distance_km": "REAL",
    "sound_cues": "REAL",
    "pulses": "REAL",
    "escape_events": "REAL",
    "success_ratio": "REAL",
    "share_outside": "REAL",
    "escape_episodes": "REAL",
    "share_fence_unknown": "REAL",
    "fence_names": "TEXT",
    "air_temp_mean": "REAL",
    "air_temp_max": "REAL",
    "thi_mean": "REAL",
    "thi_max": "REAL",
    "thi_adjusted_max": "REAL",
    "precipitation": "REAL",
    "hp30_max": "REAL",
    "is_gnss_storm": "INTEGER",
}


@dataclass(frozen=True)
class SiteInputs:
    """Everything measures are derived from, for one site (times as UTC datetimes).

    Attributes:
        site:          Name, time zone and centre.
        fixes:         animal_id, time, lat, lon.
        events:        animal_id, time, kind, n_cues, fence_name.
        fences:        fence_id, name, version_time.
        rings:         fence_id, kind, ring_no, coordinates (JSON [lon, lat] pairs).
        weather:       One table per weather source, the primary first, then by distance.
        space_weather: time, hp30, ap30, kp (times label the interval start).
    """

    site: SiteInfo
    fixes: pd.DataFrame
    events: pd.DataFrame
    fences: pd.DataFrame
    rings: pd.DataFrame
    weather: tuple[pd.DataFrame, ...]
    space_weather: pd.DataFrame


@dataclass(frozen=True)
class DerivedSite:
    """Derived tables of one site and the report of the run that made them."""

    periods: pd.DataFrame
    episodes: pd.DataFrame
    daily: pd.DataFrame
    report: ImportReport


def validate_derived(derived: DerivedSite) -> None:
    """Check the hand-over to storage.

    Raises:
        ValueError: Naming the table and its missing or extra columns.
    """
    expected = {
        "periods": list(PERIOD_COLUMNS),
        "episodes": list(EPISODE_COLUMNS),
        "daily": ["animal_id", "day", *DAILY_COLUMNS],
    }
    for name, columns in expected.items():
        found = list(getattr(derived, name).columns)
        if found != columns:
            raise ValueError(f"{name} has columns {found}, expected {columns}")
