# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_playback_hours                                 ║
# ║  « the hours make the day »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Hourly distance and share outside add up                        ║
# ║  to the daily table; gaps and jumps count 0.                     ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Hourly summary: the daily table's rules, so the hours add up to its days."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fencelens.fences.geometry import Place
from fencelens.measures.calendar import find_local_days, format_days
from fencelens.playback.hours import summarise_bins
from playback_data import build_view

T0 = pd.Timestamp("2026-06-01T10:00Z")
# About 100 m of latitude.
STEP_DEG = 0.0009


# Whole-hour, half-hour and quarter-hour offsets from UTC.
@pytest.mark.parametrize("zone", ["Europe/Berlin", "Australia/Adelaide", "Asia/Kathmandu"])
def test_hours_add_up_to_the_daily_table(zone):
    view = build_view(zone=zone)
    hours = view.hours.reset_index()
    hours["day"] = format_days(find_local_days(hours["bin"], view.site.time_zone))
    days = hours.groupby(["animal_id", "day"]).sum(numeric_only=True)
    daily = view.stored.daily.set_index(["animal_id", "day"])
    daily = daily[daily["n_fixes"] > 0]
    assert set(days.index) == set(daily.index)
    joined = days.merge(daily, left_index=True, right_index=True, suffixes=("", "_daily"))
    assert (joined["n_fixes"] == joined["n_fixes_daily"]).all()
    np.testing.assert_allclose(joined["distance_km"], joined["distance_km_daily"])
    share = (joined["n_outside"] / joined["n_placed"]).where(joined["n_placed"] > 0)
    np.testing.assert_allclose(share, joined["share_outside"], equal_nan=True)
    assert joined["share_outside"].max() > 0 and joined["distance_km"].max() > 0


def test_gaps_jumps_and_unknown_fences_follow_the_daily_rules():
    minutes = pd.to_timedelta([0, 10, 80, 81], unit="min")
    placed = pd.DataFrame(
        {
            "animal_id": 1,
            "time": T0 + minutes,
            # 100 m, then 100 m after a 70 min gap, then 5 km in one minute.
            "lat": [0.0, STEP_DEG, 2 * STEP_DEG, 2 * STEP_DEG + 0.045],
            "lon": 0.0,
            "place": [Place.INSIDE, Place.OUTSIDE, Place.NO_FENCE, Place.EXCLUDED],
        }
    )
    bins = summarise_bins(placed, "1h", pd.Timestamp(0, tz="UTC")).droplevel("animal_id")
    np.testing.assert_allclose(bins["distance_km"], [0.1, 0.0], atol=1e-3)
    assert bins["n_fixes"].tolist() == [2, 2]
    assert bins["n_placed"].tolist() == [2, 1] and bins["n_outside"].tolist() == [1, 1]


def test_bins_start_on_the_sites_local_hours():
    view = build_view(zone="Australia/Adelaide")
    starts = view.hours.index.get_level_values("bin").tz_convert("Australia/Adelaide")
    assert (starts.minute == 0).all()
