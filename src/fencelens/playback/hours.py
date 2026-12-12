# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — playback.hours                                      ║
# ║  « the day, hour by hour »                                       ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Positions, distance walked and positions                        ║
# ║  outside per animal and hour, by the rules                       ║
# ║  of the daily table.                                             ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Per animal and time bin: positions, distance walked, placed positions and those outside.

The same rules as the daily table (:func:`fencelens.measures.daily.compute_steps`
and :func:`~fencelens.measures.daily.find_outside`): a step belongs to the bin
of the position it ends at, steps across gaps and GNSS jumps count 0, and only
positions with a known fence count towards the share outside. Bins start on
the site's local hours (``origin``), so the hours of a local day add up to its
row in the daily table, also in zones half an hour off UTC.
"""

from __future__ import annotations

import pandas as pd

from fencelens.measures.daily import compute_steps, find_outside

HOUR_COLUMNS = ("n_fixes", "distance_km", "n_placed", "n_outside")


def summarise_bins(placed: pd.DataFrame, rule: str, origin: pd.Timestamp) -> pd.DataFrame:
    """``HOUR_COLUMNS`` per (``bin`` start in UTC, ``animal_id``).

    Args:
        placed: Positions sorted by animal and time, with ``place``.
        rule:   Bin width as a pandas frequency (``"1h"``).
        origin: A bin start (``SiteView.bin_origin``); bins are whole widths from it.
    """
    width = pd.Timedelta(rule)
    is_out = find_outside(placed)
    frame = pd.DataFrame(
        {
            "bin": origin + (placed["time"] - origin) // width * width,
            "animal_id": placed["animal_id"],
            "n_fixes": 1,
            "distance_km": compute_steps(placed),
            "n_placed": is_out.notna().astype(int),
            "n_outside": is_out.fillna(0.0).astype(int),
        }
    )
    return frame.groupby(["bin", "animal_id"])[list(HOUR_COLUMNS)].sum()
