# ╔══════════════════════════════════════════════════════════════════╗
# ║  fencelens — test_dashboard_timeline                             ║
# ║  « local time on the axis »                                      ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Rows with data only; tick labels in                             ║
# ║  the site's zone, summer time included.                          ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Timeline: rows only with data, the time axis in the site's local time."""

from __future__ import annotations

import pandas as pd

from fencelens.gui.dashboard.timeline import SiteTimeAxis, Timeline, format_tick
from fencelens.i18n import TextCatalog
from playback_data import build_view

HOUR_S = 3600


def labels_at(axis, times):
    """Hour-tick labels of ``times`` (the zoom level is chosen as when drawing)."""
    axis.zoomLevel = next(
        level
        for level in axis.zoomLevels.values()
        if any(spec.spacing == HOUR_S for spec in level.tickSpecs)
    )
    return axis.tickStrings([time.timestamp() for time in times], 1.0, HOUR_S)


def test_rows_without_data_are_left_out(qapp):
    timeline = Timeline(build_view(), TextCatalog.load("en"))
    assert "weather" not in timeline.row_keys and "cues" in timeline.row_keys
    timeline.deleteLater()


def test_axis_labels_are_local_time_with_summer_time(dashboard):
    axis = dashboard.timeline._plots[0].getAxis("bottom")
    assert isinstance(axis, SiteTimeAxis)
    june = pd.Timestamp("2026-06-01 12:00", tz="UTC")
    assert labels_at(axis, [june, june + pd.Timedelta(hours=6)])[0] == "14:00"
    january = pd.Timestamp("2026-01-15 12:00", tz="UTC")
    assert labels_at(axis, [january, january + pd.Timedelta(hours=6)])[0] == "13:00"


def test_the_axis_says_which_clock(dashboard):
    label = dashboard.timeline._plots[-1].getAxis("bottom").labelText
    assert label == "local time (Europe/Berlin)"


def test_format_tick_follows_pyqtgraph():
    time = pd.Timestamp("2026-06-01 12:00:00.123456", tz="UTC")
    assert format_tick(time, "%H:%M:%S.%f") == "12:00:00.123"
    assert format_tick(pd.Timestamp("0999-01-01"), "%Y") == "999"
